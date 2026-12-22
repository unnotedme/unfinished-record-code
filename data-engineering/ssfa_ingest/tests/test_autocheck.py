import copy
import hashlib
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ssfa_ingest.autocheck import check_group, check_version, run
from ssfa_ingest.connectors.federal.justice_laws import parse_statute

FIX = Path(__file__).parent / "fixtures" / "justice_laws"


class AutocheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.rows = []
        for lang in ("en", "fr"):
            content = (FIX / f"H-6.{lang}.xml").read_bytes()
            sha = hashlib.sha256(content).hexdigest()
            uri = f"bronze/justice-laws-xml/{sha[:2]}/{sha}.xml"
            (self.root / uri).parent.mkdir(parents=True, exist_ok=True)
            (self.root / uri).write_bytes(content)
            p = parse_statute(content)
            self.rows.append({
                "canonical": "CA/act/H-6", "lang": lang, "type": "act", "status": "extracted",
                "title": p["short_title"] or p["long_title"], "version": 1,
                "valid_from": "2024-01-01", "valid_to": None, "text_checksum": p["text_checksum"],
                "file_uri": uri, "file_checksum": sha, "linked": 0,
                "meta": {"enacted_on": p["enacted_on"] and p["enacted_on"].isoformat(),
                         "section_count": p["section_count"], "pit_date": p["pit_date"] and p["pit_date"].isoformat(),
                         "repealed_section_count": p["repealed_section_count"]},
            })

    def tearDown(self):
        self.tmp.cleanup()

    def version(self, row):
        r = copy.deepcopy(row); r["_latest"] = r["version"]
        return check_version(r, self.root, date(2026, 12, 22))

    def test_clean_record_has_no_findings(self):
        for row in self.rows:
            self.assertEqual(self.version(row), [])
        self.assertEqual(check_group("CA/act/H-6", self.rows, self.root), [])

    def test_disagreements_with_the_original_are_found(self):
        row = copy.deepcopy(self.rows[0])
        row["title"] = "Something else"
        row["meta"]["section_count"] += 1
        kinds = [k for k, _ in self.version(row)]
        self.assertEqual(kinds, ["source", "source"])
        (self.root / row["file_uri"]).write_bytes(b"<Statute/>")
        self.assertEqual(self.version(row)[0][0], "file")
        (self.root / row["file_uri"]).unlink()
        self.assertIn("missing", self.version(row)[0][1])

    def test_timeline_and_language(self):
        en, fr = self.rows
        en2 = {**copy.deepcopy(en), "version": 2, "valid_from": "2025-01-01"}
        en1 = {**en, "valid_to": "2024-06-01"}            # gap before v2
        found = check_group("CA/act/H-6", [en1, en2, fr], self.root)
        self.assertTrue(any(k == "timeline" and "gap" in m for k, m in found))
        self.assertTrue(any(k == "language" and "only in English" in m for k, m in found))
        self.assertIn(("language", "only in en"), check_group("CA/act/H-6", [en], self.root))
        future = {**copy.deepcopy(en), "valid_from": "2030-01-01"}
        self.assertEqual(self.version(future)[0][0], "timeline")

    def test_run_writes_worklist_and_never_touches_status(self):
        out = self.root / "checks"
        summary = run([], self.root, out, date(2026, 12, 22), rows=copy.deepcopy(self.rows))
        self.assertEqual((summary["laws"], summary["laws_clean"]), (1, 1))
        text = Path(summary["files"][0]).read_text()
        self.assertIn("machine check, not a review", text)
        self.assertNotIn("verified", text.lower().replace("verification", ""))


if __name__ == "__main__":
    unittest.main()
