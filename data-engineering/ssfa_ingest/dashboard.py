"""Export the dashboard's datasets from Postgres as CSV files, with a manifest.

    python3 -m ssfa_ingest.cli dashboard-export [--out .data/dashboard/export]

Each dataset is one query, run through psql's \\copy, so the numbers on the dashboard always come
from the database and never from hand edits. Publishing the files to the dashboard artifact is a
separate step (uploading them as assets and pointing the datasets at them).
Only English rows are exported for Acts and bills: each French document mirrors its English one.
"""
from __future__ import annotations

import csv
import hashlib
import json
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROYAL_ASSENT = "(SELECT event_date FROM legal.legislative_events e WHERE e.bill_id = b.id AND e.event_type = 'royal_assent')"
FIRST_READING = "(SELECT min(event_date) FROM legal.legislative_events e WHERE e.bill_id = b.id AND e.event_type = 'first_reading')"
GOVERNMENT = "(b.bill_type ILIKE '%government%')"

# name -> (title, description, query)
DATASETS: dict[str, tuple[str, str, str]] = {
    "sessions": ("Bills per session",
                 "Per parliamentary session since 1994: bills introduced and how many became law, government and other bills.",
                 f"""
WITH x AS (
  SELECT split_part(replace(d.canonical_identifier, 'CA/bill/', ''), '/', 1) AS session,
         {FIRST_READING} AS fr, {ROYAL_ASSENT} IS NOT NULL AS law, {GOVERNMENT} AS gov
    FROM legal.bills b JOIN core.documents d ON d.id = b.document_id AND d.language = 'en')
SELECT session, split_part(session, '-', 1)::int AS parliament, split_part(session, '-', 2)::int AS session_number,
       extract(year FROM min(fr))::int AS first_year, count(*) AS bills,
       count(*) FILTER (WHERE law) AS became_law, count(*) FILTER (WHERE NOT law) AS did_not,
       count(*) FILTER (WHERE gov) AS government_bills, count(*) FILTER (WHERE gov AND law) AS government_became_law,
       count(*) FILTER (WHERE NOT gov) AS other_bills, count(*) FILTER (WHERE NOT gov AND law) AS other_became_law
  FROM x GROUP BY session ORDER BY parliament, session_number"""),
    "assent_days": ("Days to Royal Assent",
                    "Every bill that became law since 1994: days from first reading to Royal Assent.",
                    f"""
SELECT * FROM (
  SELECT split_part(replace(d.canonical_identifier, 'CA/bill/', ''), '/', 1) AS session,
         replace(d.canonical_identifier, 'CA/bill/', '') AS bill,
         CASE WHEN {GOVERNMENT} THEN 'government' ELSE 'other' END AS kind, b.bill_type,
         {FIRST_READING} AS first_reading, {ROYAL_ASSENT} AS royal_assent,
         {ROYAL_ASSENT} - {FIRST_READING} AS days
    FROM legal.bills b JOIN core.documents d ON d.id = b.document_id AND d.language = 'en') x
 WHERE royal_assent IS NOT NULL AND first_reading IS NOT NULL ORDER BY royal_assent, bill"""),
    "all_acts": ("All consolidated Acts",
                 "Every federal Act consolidated today (English), with how many bills since 1994 amended it, the bill that enacted it if any, and its review status.",
                 """
WITH l AS (SELECT l.*, (SELECT event_date FROM legal.legislative_events e WHERE e.bill_id = l.bill_id AND e.event_type = 'royal_assent') ra
             FROM legal.bill_act_links l)
SELECT replace(ad.canonical_identifier, 'CA/act/', '') AS act, ad.title AS act_title,
       count(DISTINCT l.bill_id) FILTER (WHERE l.link_type = 'amends') AS amending_bills,
       min(l.ra) FILTER (WHERE l.link_type = 'amends') AS first_amended, max(l.ra) FILTER (WHERE l.link_type = 'amends') AS last_amended,
       max(replace(bd.canonical_identifier, 'CA/bill/', '')) FILTER (WHERE l.link_type = 'enacts') AS enacted_by,
       max(l.ra) FILTER (WHERE l.link_type = 'enacts') AS enacted_royal_assent,
       (SELECT count(*) FROM legal.legal_versions v WHERE v.instrument_id = i.id AND v.superseded_at IS NULL) AS versions,
       ad.verification_status AS status
  FROM core.documents ad JOIN legal.instruments i ON i.document_id = ad.id
  LEFT JOIN l ON l.instrument_id = i.id LEFT JOIN legal.bills b ON b.id = l.bill_id
  LEFT JOIN core.documents bd ON bd.id = b.document_id
 WHERE ad.document_type = 'act' AND ad.language = 'en'
 GROUP BY ad.canonical_identifier, ad.title, i.id, ad.verification_status ORDER BY amending_bills DESC, act"""),
    "acts_by_year": ("Acts changed per year",
                     "Per year of Royal Assent since 1994: Acts enacted, Acts amended and amending bills, counting each once.",
                     """
SELECT extract(year FROM e.event_date)::int AS year,
       count(DISTINCT l.instrument_id) FILTER (WHERE l.link_type = 'enacts') AS acts_enacted,
       count(DISTINCT l.instrument_id) FILTER (WHERE l.link_type = 'amends') AS acts_amended,
       count(DISTINCT l.bill_id) FILTER (WHERE l.link_type = 'amends') AS amending_bills
  FROM legal.bill_act_links l JOIN legal.bills b ON b.id = l.bill_id
  JOIN core.documents d ON d.id = b.document_id AND d.language = 'en'
  JOIN legal.legislative_events e ON e.bill_id = b.id AND e.event_type = 'royal_assent'
 GROUP BY 1 ORDER BY 1"""),
    "enactments": ("Acts enacted since 1994",
                   "Every consolidated Act enacted by a LEGISinfo bill, with first reading, Royal Assent and days between.",
                   f"""
SELECT replace(ad.canonical_identifier, 'CA/act/', '') AS act, ad.title AS act_title,
       replace(bd.canonical_identifier, 'CA/bill/', '') AS bill, l.citation,
       {FIRST_READING} AS first_reading, {ROYAL_ASSENT} AS royal_assent, {ROYAL_ASSENT} - {FIRST_READING} AS days_to_assent
  FROM legal.bill_act_links l JOIN legal.bills b ON b.id = l.bill_id
  JOIN core.documents bd ON bd.id = b.document_id AND bd.language = 'en'
  JOIN legal.instruments i ON i.id = l.instrument_id JOIN core.documents ad ON ad.id = i.document_id
 WHERE l.link_type = 'enacts' AND {ROYAL_ASSENT} IS NOT NULL ORDER BY royal_assent DESC, act"""),
    "act_versions": ("Act versions",
                     "Every distinct text of every consolidated Act (English) and when it took effect. History goes back to 2003 where fetched.",
                     """
SELECT replace(d.canonical_identifier, 'CA/act/', '') AS act, v.version_number, v.valid_from, v.valid_to,
       v.valid_from_precision AS precision
  FROM core.documents d JOIN legal.instruments i ON i.document_id = d.id
  JOIN legal.legal_versions v ON v.instrument_id = i.id AND v.superseded_at IS NULL
 WHERE d.document_type = 'act' AND d.language = 'en' ORDER BY act, v.valid_from"""),
    "act_bills": ("Bills that changed each Act",
                  "Every link from a bill to a consolidated Act (English), with Royal Assent and the bill's title.",
                  f"""
SELECT replace(ad.canonical_identifier, 'CA/act/', '') AS act, replace(bd.canonical_identifier, 'CA/bill/', '') AS bill,
       l.link_type, l.citation, {ROYAL_ASSENT} AS royal_assent, bd.title AS bill_title
  FROM legal.bill_act_links l JOIN legal.bills b ON b.id = l.bill_id
  JOIN core.documents bd ON bd.id = b.document_id AND bd.language = 'en'
  JOIN legal.instruments i ON i.id = l.instrument_id JOIN core.documents ad ON ad.id = i.document_id
 WHERE {ROYAL_ASSENT} IS NOT NULL ORDER BY act, royal_assent"""),
    "review_status": ("Review status",
                      "Documents by type and verification status (both languages), and review queue progress.",
                      """
SELECT 'documents' AS kind, document_type::text AS name, verification_status::text AS status, count(*) AS n
  FROM core.documents GROUP BY 2, 3
UNION ALL
SELECT 'queue', queue, status, count(*) FROM research.review_items GROUP BY 2, 3
ORDER BY 1, 2, 3"""),
}


