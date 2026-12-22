"""Keeps research CSVs, vocabularies and the SQL schema consistent."""
import csv
import re
import unittest

from ssfa_ingest.vocab import REPO_ROOT, TAXONOMY_DIR, jurisdiction_codes, taxonomy_codes, vocabularies

MIGRATIONS = sorted((REPO_ROOT / "database" / "migrations").glob("*.sql"))
SQL = MIGRATIONS[0].read_text(encoding="utf-8")
LATER_SQL = "\n".join(p.read_text(encoding="utf-8") for p in MIGRATIONS[1:])


def sql_enum(name: str) -> list[str]:
    m = re.search(rf"CREATE TYPE {re.escape(name)} AS ENUM \((.*?)\);", SQL, re.S)
    assert m, name
    values = re.findall(r"'([^']+)'", m.group(1))
    # Values added by later migrations, in order.
    values += re.findall(rf"ALTER TYPE {re.escape(name)} ADD VALUE (?:IF NOT EXISTS )?'([^']+)'", LATER_SQL)
    return values


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class ResearchDataTests(unittest.TestCase):
    def test_taxonomy_has_14_domains_with_french_labels(self):
        rows = read_csv(TAXONOMY_DIR / "taxonomy.csv")
        self.assertEqual([r["code"] for r in rows], [f"DEI-{i:02d}" for i in range(1, 15)])
        self.assertTrue(all(r["name_en"] and r["name_fr"] for r in rows))

    def test_jurisdictions_cover_federal_and_all_13(self):
        rows = read_csv(TAXONOMY_DIR / "jurisdictions.csv")
        self.assertEqual(sum(r["level"] in ("provincial", "territorial") for r in rows), 13)
        self.assertIn("CA", jurisdiction_codes())

    def test_sql_enums_match_vocabularies(self):
        v = vocabularies()
        pairs = {
            "core.verification_status": "verification_status",
            "core.record_family": "record_family",
            "core.legal_force": "legal_force",
            "core.document_type": "document_type",
            "core.date_precision": "date_precision",
            "core.source_type": "source_type",
            "research.document_function": "document_function",
            "research.historical_effect": "historical_effect",
            "legal.relationship_type": "legal_relationship",
            "legal.legislative_event_type": "legislative_event",
        }
        for enum, key in pairs.items():
            self.assertEqual(sql_enum(enum), v[key], enum)

    def test_source_register_is_well_formed(self):
        rows = read_csv(REPO_ROOT / "research" / "source-register" / "sources.csv")
        ids = [r["source_id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        for r in rows:
            self.assertIn(r["source_type"], vocabularies()["source_type"], r["source_id"])
            self.assertIn(r["priority"], {"P0", "P1", "P2"})
            self.assertTrue(r["licence"], r["source_id"])

    def test_backlog_is_unverified_and_uses_known_codes(self):
        rows = read_csv(REPO_ROOT / "research" / "backlog" / "seed_backlog.csv")
        self.assertEqual(len(rows), 20)
        v = vocabularies()
        for r in rows:
            self.assertEqual(r["status"], "discovered", r["subject"])
            self.assertIn(r["candidate_document_type"], v["document_type"], r["subject"])
            self.assertIn(r["candidate_jurisdiction"], jurisdiction_codes(), r["subject"])
            for code in filter(None, r["candidate_domains"].split(";")):
                self.assertIn(code, taxonomy_codes(), r["subject"])

    def test_seed_sql_is_up_to_date(self):
        import subprocess, sys
        out = subprocess.run([sys.executable, str(REPO_ROOT / "database" / "seeds" / "generate.py")],
                             capture_output=True, text=True, check=True).stdout
        committed = (REPO_ROOT / "database" / "seeds" / "0001_reference_data.sql").read_text(encoding="utf-8")
        self.assertEqual(out, committed, "run: python3 database/seeds/generate.py > database/seeds/0001_reference_data.sql")


if __name__ == "__main__":
    unittest.main()
