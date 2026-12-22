"""Automated consistency check of every law against its stored source files (ADR-018).

This is a machine check, not a review. It never changes verification_status and never writes to
research.reviews: a record becomes "checked by a person" only through research.record_review
(ADR-006, ADR-014). Its output is a worklist that tells reviewers where to look first.

Checks, per record (one canonical law, EN and FR):
  file      the stored original exists and its SHA-256 matches its name and the database
  source    re-reading the original gives the same title, language, chapter or number,
            text fingerprint, dates and section count that the database holds
  timeline  versions are in order, without gaps or overlaps, none in the future
  language  English and French have the same versions, dates and structure
  link      a regulation is linked to the Act it is made under
  one-language  a version exists in one language only because only that language's wording
            changed on that date: the other language's original for the date is stored and its
            text is the same as before, so it rightly continues the previous version
  markup    the English and French originals tag the same section differently (for example one
            marks the placeholder "[Amendment]" as repealed and the other does not); the record
            matches its originals, but counts derived from the tagging differ between languages
"""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
import hashlib
import json
import subprocess
from collections import defaultdict
from datetime import date
from pathlib import Path

from .connectors.curated import element_text
from .connectors.federal.justice_laws import NotAStatuteError, parse_statute
from .connectors.federal.justice_regulations import parse_regulation

ROWS_SQL = r"""
SELECT json_build_object(
  'canonical', d.canonical_identifier, 'lang', d.language, 'type', d.document_type::text,
  'title', d.title, 'status', d.verification_status::text,
  'version', lv.version_number, 'valid_from', lv.valid_from, 'valid_to', lv.valid_to,
  'precision', lv.valid_from_precision::text, 'text_checksum', lv.text_checksum,
  'version_checksum', dv.checksum, 'file_uri', f.file_uri, 'file_checksum', f.checksum,
  'meta', dv.metadata - 'sections' - 'amending_citations',
  'linked', (SELECT count(*) FROM legal.relationships r
             WHERE r.relationship_type = 'regulates_under' AND r.source_instrument_id = i.id))
FROM core.documents d
JOIN legal.instruments i ON i.document_id = d.id
JOIN legal.legal_versions lv ON lv.instrument_id = i.id AND lv.superseded_at IS NULL
JOIN core.document_versions dv ON dv.id = lv.source_version_id
LEFT JOIN core.document_files f ON f.version_id = dv.id
WHERE d.document_type IN ('act', 'regulation', 'constitutional_provision')
ORDER BY d.canonical_identifier, d.language, lv.version_number
"""

# severity: how much a reviewer should care
SEVERITY = {"file": "high", "source": "high", "timeline": "medium", "language": "medium", "link": "low", "markup": "low", "one-language": "low"}

SILVER_SOURCES = ("justice-laws-xml", "justice-laws-pit")


class SilverIndex:
    """Text fingerprints of every stored original, by law, language and start date (read on demand)."""

    def __init__(self, data_root: Path | None):
        self.data_root = data_root
        self._index: dict[tuple[str, str], dict[str, set[str]]] | None = None

    def get(self, canonical: str, lang: str) -> dict[str, set[str]]:
        if self._index is None:
            self._index = defaultdict(lambda: defaultdict(set))
            for src in SILVER_SOURCES:
                path = self.data_root / "silver" / src / "records.jsonl" if self.data_root else None
                if not path or not path.exists():
                    continue
                with open(path, encoding="utf-8") as fh:
                    for line in fh:
                        r = json.loads(line)
                        if r.get("valid_from") and r.get("text_checksum"):
                            self._index[(r["canonical_identifier"], r["language"])][r["valid_from"]].add(r["text_checksum"])
        return self._index.get((canonical, lang), {})


def fetch_rows(psql: list[str]) -> list[dict]:
    proc = subprocess.run(psql + ["-X", "-At", "-c", ROWS_SQL], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"psql failed: {proc.stderr.strip()[-400:]}")
    out = proc.stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def _iso(v) -> str | None:
    return v.isoformat() if isinstance(v, date) else v