def default_psql() -> list[str]:
    import os
    user, db = os.environ.get("POSTGRES_USER", "ssfa"), os.environ.get("POSTGRES_DB", "ssfa")
    return shlex.split(os.environ.get("SSFA_PSQL") or f"docker compose exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U {user} -d {db}")


def export(out: Path, psql: list[str] | None = None, names: list[str] | None = None) -> dict:
    psql = psql or default_psql()
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "datasets": {}}
    for name, (title, description, query) in DATASETS.items():
        if names and name not in names:
            continue
        sql = " ".join(query.split())
        proc = subprocess.run(psql + ["-c", f"\\copy ({sql}) TO STDOUT WITH CSV HEADER"], capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(f"{name}: {proc.stderr.decode(errors='replace').strip()}")
        path = out / f"{name}.csv"
        path.write_bytes(proc.stdout)
        rows = sum(1 for _ in csv.reader(proc.stdout.decode("utf-8").splitlines())) - 1
        manifest["datasets"][name] = {"file": path.name, "title": title, "description": description, "rows": rows,
                                      "bytes": len(proc.stdout), "sha256": hashlib.sha256(proc.stdout).hexdigest()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


def dataset_documents(export_dir: Path, urls: dict[str, str]) -> dict[str, dict]:
    """The dashboard's dataset documents (datasets/<name>), once each CSV is uploaded at urls[name]."""
    manifest = json.loads((export_dir / "manifest.json").read_text())
    updated = {"at": manifest["exported_at"], "by": "ssfa_ingest dashboard-export, from the project's Postgres database"}
    docs = {}
    for name, d in manifest["datasets"].items():
        if name not in urls:
            raise KeyError(f"no uploaded url for {name}")
        docs[name] = {"title": d["title"], "description": d["description"], "fixed": True, "updated": updated,
                      "source": {"kind": "file", "url": urls[name], "name": d["file"], "format": "csv"}}
    return docs
