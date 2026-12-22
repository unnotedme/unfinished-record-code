import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from ssfa_ingest.connectors import BaseConnector, RetryPolicy, TransientError
from ssfa_ingest.models import DocumentRecord, FetchedDocument, SourceRef
from ssfa_ingest.storage import BronzeStore

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


class FakeConnector(BaseConnector):
    """In-memory source: {identifier: (xml_bytes, jurisdiction)}."""
    source_id = "justice-laws"
    connector_version = "test-1"
    min_interval = 0.5

    def __init__(self, store, docs, fail_times=None, **kw):
        super().__init__(store, retry=RetryPolicy(max_attempts=3, base_delay=1), sleep=self._fake_sleep,
                         clock=self._fake_clock, **kw)
        self.docs = docs
        self.fail_times = dict(fail_times or {})
        self.sleeps: list[float] = []
        self.t = 0.0

    def _fake_sleep(self, s):
        self.sleeps.append(s)
        self.t += s

    def _fake_clock(self):
        return self.t

    def discover(self, since=None):
        for ident in self.docs:
            yield SourceRef(self.source_id, ident, f"https://example.test/{ident}.xml")

    def fetch(self, ref):
        if self.fail_times.get(ref.source_identifier, 0) > 0:
            self.fail_times[ref.source_identifier] -= 1
            raise TransientError("HTTP 503")
        content, _ = self.docs[ref.source_identifier]
        return FetchedDocument(ref, content, "application/xml", NOW)

    def extract_metadata(self, document):
        _, jurisdiction = self.docs[document.ref.source_identifier]
        return {"title": document.content.decode().strip("<>/ "), "jurisdiction": jurisdiction}

    def normalize(self, document, metadata):
        return DocumentRecord(
            canonical_identifier=f"CA/act/{document.ref.source_identifier}",
            title=metadata["title"],
            record_family="legislative",
            document_type="act",
            legal_force="binding_law",
            language="en",
            jurisdiction_code=metadata["jurisdiction"],
            source_id=self.source_id,
            source_identifier=document.ref.source_identifier,
            source_url=document.ref.url,
            checksum=document.checksum,
            retrieved_at=document.retrieved_at,
        )


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ingests_and_stores_original_bytes(self):
        c = FakeConnector(self.store, {"H-6": (b"<CHRA/>", "CA")})
        report = c.run()
        self.assertEqual((report.discovered, report.stored_new), (1, 1))
        files = list(Path(self.tmp.name).rglob("*.xml"))
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].read_bytes(), b"<CHRA/>")
        self.assertEqual(report.records[0].verification_status, "ingested")

    def test_reingesting_unchanged_source_is_a_duplicate(self):
        docs = {"H-6": (b"<CHRA/>", "CA")}
        FakeConnector(self.store, docs).run()
        report = FakeConnector(self.store, docs).run()
        self.assertEqual((report.stored_new, report.duplicates), (0, 1))

    def test_changed_source_creates_new_snapshot_and_keeps_old(self):
        FakeConnector(self.store, {"H-6": (b"<v1/>", "CA")}).run()
        report = FakeConnector(self.store, {"H-6": (b"<v2/>", "CA")}).run()
        self.assertEqual(report.changed, 1)
        contents = sorted(p.read_bytes() for p in Path(self.tmp.name).rglob("*.xml"))
        self.assertEqual(contents, [b"<v1/>", b"<v2/>"])
        self.assertEqual(len(self.store.history("justice-laws", "H-6")), 2)

    def test_retries_transient_errors_with_exponential_backoff(self):
        c = FakeConnector(self.store, {"H-6": (b"<CHRA/>", "CA")}, fail_times={"H-6": 2})
        report = c.run()
        self.assertEqual(report.stored_new, 1)
        self.assertEqual([s for s in c.sleeps if s >= 1], [1, 2])

    def test_gives_up_after_max_attempts_and_continues_run(self):
        c = FakeConnector(self.store, {"A": (b"<a/>", "CA"), "B": (b"<b/>", "CA")}, fail_times={"A": 99})
        report = c.run()
        self.assertEqual((report.failed, report.stored_new), (1, 1))
        self.assertEqual(report.errors[0]["stage"], "fetch")

    def test_rate_limit_spaces_requests(self):
        c = FakeConnector(self.store, {"A": (b"<a/>", "CA"), "B": (b"<b/>", "CA")})
        c.run()
        self.assertIn(0.5, c.sleeps)

    def test_invalid_record_is_reported_but_original_is_kept(self):
        report = FakeConnector(self.store, {"X": (b"<x/>", "ATLANTIS")}).run()
        self.assertEqual(report.invalid, 1)
        self.assertIn("jurisdiction_code", report.errors[0]["error"][0])
        self.assertEqual(len(list(Path(self.tmp.name).rglob("*.xml"))), 1)

    def test_relative_store_root_works(self):
        import os
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            report = FakeConnector(BronzeStore("bronze"), {"H-6": (b"<CHRA/>", "CA")}).run()
        finally:
            os.chdir(cwd)
        self.assertEqual(report.stored_new, 1)

    def test_connector_without_source_id_is_rejected(self):
        class Nameless(FakeConnector):
            source_id = ""
        with self.assertRaises(TypeError):
            Nameless(self.store, {})


if __name__ == "__main__":
    unittest.main()
