"""Load silver records and their bronze files into PostgreSQL.

Reads <data>/silver/<source>/records.jsonl, run reports and bronze snapshot logs, checks every
record again and every bronze file against its checksum, and builds one SQL script that runs in
a single transaction: either everything loads or nothing does. The script calls
core.load_extracted_record() (database/migrations/0002_silver_loader.sql), which holds the
versioning rules.

Standard library only: the script is piped to psql, so no database driver is needed.
"""
from __future__ import annotations

import json
import shlex
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .models import DocumentRecord, sha256, validate_record

# Statuses ingestion may produce. Anything later needs a human (ADR-006).
PRE_REVIEW = ("discovered", "ingested", "extracted")
# Stable across machines so EN and FR rows of one law always share a group (ADR-008).
LANGUAGE_GROUP_NS = uuid.UUID("6f1f3c52-2b1e-5a0e-9d64-55fa0c4e8a11")


class LoadError(Exception):
    """The input cannot be loaded as it is. Nothing was written."""

    def __init__(self, problems: list[str]):
        super().__init__(f"{len(problems)} problem(s):\n  " + "\n  ".join(problems))
        self.problems = problems


@dataclass
class LoadPlan:
    records: list[tuple[dict, dict]] = field(default_factory=list)  # (record, bronze file)
    runs: list[dict] = field(default_factory=list)
    snapshots: list[dict] = field(default_factory=list)
    skipped_duplicates: int = 0


def language_group_id(canonical_identifier: str) -> str:
    return str(uuid.uuid5(LANGUAGE_GROUP_NS, canonical_identifier))


def _as_record(d: dict) -> DocumentRecord:
    d = dict(d)
    d["retrieved_at"] = datetime.fromisoformat(d["retrieved_at"])
    for name in ("published_on", "valid_from"):
        if d.get(name):
            d[name] = date.fromisoformat(d[name])
    if d.get("verified_at"):
        d["verified_at"] = datetime.fromisoformat(d["verified_at"])
    return DocumentRecord(**d)


def _bronze_file(data: Path, source_id: str, checksum: str) -> tuple[dict | None, str | None]:
    folder = data / "bronze" / source_id / checksum[:2]
    # The original is <sha>.<ext>; its sidecar is <sha>.<ext>.json (two dots).
    matches = [p for p in folder.glob(f"{checksum}.*") if p.name.count(".") == 1] if folder.is_dir() else []
    if len(matches) != 1:
        return None, f"bronze file for {checksum[:12]} not found under {folder}"
    path = matches[0]
    actual = sha256(path.read_bytes())
    if actual != checksum:
        return None, f"{path.name}: content hash {actual[:12]} does not match record checksum {checksum[:12]}"
    sidecar_path = path.with_suffix(path.suffix + ".json")
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8")) if sidecar_path.exists() else {}
    return {
        # A storage key, valid under the local data root and in the S3 bucket alike.
        "uri": path.relative_to(data).as_posix(),
        "mime_type": sidecar.get("mime_type", "application/octet-stream"),
        "size": path.stat().st_size,
    }, None


def plan_load(data: str | Path, sources: list[str] | None = None) -> LoadPlan:
    data = Path(data).resolve()
    silver = data / "silver"
    if sources is None:
        sources = sorted(p.name for p in silver.iterdir() if (p / "records.jsonl").exists()) if silver.is_dir() else []
    plan, problems = LoadPlan(), []
    latest: dict[tuple, tuple[dict, dict]] = {}  # the last extraction of a file wins

    for source_id in sources:
        records_path = silver / source_id / "records.jsonl"
        if not records_path.exists():
            problems.append(f"{source_id}: no records at {records_path}")
            continue
        with open(records_path, encoding="utf-8") as fh:
            lines = [(n, line) for n, line in enumerate(fh, 1) if line.strip()]
        for n, line in lines:
            where = f"{source_id} records.jsonl line {n}"
            try:
                raw = json.loads(line)
                record = _as_record(raw)
            except (ValueError, TypeError) as exc:
                problems.append(f"{where}: unreadable ({exc})")
                continue
            if record.source_id != source_id:
                problems.append(f"{where}: source_id {record.source_id!r} in the {source_id} folder")
                continue
            errors = validate_record(record)
            if record.verification_status not in PRE_REVIEW:
                errors.append(f"verification_status {record.verification_status!r}: ingestion cannot load "
                              "reviewed records; review happens in the database")
            if errors:
                problems.extend(f"{where} ({record.canonical_identifier} {record.language}): {e}" for e in errors)
                continue
            # One bilingual file can back an English and a French record (LEGISinfo).
            key = (source_id, record.source_identifier, record.language, record.checksum)
            # Set before the duplicate check: a later copy replaces the earlier one whole.
            raw["language_group_id"] = language_group_id(record.canonical_identifier)
            if key in latest:
                plan.skipped_duplicates += 1
                latest[key] = (raw, latest[key][1])
                continue
            bronze, err = _bronze_file(data, source_id, record.checksum)
            if err:
                problems.append(f"{where}: {err}")
                continue
            latest[key] = (raw, bronze)

        for run_path in sorted((silver / source_id / "runs").glob("*.json")):
            run = json.loads(run_path.read_text(encoding="utf-8"))
            run["run_key"] = f"{source_id}/{run_path.stem}"
            plan.runs.append(run)

        snapshot_log = data / "bronze" / source_id / "snapshots.jsonl"
        if snapshot_log.exists():
            with open(snapshot_log, encoding="utf-8") as fh:
                plan.snapshots.extend({**json.loads(l), "source_id": source_id} for l in fh if l.strip())

    if problems:
        raise LoadError(problems)
    # Oldest text first within each law and language: fewer renumberings, same end result.
    plan.records = sorted(latest.values(), key=lambda rb: (
        rb[0]["canonical_identifier"], rb[0]["language"],
        rb[0].get("valid_from") or rb[0].get("published_on") or "", rb[0]["retrieved_at"]))
    return plan


