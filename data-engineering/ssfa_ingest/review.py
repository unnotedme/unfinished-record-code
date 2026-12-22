"""Human review from the command line (ADR-014).

    review add-reviewer NAME --added-by NAME [--care]
    review seed                      queue the research backlog's subjects
    review queue [--all]             what is waiting
    review show ITEM                 everything a reviewer needs, with the sources to check
    review record ITEM --reviewer NAME --decision verified|rejected|needs_correction
                  --languages en,fr --tests yyyyy --source URL [--source URL ...]
                  [--categories DEI-03,DEI-07] [--notes TEXT]
                  [--function protective --effects expanded_access_to_rights,... --rationale TEXT]

The tool fills in nothing a reviewer must decide: every answer comes from the command line, and
the database refuses a review that breaks the rules (research.record_review in migration 0006).
Standard library only: SQL goes to psql, like the loader.
"""
from __future__ import annotations

import csv
import json
import os
import shlex
import subprocess
from pathlib import Path

from .load import lit

TESTS = ["canadian_connection", "historical_relevance", "substantive_relevance",
         "research_relevance", "source_traceability"]
TEST_LABELS = {
    "canadian_connection": "Canadian connection",
    "historical_relevance": "Historical relevance (1867–2026)",
    "substantive_relevance": "Substantive relevance (equality, rights, accessibility, restriction…)",
    "research_relevance": "Research relevance",
    "source_traceability": "Source traceability",
}


class ReviewError(Exception):
    pass


def default_psql() -> str:
    user, db = os.environ.get("POSTGRES_USER", "ssfa"), os.environ.get("POSTGRES_DB", "ssfa")
    return os.environ.get("SSFA_PSQL") or f"docker compose exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U {user} -d {db}"


def run_sql(sql: str, psql: str) -> str:
    """Run a script in one transaction; return its last query's single value."""
    script = "\\set ON_ERROR_STOP 1\nSET client_encoding = 'UTF8';\nSET standard_conforming_strings = on;\n" + sql
    proc = subprocess.run(shlex.split(psql) + ["-At", "-1"], input=script, text=True, capture_output=True)
    if proc.returncode != 0:
        lines = [l for l in proc.stderr.splitlines() if "ERROR" in l] or proc.stderr.strip().splitlines()
        raise ReviewError(lines[0].split("ERROR:", 1)[-1].strip() if lines else "psql failed")
    out = [l for l in proc.stdout.splitlines() if l.strip()]
    return out[-1] if out else ""


def parse_tests(value: str) -> dict:
    v = value.strip().lower()
    if len(v) != 5 or any(c not in "yn" for c in v):
        raise ReviewError("--tests takes five letters, y or n, in this order: " + ", ".join(TEST_LABELS[t] for t in TESTS))
    return {t: c == "y" for t, c in zip(TESTS, v)}


def seed_sql(backlog: Path, mapping: Path, queue: str = "seed-backlog") -> str:
    maps = {r["priority"]: r for r in csv.DictReader(open(mapping, encoding="utf-8"))}
    out = []
    for r in csv.DictReader(open(backlog, encoding="utf-8")):
        m = maps.get(r["priority"])
        group = ("NULL::uuid" if not m else
                 f"(SELECT language_group_id FROM core.documents WHERE canonical_identifier = {lit(m['canonical_identifier'])} "
                 "AND language = 'en')")
        out.append(
            "INSERT INTO research.review_items (queue, priority, subject, language_group_id, status, guidance, mapping_note) "
            f"SELECT {lit(queue)}, {int(r['priority'])}, {lit(r['subject'])}, g, "
            "CASE WHEN g IS NULL THEN 'needs_source' ELSE 'open' END, "
            f"{lit(r.get('research_notes') or None)}, {lit(m['mapping_note'] if m else None)} "
            f"FROM (SELECT {group} AS g) x ON CONFLICT (queue, subject) DO UPDATE SET "
            # a subject that was waiting for a source opens once its document exists; nothing else changes
            "language_group_id = EXCLUDED.language_group_id, status = EXCLUDED.status, mapping_note = EXCLUDED.mapping_note "
            "WHERE research.review_items.status = 'needs_source' AND EXCLUDED.language_group_id IS NOT NULL;")
    out.append(f"SELECT jsonb_build_object('open', count(*) FILTER (WHERE status = 'open'), "
               f"'needs_source', count(*) FILTER (WHERE status = 'needs_source')) FROM research.review_items WHERE queue = {lit(queue)};")
    return "\n".join(out)


