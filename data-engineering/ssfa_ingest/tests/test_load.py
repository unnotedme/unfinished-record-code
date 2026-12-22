"""Loader tests that need no database. database/check.sql covers the SQL side."""
import contextlib
import io
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from ssfa_ingest import cli
from ssfa_ingest.connectors import RetryPolicy
from ssfa_ingest.connectors.federal.justice_laws import JusticeLawsConnector
from ssfa_ingest.load import LoadError, build_sql, language_group_id, lit, plan_load
from ssfa_ingest.storage import BronzeStore
from ssfa_ingest.tests.test_justice_laws import FakeHttp, files

SOURCE = "justice-laws-xml"


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        connector = JusticeLawsConnector(BronzeStore(self.data / "bronze"), chapters=["H-6"], http=FakeHttp(files()),
                                         sleep=lambda s: None, retry=RetryPolicy(max_attempts=1, base_delay=0))
        report = connector.run()
        self.assertEqual(report.stored_new, 2)
        self.silver = self.data / "silver" / SOURCE
        (self.silver / "runs").mkdir(parents=True)
        self.lines = [json.dumps(asdict(r), default=cli._json_default, ensure_ascii=False) for r in report.records]
        self.write_records(self.lines)
        run = {k: v for k, v in asdict(report).items() if k != "records"}
        (self.silver / "runs" / "20260101T000000.json").write_text(json.dumps(run, default=cli._json_default))

    def tearDown(self):
        self.tmp.cleanup()

    def write_records(self, lines):
        (self.silver / "records.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def edit_first(self, **changes):
        first = json.loads(self.lines[0])
        first.update(changes)
        self.write_records([json.dumps(first)] + self.lines[1:])

    def bronze_files(self):
        return sorted(p for p in (self.data / "bronze").rglob("*.xml"))

    def test_plan_pairs_each_record_with_its_bronze_file(self):
        plan = plan_load(self.data)
        self.assertEqual(len(plan.records), 2)
        self.assertEqual((len(plan.runs), len(plan.snapshots)), (1, 2))
        self.assertEqual(plan.runs[0]["run_key"], f"{SOURCE}/20260101T000000")
        for rec, bronze in plan.records:
            self.assertTrue(bronze["uri"].startswith(f"bronze/{SOURCE}/{rec['checksum'][:2]}/{rec['checksum']}"))
            self.assertEqual(bronze["mime_type"], "application/xml")
            self.assertEqual(bronze["size"], (self.data / bronze["uri"]).stat().st_size)
        en, fr = (r for r, _ in plan.records)
        self.assertEqual(en["language_group_id"], fr["language_group_id"])
        self.assertNotEqual(en["language"], fr["language"])

    def test_a_repeated_record_keeps_its_language_group(self):
        # re-extraction appends the same record again; the later copy must still carry the group
        self.write_records(self.lines + self.lines)
        plan = plan_load(self.data)
        self.assertEqual(plan.skipped_duplicates, 2)
        self.assertTrue(all(raw["language_group_id"] for raw, _ in plan.records))

    def test_language_group_is_stable_and_per_law(self):
        self.assertEqual(language_group_id("CA/act/H-6"), language_group_id("CA/act/H-6"))
        self.assertNotEqual(language_group_id("CA/act/H-6"), language_group_id("CA/act/I-5"))

    def test_sql_is_one_transaction_with_one_call_per_record(self):
        sql = build_sql(plan_load(self.data))
        self.assertIn("\nBEGIN;\n", sql)
        self.assertTrue(sql.rstrip().endswith("COMMIT;"))
        self.assertIn("SET standard_conforming_strings = on;", sql)
        self.assertEqual(sql.count("core.load_extracted_record("), 2)
        self.assertEqual(sql.count("INSERT INTO audit.ingestion_runs"), 1)
        self.assertEqual(sql.count("INSERT INTO audit.source_snapshots"), 2)

    def test_literals_are_quoted_safely(self):
        self.assertEqual(lit("Loi canadienne sur l'accessibilité"), "'Loi canadienne sur l''accessibilité'")
        self.assertEqual(lit("a\\'; DROP TABLE x; --"), "'a\\''; DROP TABLE x; --'")
        self.assertEqual(lit(None), "NULL")
        self.assertEqual(lit({"t": "l'Acte"}), "'{\"t\": \"l''Acte\"}'")
        with self.assertRaises(ValueError):
            lit("bad\x00byte")

    def test_repeated_lines_load_once(self):
        self.write_records(self.lines + self.lines)
        plan = plan_load(self.data)
        self.assertEqual((len(plan.records), plan.skipped_duplicates), (2, 2))

    def test_latest_extraction_of_a_file_wins(self):
        newer = json.loads(self.lines[0])
        newer["metadata"]["note"] = "re-extracted"
        self.write_records(self.lines + [json.dumps(newer)])
        plan = plan_load(self.data)
        self.assertEqual(len(plan.records), 2)
        match = [r for r, _ in plan.records if r["checksum"] == newer["checksum"]]
        self.assertEqual(match[0]["metadata"].get("note"), "re-extracted")

    def test_altered_bronze_file_stops_the_load(self):
        target = self.bronze_files()[0]
        target.chmod(0o644)
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaises(LoadError) as ctx:
            plan_load(self.data)
        self.assertIn("does not match record checksum", str(ctx.exception))

    def test_missing_bronze_file_stops_the_load(self):
        self.bronze_files()[0].unlink()
        with self.assertRaises(LoadError) as ctx:
            plan_load(self.data)
        self.assertIn("not found", str(ctx.exception))

    def test_reviewed_record_in_silver_is_refused(self):
        self.edit_first(verification_status="human_verified", verified_by="someone", verified_at="2026-01-01T00:00:00+00:00")
        with self.assertRaises(LoadError) as ctx:
            plan_load(self.data)
        self.assertIn("cannot load reviewed records", str(ctx.exception))

    def test_invalid_record_is_refused(self):
        self.edit_first(legal_force="proposed_law")
        with self.assertRaises(LoadError):
            plan_load(self.data)

    def test_unreadable_line_is_reported_with_its_number(self):
        self.write_records(self.lines + ["{not json"])
        with self.assertRaises(LoadError) as ctx:
            plan_load(self.data)
        self.assertIn("line 3", str(ctx.exception))

    def test_cli_writes_sql_or_exits_nonzero(self):
        out = self.data / "load.sql"
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["load", "--data", str(self.data), "--sql-out", str(out)]), 0)
            self.assertIn("core.load_extracted_record(", out.read_text(encoding="utf-8"))
            self.bronze_files()[0].unlink()
            self.assertEqual(cli.main(["load", "--data", str(self.data), "--sql-out", str(out)]), 1)


if __name__ == "__main__":
    unittest.main()
