import csv
import tempfile
import unittest
from pathlib import Path

from ssfa_ingest import review as rv

ROOT = Path(__file__).resolve().parents[3]


class ReviewToolTests(unittest.TestCase):
    def test_tests_take_five_y_or_n_in_order(self):
        self.assertEqual(rv.parse_tests("yyyny"), {"canadian_connection": True, "historical_relevance": True,
                                                   "substantive_relevance": True, "research_relevance": False,
                                                   "source_traceability": True})
        for bad in ("yyyy", "yyyyyy", "yyyy1", ""):
            with self.assertRaises(rv.ReviewError):
                rv.parse_tests(bad)

    def test_languages_must_be_named(self):
        args = dict(item=1, reviewer="A", decision="verified", tests=rv.parse_tests("yyyyy"),
                    categories=["DEI-03"], sources=["x"], notes=None, interpretation=None)
        for langs in ([], ["de"]):
            with self.assertRaises(rv.ReviewError):
                rv.record_sql(languages=langs, **args)
        self.assertIn("ARRAY['en','fr']", rv.record_sql(languages=["en", "fr"], **args))

    def test_an_interpretation_needs_function_effects_and_rationale(self):
        base = dict(item=1, reviewer="A", decision="verified", languages=["en"], tests=rv.parse_tests("yyyyy"),
                    categories=["DEI-03"], sources=["x"], notes=None)
        for interp in ({"document_function": "protective", "historical_effects": [], "rationale": "r"},
                       {"document_function": "protective", "historical_effects": ["x"], "rationale": " "}):
            with self.assertRaises(rv.ReviewError):
                rv.record_sql(interpretation=interp, **base)

    def test_quotes_in_answers_stay_literal(self):
        sql = rv.record_sql(item=1, reviewer="O'Brien", decision="rejected", languages=["en"],
                            tests=rv.parse_tests("nyyyy"), categories=[], sources=[], notes="It's out of scope",
                            interpretation=None)
        self.assertIn("'O''Brien'", sql)
        self.assertIn("'It''s out of scope'", sql)

    def test_defer_and_reopen_need_a_reason(self):
        with self.assertRaises(rv.ReviewError):
            rv.item_action_sql("defer", 2, "A", "  ")
        self.assertEqual(rv.item_action_sql("reopen", 2, "A", "It's time"),
                         "SELECT research.reopen_item(2, 'A', 'It''s time');")

    def test_every_mapped_subject_is_in_the_backlog(self):
        backlog = {r["priority"] for r in csv.DictReader(open(ROOT / "research/backlog/seed_backlog.csv", encoding="utf-8"))}
        mapping = list(csv.DictReader(open(ROOT / "research/backlog/backlog_documents.csv", encoding="utf-8")))
        self.assertTrue(mapping)
        for m in mapping:
            self.assertIn(m["priority"], backlog)
            self.assertTrue(m["canonical_identifier"].startswith("CA/"))
            self.assertTrue(m["mapping_note"].strip())

    def test_seed_opens_only_waiting_items_on_rerun(self):
        sql = rv.seed_sql(ROOT / "research/backlog/seed_backlog.csv", ROOT / "research/backlog/backlog_documents.csv")
        self.assertEqual(sql.count("INSERT INTO research.review_items"), 20)
        self.assertEqual(sql.count("WHERE research.review_items.status = 'needs_source'"), 20)

    def test_packet_shows_sources_and_never_prefills(self):
        packet = {"item": {"id": 19, "queue": "q", "priority": 19, "status": "open", "subject": "Accessible Canada Act",
                           "guidance": "Phased commencement", "mapping_note": "A-0.6"},
                  "documents": [{"language": "en", "title": "Accessible Canada Act", "canonical": "CA/act/A-0.6",
                                 "type": "act", "status": "extracted", "sources": [{"source": "s", "url": "ftp://x", "retrieved": "2026-12-22"}]}],
                  "taxonomy": [{"code": "DEI-03", "name": "Disability"}]}
        text = rv.format_packet(packet)
        self.assertIn("Source to check: ftp://x", text)
        self.assertIn("never fills in an answer", text)
        self.assertNotIn("Inclusion tests (", text)
        waiting = rv.format_packet({"item": dict(packet["item"], status="needs_source")})
        self.assertIn("needs a source", waiting)


if __name__ == "__main__":
    unittest.main()