def record_sql(item: int, reviewer: str, decision: str, languages: list[str], tests: dict, categories: list[str],
               sources: list[str], notes: str | None, interpretation: dict | None) -> str:
    if not languages or any(l not in ("en", "fr") for l in languages):
        raise ReviewError("--languages takes en, fr or en,fr: the languages you actually checked")
    if interpretation is not None:
        if not interpretation.get("document_function") or not interpretation.get("historical_effects"):
            raise ReviewError("an interpretation needs --function and --effects")
        if not (interpretation.get("rationale") or "").strip():
            raise ReviewError("an interpretation needs --rationale")
    cats = "ARRAY[" + ",".join(lit(c) for c in categories) + "]::text[]" if categories else "'{}'::text[]"
    srcs = "ARRAY[" + ",".join(lit(s) for s in sources) + "]::text[]" if sources else "'{}'::text[]"
    interp = f"{lit(interpretation)}::jsonb" if interpretation else "NULL"
    langs = "ARRAY[" + ",".join(lit(l) for l in languages) + "]"
    return f"""
DO $$
DECLARE
  d RECORD; n INTEGER := 0; grp UUID;
BEGIN
  SELECT language_group_id INTO grp FROM research.review_items WHERE id = {int(item)};
  IF grp IS NULL THEN RAISE EXCEPTION 'review item {int(item)} does not exist or has no document yet'; END IF;
  FOR d IN SELECT id, language FROM core.documents WHERE language_group_id = grp AND language = ANY ({langs}) LOOP
    PERFORM research.record_review(d.id, {lit(reviewer)}, {lit(decision)}, {lit(tests)}::jsonb, {cats}, {srcs},
                                   {lit(notes)}, {interp}, {int(item)});
    n := n + 1;
  END LOOP;
  IF n <> cardinality({langs}) THEN RAISE EXCEPTION 'item {int(item)} has no document in every language given'; END IF;
END $$;
SELECT jsonb_agg(jsonb_build_object('language', d.language, 'status', d.verification_status, 'item_status', i.status))
  FROM research.review_items i JOIN core.documents d ON d.language_group_id = i.language_group_id
 WHERE i.id = {int(item)};"""


def show_sql(item: int) -> str:
    return f"""
WITH i AS (SELECT * FROM research.review_items WHERE id = {int(item)}),
docs AS (SELECT d.* FROM core.documents d, i WHERE d.language_group_id = i.language_group_id)
SELECT jsonb_build_object(
  'item', (SELECT to_json(i) FROM i),
  'documents', (SELECT json_agg(json_build_object(
      'language', d.language, 'canonical', d.canonical_identifier, 'title', d.title, 'type', d.document_type,
      'status', d.verification_status, 'verified_by', d.verified_by,
      'sources', (SELECT json_agg(json_build_object('source', s.source_id, 'url', s.source_url, 'retrieved', s.retrieved_at::date))
                    FROM core.document_sources s WHERE s.document_id = d.id),
      'in_force_today', (SELECT json_build_object('version', v.version_number, 'from', v.valid_from, 'precision', v.valid_from_precision)
                    FROM legal.instruments ins, legal.version_in_force(ins.id, current_date) v WHERE ins.document_id = d.id),
      'versions', (SELECT count(*) FROM legal.instruments ins JOIN legal.legal_versions v ON v.instrument_id = ins.id
                    WHERE ins.document_id = d.id AND v.superseded_at IS NULL),
      'events', (SELECT json_agg(json_build_object('type', e.event_type, 'chamber', e.chamber, 'date', e.event_date) ORDER BY e.event_date)
                    FROM legal.bills b JOIN legal.legislative_events e ON e.bill_id = b.id WHERE b.document_id = d.id),
      'bill_changed', (SELECT json_agg(json_build_object('link', l.link_type, 'act', ad.canonical_identifier, 'citation', l.citation))
                    FROM legal.bills b JOIN legal.bill_act_links l ON l.bill_id = b.id JOIN legal.instruments ins ON ins.id = l.instrument_id
                    JOIN core.documents ad ON ad.id = ins.document_id WHERE b.document_id = d.id),
      'changed_by_bills', (SELECT json_build_object('enacted_by', max(bd.canonical_identifier) FILTER (WHERE l.link_type = 'enacts'),
                                                    'amending_bills', count(*) FILTER (WHERE l.link_type = 'amends'))
                    FROM legal.instruments ins JOIN legal.bill_act_links l ON l.instrument_id = ins.id
                    JOIN legal.bills b ON b.id = l.bill_id JOIN core.documents bd ON bd.id = b.document_id WHERE ins.document_id = d.id),
      'assessment', (SELECT to_json(a) FROM research.inclusion_assessments a WHERE a.document_id = d.id),
      'categories', (SELECT json_agg(c.category_code ORDER BY c.category_code) FROM research.document_categories c WHERE c.document_id = d.id),
      'interpretations', (SELECT json_agg(json_build_object('reviewer', x.reviewer, 'function', x.document_function,
                            'effects', x.historical_effects, 'rationale', x.rationale)) FROM research.impact_interpretations x WHERE x.document_id = d.id),
      'reviews', (SELECT json_agg(json_build_object('reviewer', r.reviewer, 'decision', r.decision, 'at', r.reviewed_at::date, 'notes', r.notes)
                    ORDER BY r.reviewed_at) FROM research.reviews r WHERE r.document_id = d.id)
    ) ORDER BY d.language) FROM docs d),
  'taxonomy', (SELECT json_agg(json_build_object('code', code, 'name', name_en) ORDER BY code) FROM taxonomy.rights_categories)
);"""


