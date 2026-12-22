import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from ssfa_ingest.connectors import RetryPolicy, TransientError
from ssfa_ingest.connectors.federal.justice_laws import (
    API_HEAD, RAW, JusticeLawsConnector, NotAStatuteError, parse_lookup, parse_statute)
from ssfa_ingest.httpclient import HttpResponse, PermanentFetchError
from ssfa_ingest.models import validate_record
from ssfa_ingest.storage import BronzeStore

FIX = Path(__file__).parent / "fixtures" / "justice_laws"
SHA = "37bd482b1bbcff2da542853f6b14c7cf5b6f836f"
BOT_PAGE = b'<!DOCTYPE html>\n<html lang="fr-CA"><head><title>Security Check</title></head></html>'


class FakeHttp:
    def __init__(self, files: dict[str, bytes], sha: str = SHA, fail: dict[str, list] | None = None):
        self.routes = {API_HEAD: sha.encode()}
        self.routes.update({f"{RAW}/{sha}/{path}": data for path, data in files.items()})
        self.fail = fail or {}
        self.calls: list[str] = []

    def get(self, url, headers=None):
        self.calls.append(url)
        for path, errors in self.fail.items():
            if url.endswith(path) and errors:
                raise errors.pop(0)
        if url not in self.routes:
            raise PermanentFetchError(f"HTTP 404 for {url}")
        return HttpResponse(url, 200, self.routes[url], "text/plain")


def files(**overrides):
    base = {
        "lookup/lookup.xml": (FIX / "lookup.xml").read_bytes(),
        "eng/acts/H-6.xml": (FIX / "H-6.en.xml").read_bytes(),
        "fra/lois/H-6.xml": (FIX / "H-6.fr.xml").read_bytes(),
    }
    base.update(overrides)
    return base