def lit(value) -> str:
    """SQL literal. Relies on standard_conforming_strings = on, which the script sets."""
    if value is None:
        return "NULL"
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if "\x00" in text:
        raise ValueError("NUL byte in value")
    return "'" + text.replace("'", "''") + "'"


def build_sql(plan: LoadPlan) -> str:
    out = [
        "\\set ON_ERROR_STOP 1",
        "SET client_encoding = 'UTF8';",
        "SET standard_conforming_strings = on;",
        "BEGIN;",
    ]
    for run in plan.runs:
        details = {"commit": run.get("commit"), "errors": run.get("errors", [])}
        out.append(
            "INSERT INTO audit.ingestion_runs (run_key, source_id, connector_version, started_at, finished_at, "
            "discovered, stored_new, changed, duplicates, invalid, failed, details) VALUES ("
            + ", ".join([lit(run["run_key"]), lit(run["source_id"]), lit(run["connector_version"]),
                         lit(run["started_at"]), lit(run.get("finished_at"))]
                        + [str(int(run.get(k, 0))) for k in ("discovered", "stored_new", "changed",
                                                             "duplicates", "invalid", "failed")]
                        + [lit(details) + "::jsonb"])
            + ") ON CONFLICT (run_key) DO NOTHING;")
    for s in plan.snapshots:
        out.append(
            "INSERT INTO audit.source_snapshots (ingestion_run_id, source_id, source_identifier, checksum, retrieved_at) "
            f"SELECT (SELECT id FROM audit.ingestion_runs r WHERE r.source_id = {lit(s['source_id'])} "
            f"AND {lit(s['retrieved_at'])}::timestamptz BETWEEN r.started_at AND r.finished_at "
            "ORDER BY r.started_at DESC LIMIT 1), "
            f"{lit(s['source_id'])}, {lit(s['source_identifier'])}, {lit(s['checksum'])}, {lit(s['retrieved_at'])} "
            "ON CONFLICT (source_id, source_identifier, checksum) DO NOTHING;")
    out.append("CREATE TEMP TABLE load_outcomes (canonical_identifier TEXT, language TEXT, outcome TEXT) ON COMMIT DROP;")
    # Bill facts (stages, statute citation) come from each bill's newest file only.
    newest_bill: dict[tuple, int] = {}
    for n, (rec, _) in enumerate(plan.records):
        if rec["document_type"] == "bill":
            key = (rec["canonical_identifier"], rec["language"])
            if key not in newest_bill or rec["retrieved_at"] >= plan.records[newest_bill[key]][0]["retrieved_at"]:
                newest_bill[key] = n
    newest_rows = set(newest_bill.values())
    for n, (rec, bronze) in enumerate(plan.records):
        fn = "core.load_bill_record" if n in newest_rows else "core.load_extracted_record"
        out.append(
            "INSERT INTO load_outcomes VALUES ("
            f"{lit(rec['canonical_identifier'])}, {lit(rec['language'])}, "
            f"{fn}({lit(rec)}::jsonb, {lit(bronze)}::jsonb));")
    if newest_bill or any(rec["document_type"] == "act" for rec, _ in plan.records):
        out.append("SELECT 'bill-act links' AS step, legal.link_bills_to_acts() AS result;")
    if any(rec["document_type"] in ("regulation", "act") for rec, _ in plan.records):
        out.append("SELECT 'regulation-act links' AS step, legal.link_regulations_to_acts() AS result;")
    out += [
        "INSERT INTO audit.pipeline_events (level, message, context) "
        "SELECT 'info', 'silver load', jsonb_build_object('records', count(*), 'outcomes', "
        "(SELECT COALESCE(jsonb_object_agg(outcome, n), '{}') FROM "
        "(SELECT outcome, count(*) AS n FROM load_outcomes GROUP BY outcome) o)) FROM load_outcomes;",
        "SELECT outcome, count(*) AS records FROM load_outcomes GROUP BY outcome ORDER BY outcome;",
        "COMMIT;",
        "",
    ]
    return "\n".join(out)


def run_psql(sql: str, psql: str) -> subprocess.CompletedProcess:
    return subprocess.run(shlex.split(psql), input=sql, text=True, capture_output=True)