def check_version(row: dict, data_root: Path, today: date) -> list[tuple[str, str]]:
    """Findings for one stored version: (kind, message)."""
    found: list[tuple[str, str]] = []
    v = f"v{row['version']}"
    uri = row["file_uri"]
    if not uri:
        return [("file", f"{v}: no stored original")]
    path = data_root / uri
    if not path.exists():
        return [("file", f"{v}: stored original missing ({uri})")]
    content = path.read_bytes()
    sha = hashlib.sha256(content).hexdigest()
    if sha != path.stem:
        found.append(("file", f"{v}: original's SHA-256 does not match its file name"))
    if row["file_checksum"] and sha != row["file_checksum"].strip():
        found.append(("file", f"{v}: original's SHA-256 does not match the database"))
    if row["valid_from"] and date.fromisoformat(row["valid_from"]) > today:
        found.append(("timeline", f"{v}: starts in the future ({row['valid_from']})"))
    meta = row["meta"] or {}

    if row["type"] == "constitutional_provision":
        el = meta.get("element_id")
        if el and row["text_checksum"]:
            try:
                fp = hashlib.sha256(element_text(content, el).encode("utf-8")).hexdigest()
            except (ValueError, Exception) as e:  # noqa: BLE001 - report, never crash
                return found + [("source", f"{v}: cannot re-read element {el}: {e}")]
            if fp != row["text_checksum"].strip():
                found.append(("source", f"{v}: text of element {el} no longer matches its fingerprint"))
        return found

    try:
        parsed = parse_regulation(content) if row["type"] == "regulation" else parse_statute(content)
    except (NotAStatuteError, Exception) as e:  # noqa: BLE001
        return found + [("source", f"{v}: original cannot be read: {e}")]

    def differ(label, ours, theirs):
        if (ours or None) != (theirs or None):
            found.append(("source", f"{v}: {label} is {ours!r} here but {theirs!r} in the original"))

    if parsed["language"] != row["lang"]:
        differ("language", row["lang"], parsed["language"])
    differ("text fingerprint", (row["text_checksum"] or "").strip()[:12], parsed["text_checksum"][:12])
    if row["type"] == "act":
        ch = row["canonical"].split("/", 2)[2]
        differ("chapter", ch, parsed["chapter"])
        differ("enactment date", meta.get("enacted_on"), _iso(parsed["enacted_on"]))
    else:
        differ("regulation number", meta.get("number"), parsed["number"])
        differ("registration date", meta.get("registered_on"), _iso(parsed["registered_on"]))
    differ("section count", meta.get("section_count"), parsed["section_count"])
    differ("point-in-time date", meta.get("pit_date"), _iso(parsed["pit_date"]))
    if row["version"] == row.get("_latest"):
        title = parsed["short_title"] or parsed["long_title"]
        differ("title", row["title"], title)
    return found


def _norm_label(label: str) -> str:
    return re.sub(r"\s+et\s+", " and ", re.sub(r"\s+à\s+", " to ", " ".join((label or "").split())))


def _section_texts(path: Path) -> dict[str, tuple[bool, str]]:
    """label -> (whole section tagged repealed, its text) for the top-level sections of one original."""
    root = ET.fromstring(path.read_bytes())
    body = root.find("Body")
    out = {}
    for sec in (body.iterfind("Section") if body is not None else []):
        text = sec.find("Text")
        words = " ".join(" ".join(text.itertext()).split()) if text is not None else ""
        out[_norm_label(sec.findtext("Label") or "")] = (sec.find("./Text/Repealed") is not None, words)
    return out


def repealed_tagging(en: dict, fr: dict, data_root: Path) -> list[str]:
    """Sections whose repealed tagging differs between the two latest originals, described."""
    a, b = _section_texts(data_root / en["file_uri"]), _section_texts(data_root / fr["file_uri"])
    out = []
    for label in a:
        if label in b and a[label][0] != b[label][0]:
            tagged = "French" if b[label][0] else "English"
            out.append(f"s. {label}: tagged repealed only in {tagged} (EN {a[label][1][:40]!r}, FR {b[label][1][:40]!r})")
    return out


def unchanged_in_other(canonical: str, other: str, day: str, other_rows: list[dict], silver: SilverIndex | None) -> bool:
    """True when the other language's original for `day` is stored with the text of the version in force then."""
    if silver is None:
        return False
    stored = silver.get(canonical, other).get(day, set())
    current = [r for r in other_rows if r["valid_from"] and r["valid_from"] <= day and (r["valid_to"] is None or r["valid_to"] > day)]
    return bool(stored) and bool(current) and (current[0]["text_checksum"] or "").strip() in stored


