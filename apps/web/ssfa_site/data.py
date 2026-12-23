"""Read what the site shows from Postgres, as plain dicts.

What is left out on purpose (TERMS.md):
- LEGISinfo (bills, Royal Assent dates): Parliament's permission is needed to republish. Only with
  include_legisinfo=True, for a private preview.
- Human annotations (reviewer names, notes, interpretations, inclusion tests): not published until the
  governance group decides. Only whether a person has checked a record, and when.
"""
from __future__ import annotations

import json
import shlex
import subprocess

TYPES = ("act", "regulation", "constitutional_provision", "constitutional_amendment", "court_decision",
         "international_convention", "tribunal_decision", "historical_policy")

DOCUMENTS_SQL = f"""
SELECT jsonb_build_object(
  'canonical', d.canonical_identifier, 'lang', d.language, 'title', d.title, 'type', d.document_type,
  'status', d.verification_status, 'verified_on', d.verified_at::date, 'jurisdiction', d.jurisdiction_code,
  'legal_force', d.legal_force,
  'sources', (SELECT COALESCE(jsonb_agg(jsonb_build_object('source_id', s.source_id, 'url', s.source_url,
                     'retrieved', s.retrieved_at::date) ORDER BY s.retrieved_at DESC), '[]')
                FROM core.document_sources s WHERE s.document_id = d.id AND s.source_id <> 'legisinfo'),
  'meta', (SELECT v.metadata - 'sections' FROM core.document_versions v WHERE v.document_id = d.id
            ORDER BY v.metadata->>'current_to' DESC NULLS LAST, v.published_at DESC NULLS LAST,
                     -- undated versions (records entered by hand): the one read most recently
                     (SELECT max(ss.retrieved_at) FROM core.document_sources s JOIN audit.source_snapshots ss
                        ON ss.source_id = s.source_id AND ss.source_identifier = s.source_identifier AND ss.checksum = v.checksum
                       WHERE s.document_id = v.document_id) DESC NULLS LAST, v.id LIMIT 1),
  'versions', (SELECT COALESCE(jsonb_agg(jsonb_build_object('n', lv.version_number, 'from', lv.valid_from, 'to', lv.valid_to,
                      'precision', lv.valid_from_precision, 'file', f.file_uri) ORDER BY lv.valid_from, lv.version_number), '[]')
                 FROM legal.instruments i JOIN legal.legal_versions lv ON lv.instrument_id = i.id AND lv.superseded_at IS NULL
                 LEFT JOIN LATERAL (SELECT file_uri FROM core.document_files df WHERE df.version_id = lv.source_version_id
                                    ORDER BY df.file_uri LIMIT 1) f ON TRUE
                WHERE i.document_id = d.id),
  'regulations', (SELECT COALESCE(jsonb_agg(jsonb_build_object('canonical', rd.canonical_identifier, 'title', rd.title)
                         ORDER BY rd.title), '[]')
                    FROM legal.instruments ai JOIN legal.relationships r ON r.target_instrument_id = ai.id
                         AND r.relationship_type = 'regulates_under'
                    JOIN legal.instruments ri ON ri.id = r.source_instrument_id JOIN core.documents rd ON rd.id = ri.document_id
                   WHERE ai.document_id = d.id),
  'enabling', (SELECT COALESCE(jsonb_agg(jsonb_build_object('canonical', ad.canonical_identifier, 'title', ad.title)), '[]')
                 FROM legal.instruments ri JOIN legal.relationships r ON r.source_instrument_id = ri.id
                      AND r.relationship_type = 'regulates_under'
                 JOIN legal.instruments ai ON ai.id = r.target_instrument_id JOIN core.documents ad ON ad.id = ai.document_id
                WHERE ri.document_id = d.id)
)
FROM core.documents d
WHERE d.document_type::text IN ({", ".join("'" + t + "'" for t in TYPES)})
ORDER BY d.canonical_identifier, d.language;
"""

BILLS_SQL = """
SELECT jsonb_build_object('canonical', ad.canonical_identifier, 'lang', ad.language, 'bills',
  jsonb_agg(jsonb_build_object('bill', b.bill_number, 'session', b.parliament || '-' || b.session, 'link', l.link_type,
            'citation', l.citation,
            'assent', (SELECT max(e.event_date) FROM legal.legislative_events e WHERE e.bill_id = b.id AND e.event_type = 'royal_assent'))
            ORDER BY b.statute_year, b.statute_chapter))
FROM legal.bill_act_links l JOIN legal.bills b ON b.id = l.bill_id
JOIN legal.instruments ai ON ai.id = l.instrument_id JOIN core.documents ad ON ad.id = ai.document_id
GROUP BY ad.canonical_identifier, ad.language;
"""


SOURCES_SQL = """
SELECT jsonb_build_object('id', id, 'name', name, 'institution', institution, 'url', base_url, 'licence', licence)
FROM core.sources ORDER BY id;
"""


def default_psql() -> str:
    import os
    user, db = os.environ.get("POSTGRES_USER", "ssfa"), os.environ.get("POSTGRES_DB", "ssfa")
    return os.environ.get("SSFA_PSQL") or f"docker compose exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U {user} -d {db}"


def rows(sql: str, psql: str) -> list[dict]:
    proc = subprocess.run(shlex.split(psql) + ["-At"], input=sql, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "psql failed")
    return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]


def load(psql: str, include_legisinfo: bool = False) -> dict:
    docs = rows(DOCUMENTS_SQL, psql)
    bills = {}
    if include_legisinfo:
        bills = {(r["canonical"], r["lang"]): r["bills"] for r in rows(BILLS_SQL, psql)}
    sources = rows(SOURCES_SQL, psql)
    return {"documents": docs, "bills": bills, "sources": sources}
