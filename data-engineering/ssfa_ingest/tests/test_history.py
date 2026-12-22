"""History mode: every earlier copy of a file from the repository's commit history."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ssfa_ingest.connectors import RetryPolicy
from ssfa_ingest.connectors.federal.justice_laws import (
    API_COMMITS, API_HEAD, RAW, JusticeLawsConnector, parse_statute)
from ssfa_ingest.httpclient import HttpResponse, PermanentFetchError
from ssfa_ingest.models import validate_record
from ssfa_ingest.storage import BronzeStore
from ssfa_ingest.tests.test_justice_laws import FIX

HEAD = "c" * 40
OLDER = "b" * 40      # same text as HEAD, different labels
OLDEST = "a" * 40     # different text
PATH = "eng/acts/H-6.xml"
CURRENT = (FIX / "H-6.en.xml").read_bytes()
# Labels only: a different point-in-time date and current-to date. Same words.
RELABELLED = CURRENT.replace(b'lims:pit-date="2024-08-19"', b'lims:pit-date="2023-06-22"') \
                    .replace(b'lims:current-date="2026-05-26"', b'lims:current-date="2023-06-28"')
# A different text in force from an earlier date.
EARLIER_TEXT = CURRENT.replace(b'lims:lastAmendedDate="2024-08-19"', b'lims:lastAmendedDate="2019-07-12"', 1) \
                      .replace(b'lims:pit-date="2024-08-19"', b'lims:pit-date="2019-07-12"') \
                      .replace(b"Short title", b"Title", 1)


def commit_list(*shas_and_dates):
    """GitHub returns newest first."""
    return json.dumps([{"sha": s, "commit": {"committer": {"date": d}}} for s, d in shas_and_dates]).encode()


class FakeGitHub:
    def __init__(self, routes, fail=None):
        self.routes, self.fail, self.calls = routes, fail or {}, []

    def get(self, url, headers=None):
        self.calls.append((url, headers or {}))
        for marker, exc in self.fail.items():
            if marker in url:
                raise exc
        if url not in self.routes:
            raise PermanentFetchError(f"HTTP 404 for {url}")
        return HttpResponse(url, 200, self.routes[url], "text/plain")


def routes(history=None):
    r = {
        API_HEAD: HEAD.encode(),
        f"{RAW}/{HEAD}/lookup/lookup.xml": (FIX / "lookup.xml").read_bytes(),
        f"{RAW}/{HEAD}/{PATH}": CURRENT,
        f"{RAW}/{OLDER}/{PATH}": RELABELLED,
        f"{RAW}/{OLDEST}/{PATH}": EARLIER_TEXT,
        f"{API_COMMITS}?path=eng/acts/H-6.xml&sha={HEAD}&per_page=100&page=1": history or commit_list(
            (HEAD, "2026-06-08T12:57:52Z"), (OLDER, "2023-08-01T19:22:45Z"), (OLDEST, "2021-02-26T19:41:23Z")),
    }
    return r


class TextChecksumTests(unittest.TestCase):
    def test_labels_do_not_change_the_text_checksum(self):
        self.assertEqual(parse_statute(CURRENT)["text_checksum"], parse_statute(RELABELLED)["text_checksum"])

    def test_words_do(self):
        self.assertNotEqual(parse_statute(CURRENT)["text_checksum"], parse_statute(EARLIER_TEXT)["text_checksum"])

    def test_editorial_annexes_are_not_the_text(self):
        def with_schedule(sid, words):
            return CURRENT.replace(b"</Statute>", f'<Schedule id="{sid}"><Provision><Text>{words}</Text></Provision></Schedule></Statute>'.encode())
        base = parse_statute(CURRENT)["text_checksum"]
        nif = parse_statute(with_schedule("NifProvs", "2009, c. 2, s. 399"))
        self.assertEqual(nif["text_checksum"], base)
        self.assertTrue(nif["has_amendments_not_in_force"])
        self.assertFalse(parse_statute(CURRENT)["has_amendments_not_in_force"])
        self.assertEqual(parse_statute(with_schedule("RelatedProvs", "Transitional"))["text_checksum"], base)
        # Amendment citations are not the text either, but what follows them is.
        noted = CURRENT.replace(b"</HistoricalNoteSubItem>", b".</HistoricalNoteSubItem>", 1)
        self.assertNotEqual(noted, CURRENT)
        self.assertEqual(parse_statute(noted)["text_checksum"], base)
        # A real schedule is part of the Act.
        self.assertNotEqual(parse_statute(with_schedule("SCHEDULE-1", "Designated bodies"))["text_checksum"], base)


class HistoryRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(Path(self.tmp.name) / "bronze")

    def tearDown(self):
        self.tmp.cleanup()

    def connector(self, http, **kw):
        return JusticeLawsConnector(self.store, chapters=["H-6"], languages=["en"], http=http, history=True,
                                    sleep=lambda s: None, retry=RetryPolicy(max_attempts=2, base_delay=0), **kw)

    def test_one_record_per_commit_oldest_first_each_pinned(self):
        report = self.connector(FakeGitHub(routes())).run()
        self.assertEqual((report.discovered, report.stored_new, report.failed, report.invalid), (3, 3, 0, 0))
        oldest, older, head = report.records
        self.assertEqual([r.metadata["commit"] for r in report.records], [OLDEST, OLDER, HEAD])
        self.assertIn(f"/{OLDEST}/{PATH}", oldest.source_url)
        self.assertEqual(older.metadata["committed_at"], "2023-08-01T19:22:45Z")
        for r in report.records:
            self.assertEqual(validate_record(r), [])
            self.assertEqual(r.source_identifier, PATH)

    def test_version_identity_and_dates_come_from_the_text(self):
        oldest, older, head = self.connector(FakeGitHub(routes())).run().records
        self.assertEqual(older.text_checksum, head.text_checksum)        # relabelled copy, same version
        self.assertNotEqual(oldest.text_checksum, head.text_checksum)
        # pit-date says 2023-06-22, but the text dates from 2024-08-19's amendment.
        self.assertEqual(older.published_on, date(2023, 6, 22))
        self.assertEqual(older.valid_from, date(2024, 8, 19))
        self.assertEqual(older.metadata["valid_from_basis"], "lastAmendedDate")
        self.assertEqual(oldest.valid_from, date(2019, 7, 12))

    def test_history_leaves_change_detection_alone(self):
        self.connector(FakeGitHub(routes())).run()
        self.assertEqual(self.store.history("justice-laws-xml", PATH), [])
        self.assertEqual(len(list(Path(self.tmp.name).rglob("*.xml"))), 3)
        # A rerun finds the files already stored but still re-extracts them.
        report = self.connector(FakeGitHub(routes())).run()
        self.assertEqual((report.stored_new, report.duplicates, len(report.records)), (0, 3, 3))

    def test_reextract_rebuilds_from_bronze_without_fetching(self):
        from dataclasses import asdict
        from ssfa_ingest.cli import _json_default
        first = self.connector(FakeGitHub(routes())).run().records[0]
        saved = json.loads(json.dumps(asdict(first), default=_json_default))
        offline = FakeGitHub({})
        again = self.connector(offline).reextract(saved)
        self.assertEqual(offline.calls, [])
        self.assertEqual((again.checksum, again.text_checksum, again.valid_from), (first.checksum, first.text_checksum, first.valid_from))
        self.assertEqual(again.metadata["commit"], OLDEST)
        self.assertEqual(again.metadata["committed_at"], "2021-02-26T19:41:23Z")
        self.assertEqual(again.metadata["official_number"], first.metadata["official_number"])
        saved["checksum"] = "0" * 64
        with self.assertRaises(Exception):
            self.connector(offline).reextract(saved)

    def test_commits_are_listed_up_to_the_pinned_commit(self):
        http = FakeGitHub(routes())
        self.connector(http).run()
        listed = [u for u, _ in http.calls if u.startswith(API_COMMITS + "?")]
        self.assertEqual(listed, [f"{API_COMMITS}?path=eng/acts/H-6.xml&sha={HEAD}&per_page=100&page=1"])

    def test_long_histories_are_paged(self):
        many = [(f"{i:040x}", f"2022-01-{1 + i % 28:02d}T00:00:00Z") for i in range(1, 101)]
        r = routes(history=commit_list(*many))
        r[f"{API_COMMITS}?path=eng/acts/H-6.xml&sha={HEAD}&per_page=100&page=2"] = commit_list((OLDEST, "2021-02-26T19:41:23Z"))
        connector = self.connector(FakeGitHub(r))
        connector.resolve_commit()
        history = connector.file_history(PATH)
        self.assertEqual(len(history), 101)
        self.assertEqual(history[0][0], OLDEST)

    def test_token_is_sent_only_to_the_api(self):
        http = FakeGitHub(routes())
        self.connector(http, api_token="t0ken").run()
        for url, headers in http.calls:
            self.assertEqual("Authorization" in headers, url.startswith(API_COMMITS + "?"), url)

    def test_rate_limit_explains_itself(self):
        http = FakeGitHub(routes(), fail={API_COMMITS + "?": PermanentFetchError("HTTP 403 for x")})
        with self.assertRaisesRegex(PermanentFetchError, "GITHUB_TOKEN"):
            self.connector(http).run()

    def test_bad_commit_list_is_rejected(self):
        with self.assertRaises(PermanentFetchError):
            self.connector(FakeGitHub(routes(history=b'{"message": "Not Found"}'))).run()
        with self.assertRaises(PermanentFetchError):
            self.connector(FakeGitHub(routes(history=commit_list(("../../etc", "2021-01-01T00:00:00Z"))))).run()


if __name__ == "__main__":
    unittest.main()