def format_packet(p: dict) -> str:
    item = p.get("item")
    if not item:
        return "No such review item."
    lines = [f"Item {item['id']} · {item['queue']} · priority {item['priority']} · {item['status']}",
             f"Subject: {item['subject']}"]
    if item.get("guidance"):
        lines.append(f"Research notes: {item['guidance']}")
    if item.get("mapping_note"):
        lines.append(f"Why this record was proposed (check it): {item['mapping_note']}")
    if item["status"] == "needs_source":
        lines.append("\nNo document yet. This subject needs a source before it can be reviewed.")
        return "\n".join(lines)
    for d in p.get("documents") or []:
        lines += ["", f"[{d['language'].upper()}] {d['title']}", f"  {d['canonical']} · {d['type']} · status {d['status']}"
                  + (f" (verified by {d['verified_by']})" if d.get("verified_by") else "")]
        for s in d.get("sources") or []:
            lines.append(f"  Source to check: {s['url']}  ({s['source']}, retrieved {s['retrieved']})")
        if d.get("in_force_today"):
            v = d["in_force_today"]
            lines.append(f"  Text in force today: version {v['version']} of {d['versions']}, from {v['from']}"
                         + (" (on or before)" if v["precision"] == "on_or_before" else ""))
        for e in d.get("events") or []:
            lines.append(f"  {e['date']}  {e['type'].replace('_', ' ')}" + (f" ({e['chamber']})" if e.get("chamber") else ""))
        for l in d.get("bill_changed") or []:
            lines.append(f"  This bill {l['link']} {l['act']} ({l['citation']})")
        c = d.get("changed_by_bills") or {}
        if c.get("enacted_by") or c.get("amending_bills"):
            lines.append(f"  Bills since 1994: enacted by {c.get('enacted_by') or '— (before 1994)'}; amended by {c['amending_bills']}")
        if d.get("assessment"):
            a = d["assessment"]
            lines.append("  Inclusion tests (" + a["reviewer"] + "): " + "".join("y" if a[t] else "n" for t in TESTS))
        if d.get("categories"):
            lines.append("  Domains: " + ", ".join(d["categories"]))
        for x in d.get("interpretations") or []:
            lines.append(f"  Interpretation ({x['reviewer']}): {x['function']} → {', '.join(x['effects'])}. {x['rationale']}")
        for r in d.get("reviews") or []:
            lines.append(f"  Review {r['at']} by {r['reviewer']}: {r['decision']}" + (f" — {r['notes']}" if r.get("notes") else ""))
    lines += ["", "Inclusion tests, in order for --tests (y/n):"]
    lines += [f"  {n}. {TEST_LABELS[t]}" for n, t in enumerate(TESTS, 1)]
    lines += ["Domains for --categories:"] + [f"  {t['code']}  {t['name']}" for t in p.get("taxonomy") or []]
    lines += ["", "Check the record against its sources yourself. This tool never fills in an answer."]
    return "\n".join(lines)


def queue_sql(show_all: bool) -> str:
    where = "" if show_all else "WHERE status IN ('open', 'needs_source', 'deferred')"
    order = "array_position(ARRAY['open','needs_source','deferred','done'], q.status), q.priority"
    return (f"SELECT COALESCE(jsonb_agg(to_jsonb(q) ORDER BY {order}), '[]') FROM "
            f"(SELECT * FROM research.review_queue {where}) q;")


def format_queue(rows: list[dict]) -> str:
    if not rows:
        return "Nothing waiting."
    out = []
    for r in rows:
        out.append(f"{r['id']:>4}  p{r['priority']:<3} {r['status']:<12} {r['subject']}")
        if r.get("documents"):
            out.append(f"{'':>10}{r['documents']}")
        if r.get("deferred_reason"):
            out.append(f"{'':>10}deferred by {r['deferred_by']}: {r['deferred_reason']}")
    return "\n".join(out)


def item_action_sql(action: str, item: int, reviewer: str, reason: str) -> str:
    if action not in ("defer", "reopen"):
        raise ReviewError(f"unknown action {action}")
    if not (reason or "").strip():
        raise ReviewError(f"--reason is required to {action} an item")
    fn = "research.defer_item" if action == "defer" else "research.reopen_item"
    return f"SELECT {fn}({int(item)}, {lit(reviewer)}, {lit(reason)});"