class ParserTests(unittest.TestCase):
    def test_parse_lookup(self):
        entries = parse_lookup((FIX / "lookup.xml").read_bytes())
        h6 = [e for e in entries if e["chapter"] == "H-6"]
        self.assertEqual({e["language"] for e in h6}, {"en", "fr"})
        acc = next(e for e in entries if e["chapter"] == "A-0.6" and e["language"] == "en")
        self.assertEqual(acc["official_number"], "2019, c. 10")
        self.assertEqual(acc["last_consolidation"], date(2026, 11, 30))
        self.assertTrue(acc["regulation_ids"])

    def test_parse_statute_handles_bom_and_reads_metadata(self):
        raw = (FIX / "H-6.en.xml").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        m = parse_statute(raw)
        self.assertEqual(m["chapter"], "H-6")
        self.assertEqual(m["short_title"], "Canadian Human Rights Act")
        self.assertEqual(m["long_title"], "An Act to extend the laws in Canada that proscribe discrimination")
        self.assertEqual(m["language"], "en")
        self.assertEqual(m["pit_date"], date(2024, 8, 19))
        self.assertEqual(m["current_to"], date(2026, 5, 26))
        self.assertEqual(m["consolidated_on"], date(2026, 5, 27))
        self.assertTrue(m["in_force"])
        self.assertEqual(m["section_count"], 3)
        first = m["sections"][0]
        self.assertEqual((first["label"], first["marginal_note"]), ("1", "Short title"))
        self.assertEqual(first["historical_notes"], ["1976-77, c. 33, s. 1"])

    def test_missing_in_force_attribute_is_unknown_not_false(self):
        raw = (FIX / "H-6.en.xml").read_bytes().replace(b' in-force="yes"', b"", 1)
        self.assertIsNone(parse_statute(raw)["in_force"])
        raw = (FIX / "H-6.en.xml").read_bytes().replace(b'in-force="yes"', b'in-force="no"', 1)
        self.assertIs(parse_statute(raw)["in_force"], False)

    def test_whole_and_partial_repeals_are_distinguished(self):
        xml = (b'<Statute xml:lang="en"><Identification><ShortTitle>T</ShortTitle>'
               b'<Chapter><ConsolidatedNumber>T-1</ConsolidatedNumber></Chapter></Identification><Body>'
               b'<Section><Label>1</Label><Text>Standing.</Text></Section>'
               b'<Section><Label>32</Label><Text><Repealed>[Repealed, 2014, c. 38, s. 5]</Repealed></Text></Section>'
               b'<Section><Label>6</Label><Subsection><Label>(1)</Label><Text>Kept.</Text></Subsection>'
               b'<Subsection><Label>(2)</Label><Text><Repealed>[Repealed, 2017, c. 25, s. 1]</Repealed></Text></Subsection></Section>'
               b'</Body></Statute>')
        m = parse_statute(xml)
        self.assertEqual((m["repealed_section_count"], m["partly_repealed_section_count"]), (1, 1))
        self.assertEqual([s["label"] for s in m["sections"] if s["repealed"]], ["32"])

    def test_french_version(self):
        m = parse_statute((FIX / "H-6.fr.xml").read_bytes())
        self.assertEqual(m["language"], "fr")
        self.assertEqual(m["short_title"], "Loi canadienne sur les droits de la personne")

    def test_rejects_html_and_entity_declarations(self):
        with self.assertRaises(NotAStatuteError):
            parse_statute(BOT_PAGE)
        with self.assertRaises(NotAStatuteError):
            parse_statute(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Statute/>')
        with self.assertRaises(NotAStatuteError):
            parse_statute(b"<Regulation><Identification/></Regulation>")


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def connector(self, http, **kw):
        kw.setdefault("chapters", ["H-6"])
        return JusticeLawsConnector(self.store, http=http, sleep=lambda s: None,
                                    retry=RetryPolicy(max_attempts=3, base_delay=0), **kw)

    def test_ingests_both_languages_pinned_to_commit(self):
        http = FakeHttp(files())
        report = self.connector(http).run()
        self.assertEqual((report.discovered, report.stored_new, report.failed, report.invalid), (2, 2, 0, 0))
        en, fr = sorted(report.records, key=lambda r: r.language)
        self.assertEqual(en.canonical_identifier, fr.canonical_identifier)
        self.assertEqual(en.canonical_identifier, "CA/act/H-6")
        self.assertIn(f"/{SHA}/eng/acts/H-6.xml", en.source_url)
        self.assertEqual(en.metadata["commit"], SHA)
        self.assertEqual(en.metadata["official_page"], "https://laws-lois.justice.gc.ca/eng/acts/H-6/")
        self.assertEqual(fr.metadata["official_page"], "https://laws-lois.justice.gc.ca/fra/lois/H-6/")
        self.assertEqual(en.published_on, date(2024, 8, 19))
        self.assertEqual(en.verification_status, "extracted")
        self.assertEqual(en.candidate_domains, [])
        for r in report.records:
            self.assertEqual(validate_record(r), [])
        # originals are stored unmodified (BOM included)
        stored = sorted(p.read_bytes() for p in Path(self.tmp.name).rglob("*.xml"))
        self.assertEqual(stored, sorted([files()["eng/acts/H-6.xml"], files()["fra/lois/H-6.xml"]]))

    def test_rerun_is_duplicate_and_new_consolidation_is_change(self):
        self.connector(FakeHttp(files())).run()
        again = self.connector(FakeHttp(files())).run()
        self.assertEqual((again.duplicates, again.stored_new), (2, 0))

        newer = files()["eng/acts/H-6.xml"].replace(b'current-date="2026-05-26"', b'current-date="2026-12-01"')
        other_sha = "a" * 40
        changed = self.connector(FakeHttp(files(**{"eng/acts/H-6.xml": newer}), sha=other_sha),
                                 languages=["en"]).run()
        self.assertEqual(changed.changed, 1)
        self.assertEqual(changed.records[0].metadata["current_to"], "2026-12-01")
        self.assertEqual(len(self.store.history("justice-laws-xml", "eng/acts/H-6.xml")), 2)

    def test_bot_check_page_is_a_failure_not_a_record(self):
        report = self.connector(FakeHttp(files(**{"eng/acts/H-6.xml": BOT_PAGE})), languages=["en"]).run()
        self.assertEqual((report.failed, report.stored_new), (1, 0))
        self.assertIn("HTML", report.errors[0]["error"])
        self.assertEqual(list(Path(self.tmp.name).rglob("*.xml")), [])

    def test_language_mismatch_is_rejected(self):
        # French file served where the English one should be.
        report = self.connector(FakeHttp(files(**{"eng/acts/H-6.xml": files()["fra/lois/H-6.xml"]})),
                                languages=["en"]).run()
        self.assertEqual(report.failed, 1)
        self.assertIn("xml:lang", report.errors[0]["error"])

    def test_transient_errors_are_retried(self):
        http = FakeHttp(files(), fail={"eng/acts/H-6.xml": [TransientError("HTTP 503")]})
        report = self.connector(http, languages=["en"]).run()
        self.assertEqual(report.stored_new, 1)
        self.assertEqual(sum(u.endswith("eng/acts/H-6.xml") for u in http.calls), 2)

    def test_unknown_chapter_fails_loudly(self):
        with self.assertRaisesRegex(ValueError, "Z-99"):
            self.connector(FakeHttp(files()), chapters=["H-6", "Z-99"]).run()

    def test_missing_file_is_reported_and_run_continues(self):
        f = files()
        del f["fra/lois/H-6.xml"]
        report = self.connector(FakeHttp(f)).run()
        self.assertEqual((report.stored_new, report.failed), (1, 1))

    def test_since_skips_entries_not_reconsolidated(self):
        report = self.connector(FakeHttp(files())).run(since=datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(report.discovered, 0)

    def test_explicit_commit_skips_head_lookup(self):
        http = FakeHttp(files())
        self.connector(http, commit=SHA, languages=["en"]).run()
        self.assertNotIn(API_HEAD, http.calls)

    def test_bad_commit_response_is_rejected(self):
        http = FakeHttp(files())
        http.routes[API_HEAD] = b"<html>rate limited</html>"
        with self.assertRaises(PermanentFetchError):
            self.connector(http).run()


if __name__ == "__main__":
    unittest.main()
