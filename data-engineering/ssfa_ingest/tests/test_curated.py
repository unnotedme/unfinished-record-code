import json
import tempfile
import unittest
from pathlib import Path

from ssfa_ingest.connectors.base import RetryPolicy
from ssfa_ingest.connectors.curated import CuratedConnector, element_text
from ssfa_ingest.dashboard import DATASETS, dataset_documents
from ssfa_ingest.httpclient import HttpResponse
from ssfa_ingest.models import validate_record
from ssfa_ingest.storage import BronzeStore

ROOT = Path(__file__).resolve().parents[3]
XML = b"""<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation">
<Schedule id="schedule-B"><P1 id="schedule-B-paragraph-15">15 Every individual is equal</P1><P1 id="schedule-B-paragraph-16">16 English and French</P1></Schedule>
<Schedule id="schedule-4"><P1 id="schedule-4-paragraph-15">15 La loi ne fait acception de personne</P1></Schedule>
</Legislation>"""
URL = "https://www.legislation.gov.uk/ukpga/1982/11/enacted/data.xml"


class FakeHttp:
    def __init__(self):
        self.calls = []

    def get(self, url, headers=None):
        self.calls.append(url)
        return HttpResponse(url, 200, XML, "application/xml;charset=utf-8")


def entry(id_, langs, original, **kw):
    e = {"id": id_, "document_type": "constitutional_provision", "record_family": "legislative",
         "legal_force": "binding_law", "jurisdiction_code": "CA", "languages": langs, "original": original}
    e.update(kw)
    return e


class CuratedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.http = FakeHttp()

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, records):
        manifest = self.root / "records.json"
        manifest.write_text(json.dumps({"records": records}))
        c = CuratedConnector(BronzeStore(self.root / "bronze"), manifest, self.root / "inbox", http=self.http,
                             sleep=lambda s: None, retry=RetryPolicy(max_attempts=1, base_delay=0))
        return c, c.run()

    def test_one_file_backs_an_act_and_its_section_with_separate_texts(self):
        src = {"source_id": "legislation-gov-uk", "url": URL}
        c, report = self.run_with([
            entry("CA/constitution/1982", {"en": {"title": "Constitution Act, 1982", "element_id": "schedule-B"},
                                           "fr": {"title": "Loi constitutionnelle de 1982", "element_id": "schedule-4"}}, src,
                  valid_from="1982-04-17"),
            entry("CA/constitution/1982/charter/s15", {"en": {"title": "s. 15", "element_id": "schedule-B-paragraph-15"}}, src,
                  valid_from="1985-04-17")])
        self.assertEqual(self.http.calls, [URL])                      # fetched once
        self.assertEqual((report.stored_new, report.duplicates, len(report.records)), (1, 1, 3))
        ids = {(r.canonical_identifier, r.language): r for r in report.records}
        self.assertEqual(len({r.source_identifier for r in report.records}), 2)   # loader key stays unique per record
        self.assertNotEqual(ids[("CA/constitution/1982", "en")].text_checksum, ids[("CA/constitution/1982/charter/s15", "en")].text_checksum)
        for r in report.records:
            self.assertEqual(r.verification_status, "extracted")
            self.assertEqual(validate_record(r), [])

    def test_citation_only_entry_stores_itself_and_stays_discovered(self):
        c, report = self.run_with([entry("CA/decision/jcpc/1929/edwards", {"en": {"title": "Edwards"}},
                                         {"source_id": "bailii", "page_url": "https://www.bailii.org/x"},
                                         document_type="court_decision", record_family="judicial_rights",
                                         legal_force="judicial_authority")])
        r = report.records[0]
        self.assertEqual((r.source_id, r.verification_status, r.text_checksum), ("ssfa-curated", "discovered", None))
        self.assertEqual(r.metadata["cited_source"]["source_id"], "bailii")
        self.assertEqual(self.http.calls, [])

    def test_inbox_entry_waits_then_loads_when_the_file_arrives(self):
        e = entry("CA/act/historical/1923/x", {"en": {"title": "An Act"}}, {"source_id": "canadiana", "inbox": "x/act.pdf"},
                  document_type="act")
        c, report = self.run_with([e])
        self.assertEqual((len(report.records), report.failed, c.waiting), (0, 0, [{"id": e["id"], "inbox": "x/act.pdf"}]))
        (self.root / "inbox" / "x").mkdir(parents=True)
        (self.root / "inbox" / "x" / "act.pdf").write_bytes(b"%PDF-1.4 test")
        c, report = self.run_with([e])
        self.assertEqual((len(report.records), report.records[0].verification_status), (1, "extracted"))

    def test_missing_element_is_a_failure_not_a_crash(self):
        _, report = self.run_with([entry("CA/x", {"en": {"title": "x", "element_id": "nope"}},
                                         {"source_id": "legislation-gov-uk", "url": URL})])
        self.assertEqual((report.failed, len(report.records)), (1, 0))

    def test_element_text_normalizes_whitespace(self):
        self.assertEqual(element_text(XML, "schedule-4"), "15 La loi ne fait acception de personne")

    def test_the_project_manifest_is_valid(self):
        data = json.loads((ROOT / "research/curated/records.json").read_text(encoding="utf-8"))
        ids = [e["id"] for e in data["records"]]
        self.assertEqual(len(ids), len(set(ids)))
        for e in data["records"]:
            self.assertTrue(e.get("entered_by"), e["id"])
            has_file = "url" in e["original"] or "inbox" in e["original"]
            if e.get("valid_from") and has_file:
                self.assertTrue(e.get("evidence") or e.get("valid_from_basis"), e["id"])


class DashboardDocumentTests(unittest.TestCase):
    def test_documents_need_an_url_for_every_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "manifest.json").write_text(json.dumps({"exported_at": "2026-12-22T00:00:00+00:00", "datasets": {
                "sessions": {"file": "sessions.csv", "title": "t", "description": "d"}}}))
            docs = dataset_documents(out, {"sessions": "/_blob/abc"})
            self.assertEqual(docs["sessions"]["source"], {"kind": "file", "url": "/_blob/abc", "name": "sessions.csv", "format": "csv"})
            with self.assertRaises(KeyError):
                dataset_documents(out, {})

    def test_every_dataset_has_title_description_and_a_select(self):
        for name, (title, description, query) in DATASETS.items():
            self.assertTrue(title and description, name)
            self.assertIn("SELECT", query.upper(), name)


if __name__ == "__main__":
    unittest.main()