def check_group(canonical: str, rows: list[dict], data_root: Path | None = None,
                silver: SilverIndex | None = None) -> list[tuple[str, str]]:
    """Timeline, language and link findings for one law."""
    found: list[tuple[str, str]] = []
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_lang[r["lang"]].append(r)
    for lang, vs in by_lang.items():
        vs.sort(key=lambda r: r["version"])
        for a, b in zip(vs, vs[1:]):
            if a["valid_from"] and b["valid_from"] and a["valid_from"] >= b["valid_from"]:
                found.append(("timeline", f"{lang}: v{b['version']} does not start after v{a['version']}"))
            if a["valid_to"] is None:
                found.append(("timeline", f"{lang}: v{a['version']} is open-ended but v{b['version']} follows it"))
            elif b["valid_from"] and a["valid_to"] != b["valid_from"]:
                kind = "gap" if a["valid_to"] < b["valid_from"] else "overlap"
                found.append(("timeline", f"{lang}: {kind} between v{a['version']} (to {a['valid_to']}) and v{b['version']} (from {b['valid_from']})"))
        if vs and vs[-1]["valid_to"] is not None:
            found.append(("timeline", f"{lang}: latest version v{vs[-1]['version']} has an end date ({vs[-1]['valid_to']})"))

    if set(by_lang) != {"en", "fr"}:
        have = ", ".join(sorted(by_lang)) or "none"
        found.append(("language", f"only in {have}"))
    else:
        en = {r["valid_from"] for r in by_lang["en"]}
        fr = {r["valid_from"] for r in by_lang["fr"]}
        if en != fr:
            for days, lang, other, name in ((sorted(en - fr), "en", "fr", "English"), (sorted(fr - en), "fr", "en", "French")):
                explained = [d for d in days if unchanged_in_other(canonical, other, d, by_lang[other], silver)]
                rest = [d for d in days if d not in explained]
                if explained:
                    found.append(("one-language", f"wording changed only in {name} on {', '.join(explained[:4])}"
                                                  f"{'…' if len(explained) > 4 else ''}; the other language's original for that date "
                                                  "is stored and unchanged"))
                if rest:
                    found.append(("language", f"versions only in {name} from {', '.join(rest[:4])}{'…' if len(rest) > 4 else ''}"))
        le, lf = by_lang["en"][-1], by_lang["fr"][-1]
        me, mf = le["meta"] or {}, lf["meta"] or {}
        for key, label in (("section_count", "section count"), ("enacted_on", "enactment date"),
                           ("enacted_by", "enacting statute"), ("registered_on", "registration date"),
                           ("repealed_section_count", "repealed sections")):
            if key in me and key in mf and me[key] != mf[key]:
                detail = []
                if key == "repealed_section_count" and data_root and le["file_uri"] and lf["file_uri"]:
                    try:
                        detail = repealed_tagging(le, lf, data_root)
                    except (OSError, ET.ParseError):
                        detail = []
                if detail:
                    found.append(("markup", f"latest repealed sections: English {me[key]}, French {mf[key]}; "
                                            + "; ".join(detail)))
                else:
                    found.append(("language", f"latest {label}: English {me[key]!r}, French {mf[key]!r}"))

    if rows[0]["type"] == "regulation" and not any(r["linked"] for r in rows):
        meta = next((r["meta"] for r in rows if r["lang"] == "en" and r["meta"]), rows[-1]["meta"]) or {}
        named = meta.get("enabling_acts") or meta.get("lookup_enabling_acts") or []
        if named:
            acts = ", ".join(f"{a.get('name') or a.get('chapter')} ({a.get('chapter')})" if isinstance(a, dict) else str(a)
                             for a in named[:3])
            found.append(("link", f"made under {acts}, which is not among the Acts held here (often a repealed Act)"))
        else:
            authority = (meta.get("enabling_authority") or "").strip()
            found.append(("link", "the original names no enabling Act" + (f"; its authority reads {authority[:80]!r}" if authority else
                                  " (orders and proclamations are often made under the royal prerogative)")))
    return found


def run(psql: list[str], data_root: Path, out_dir: Path, today: date | None = None, rows: list[dict] | None = None) -> dict:
    today = today or date.today()
    rows = rows if rows is not None else fetch_rows(psql)
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r["canonical"]].append(r)
    findings: list[dict] = []
    clean: list[dict] = []
    silver = SilverIndex(data_root)
    for canonical, rs in groups.items():
        latest = {}
        for r in rs:
            latest[r["lang"]] = max(latest.get(r["lang"], 0), r["version"])
        items: list[tuple[str, str]] = []
        for r in rs:
            r["_latest"] = latest[r["lang"]]
            items += [(k, f"{r['lang']} {m}") for k, m in check_version(r, data_root, today)]
        items += check_group(canonical, rs, data_root, silver)
        title = next((r["title"] for r in rs if r["lang"] == "en"), rs[0]["title"])
        base = {"canonical": canonical, "title": title, "type": rs[0]["type"],
                "versions": len(rs), "status": sorted({r["status"] for r in rs})}
        if items:
            for kind, msg in items:
                findings.append({**base, "kind": kind, "severity": SEVERITY[kind], "finding": msg})
        else:
            clean.append(base)

    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["severity"]], f["kind"], f["canonical"]))
    flagged = sorted({f["canonical"] for f in findings})
    summary = {
        "checked_on": today.isoformat(), "laws": len(groups), "versions": len(rows),
        "laws_flagged": len(flagged), "laws_clean": len(clean), "laws_by_highest_severity": {
            k: len({f["canonical"] for f in findings if f["severity"] == k}
                   - {f["canonical"] for f in findings if order[f["severity"]] < order[k]}) for k in order},
        "findings_by_kind": {k: sum(f["kind"] == k for f in findings) for k in SEVERITY},
        "laws_by_kind": {k: len({f["canonical"] for f in findings if f["kind"] == k}) for k in SEVERITY},
        "note": "Automated check, not a review. Nothing here changes a record's verification status.",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / f"autocheck-{today.isoformat()}"
    with open(f"{stem}-findings.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["severity", "kind", "canonical", "title", "type", "finding", "versions"], extrasaction="ignore")
        w.writeheader(); w.writerows(findings)
    with open(f"{stem}-clean.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["canonical", "title", "type", "versions"], extrasaction="ignore")
        w.writeheader(); w.writerows(sorted(clean, key=lambda c: c["canonical"]))
    Path(f"{stem}-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    Path(f"{stem}.md").write_text(worklist(summary, findings), encoding="utf-8")
    summary["files"] = [f"{stem}.md", f"{stem}-findings.csv", f"{stem}-clean.csv", f"{stem}-summary.json"]
    return summary


KIND_TEXT = {
    "file": "The stored original is missing or altered",
    "source": "The record disagrees with its own original",
    "timeline": "Versions out of order, overlapping or with gaps",
    "language": "English and French disagree",
    "link": "Missing link to an enabling Act",
    "one-language": "Wording changed in one language only (explained)",
    "markup": "The English and French originals tag sections differently",
}
WHAT_TO_DO = {
    "file": "Re-fetch the original before reviewing; do not review against a damaged file.",
    "source": "Compare the record with the official page; a mismatch here is a pipeline error to report.",
    "timeline": "Check the version dates against the official point-in-time list.",
    "language": "Check whether the other language exists officially; if it does, it is missing here.",
    "link": "Check the regulation's enabling authority on its official page.",
    "one-language": "Usually nothing: confirm on the official page that only one language changed that day.",
    "markup": "Nothing in the record is wrong. The repealed-section count shown for one language follows the source's tagging; note it if you review this law.",
}


def worklist(summary: dict, findings: list[dict]) -> str:
    lines = [f"# Automated check, {summary['checked_on']}", "",
             "**This is a machine check, not a review.** No record's status changed. A law shows as "
             "checked by a person only after a registered reviewer records a review.", "",
             f"- Laws checked: {summary['laws']} ({summary['versions']} versions, English and French)",
             f"- Nothing flagged: {summary['laws_clean']}",
             f"- Flagged: {summary['laws_flagged']} (by most serious finding: "
             + ", ".join(f"{n} {k}" for k, n in summary["laws_by_highest_severity"].items()) + ")", ""]
    for kind in ("file", "source", "timeline", "language", "link", "one-language", "markup"):
        rows = [f for f in findings if f["kind"] == kind]
        if not rows:
            continue
        lines += [f"## {KIND_TEXT[kind]} ({len({r['canonical'] for r in rows})}, {SEVERITY[kind]})", "",
                  f"What to do: {WHAT_TO_DO[kind]}", "", "| Law | Finding |", "| --- | --- |"]
        for r in rows:
            lines.append(f"| {r['title']} (`{r['canonical']}`) | {r['finding'].replace('|', '/')} |")
        lines.append("")
    none = [k for k in SEVERITY if not any(f["kind"] == k for f in findings)]
    if none:
        lines += ["## Checks with nothing found", ""] + [f"- {KIND_TEXT[k]}" for k in none] + [""]
    return "\n".join(lines)
