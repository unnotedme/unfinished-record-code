"""LEGISinfo connector, Act citation parsing, and loading bills (no network)."""
import json
import tempfile
import unittest
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from ssfa_ingest.connectors.federal.justice_laws import amending_citations, citations_in, parse_xml
from ssfa_ingest.connectors.federal.legisinfo import LegisInfoConnector, bill_facts, source_date, titles
from ssfa_ingest.httpclient import HttpResponse, PermanentFetchError
from ssfa_ingest.load import build_sql, plan_load
from ssfa_ingest.storage import BronzeStore


def bill(number, session="44-1", assent=False, ongoing=False, **extra):
    p, s = session.split("-")
    b = {
        "Id": abs(hash((number, session))) % 10**8, "NumberCode": number,
        "LongTitleEn": f"An Act respecting {number}", "LongTitleFr": f"Loi concernant {number}",
        "ShortTitleEn": "", "ShortTitleFr": "",
        "StatusNameEn": "Royal assent received" if assent else "At second reading in the House of Commons",
        "StatusNameFr": "Sanction royale reçue" if assent else "À l'étape de la deuxième lecture",
        "ParliamentNumber": int(p), "SessionNumber": int(s),
        "BillDocumentTypeName": "House Government Bill", "IsGovernmentBill": True, "IsProForma": False,
        "SponsorPersonName": " ", "SponsorAffiliationTitle": None,
        # Session-list style: local times shifted as if UTC, shown in Eastern time.
        "PassedHouseFirstReadingDateTime": "2022-03-01T05:06:10.953-05:00",
        "PassedHouseSecondReadingDateTime": "2022-05-30T11:30:00-04:00" if assent else None,
        "PassedHouseThirdReadingDateTime": None, "PassedSenateFirstReadingDateTime": None,
        "PassedSenateSecondReadingDateTime": None, "PassedSenateThirdReadingDateTime": None,
        "ReceivedRoyalAssentDateTime": "2023-06-19T20:00:00-04:00" if assent else None,
        "ReceivedRoyalAssent": assent, "IsSessionOngoing": ongoing,
        "StatuteYear": None, "StatuteChapter": None,
        "ReinstatedFromBillNumberCode": None, "ReinstatedAsBillNumberCode": None,
    }
    b.update(extra)
    return b


def detail_of(b):
    """Bill-file style: naive local dates and the statute citation."""
    d = dict(b)
    d.update({"PassedHouseFirstReadingDateTime": "2022-03-01T10:06:10.953",
              "PassedHouseSecondReadingDateTime": "2022-05-30T15:30:00",
              "ReceivedRoyalAssentDateTime": "2023-06-20T00:00:00",
              "StatuteYear": 2023, "StatuteChapter": 15,
              "SponsorPersonName": "A Minister", "SponsorAffiliationTitle": "Minister of Things"})
    return [d]


class FakeHttp:
    def __init__(self, sessions, details=None, broken=()):
        self.sessions, self.details, self.broken, self.calls = sessions, details or {}, set(broken), []

    def get(self, url, headers=None):
        self.calls.append(url)
        if url in self.broken:
            raise PermanentFetchError(f"HTTP 404 for {url}")
        if "parlsession=" in url:
            body = self.sessions.get(url.split("parlsession=")[1], [])
        else:
            parts = url.split("/")  # .../bill/44-1/c-13/json
            body = self.details[(parts[-3], parts[-2].upper())]
        return HttpResponse(url, 200, json.dumps(body).encode(), "application/json")


class DateTests(unittest.TestCase):
    def test_list_and_bill_file_give_the_same_dates(self):
        # Real pair for Bill C-13 (44-1): Royal Assent 2023-06-20.
        self.assertEqual(source_date("2023-06-19T20:00:00-04:00"), date(2023, 6, 20))
        self.assertEqual(source_date("2023-06-20T00:00:00"), date(2023, 6, 20))
        self.assertEqual(source_date("2022-03-01T05:06:10.953-05:00"), date(2022, 3, 1))
        self.assertEqual(source_date("2022-03-01T10:06:10.953"), date(2022, 3, 1))

    def test_placeholders_are_not_dates(self):
        for v in (None, "", "0001-01-01T00:00:00"):
            self.assertIsNone(source_date(v))

    def test_facts_agree_between_list_and_bill_file(self):
        b = bill("C-13", assent=True)
        from_list, from_detail = bill_facts(b, "session-list"), bill_facts(detail_of(b)[0], "bill-detail")
        strip = lambda f: [(e["type"], e["chamber"], e["date"]) for e in f["events"]]
        self.assertEqual(strip(from_list), strip(from_detail))
        self.assertEqual(from_detail["statute"], {"year": 2023, "chapter": 15})
        self.assertIsNone(from_list["statute"])
        self.assertIsNone(from_list["sponsor"])
        self.assertEqual(from_detail["sponsor"], {"name": "A Minister", "title": "Minister of Things"})
        self.assertEqual(bill_facts(bill("S-5"), "session-list")["chamber"], "senate")

    def test_titles_fall_back(self):
        b = bill("C-1", LongTitleEn="", ShortTitleEn="", LongTitleFr="", ShortTitleFr="")
        self.assertEqual(titles(b, "en"), ("Bill C-1", None))
        self.assertEqual(titles(b, "fr"), ("Projet de loi C-1", None))

    def test_bad_bill_numbers_are_refused(self):
        with self.assertRaises(Exception):
            bill_facts(bill("X-9"), "session-list")


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(Path(self.tmp.name) / "bronze")

    def tearDown(self):
        self.tmp.cleanup()

    def connector(self, http, **kw):
        return LegisInfoConnector(self.store, http=http, sleep=lambda s: None, **kw)

    def test_discovers_sessions_and_fetches_the_right_bill_files(self):
        c13 = bill("C-13", assent=True)
        # Every Parliament from the 35th has a first session; the 46th has none yet.
        sessions = {f"{p}-1": [bill("C-200", f"{p}-1")] for p in range(35, 46)}
        sessions.update({"35-1": [bill("C-2", "35-1")], "44-1": [c13, bill("C-14")], "45-1": [bill("C-3", "45-1", ongoing=True)]})
        http = FakeHttp(sessions, {("44-1", "C-13"): detail_of(c13), ("45-1", "C-3"): [bill("C-3", "45-1", ongoing=True)]})
        report = self.connector(http).run()
        lists = [u.split("=")[1] for u in http.calls if "parlsession" in u]
        # 35-1 found, 35-2 empty -> next Parliament; ... 46-1 empty -> stop.
        self.assertEqual(lists[:2], ["35-1", "35-2"])
        self.assertEqual(lists[-2:], ["45-2", "46-1"])
        bills = sorted(u for u in http.calls if "/bill/" in u)
        self.assertEqual(bills, ["https://www.parl.ca/legisinfo/en/bill/44-1/c-13/json",
                                 "https://www.parl.ca/legisinfo/en/bill/45-1/c-3/json"])
        self.assertEqual((report.failed, report.invalid), (0, 0))
        by = {(r.canonical_identifier, r.language): r for r in report.records}
        self.assertEqual(len(by), 2 * (4 + 8))  # 4 named bills, C-200 in sessions 36-1 to 43-1; EN and FR
        en, fr = by[("CA/bill/44-1/C-13", "en")], by[("CA/bill/44-1/C-13", "fr")]
        self.assertEqual(en.checksum, fr.checksum)
        self.assertEqual(en.metadata["bill"]["file"], "bill-detail")
        self.assertEqual(en.metadata["bill"]["statute"], {"year": 2023, "chapter": 15})
        self.assertEqual((en.title, fr.title), ("An Act respecting C-13", "Loi concernant C-13"))
        self.assertEqual(fr.source_url, "https://www.parl.ca/legisinfo/fr/bill/44-1/c-13")
        self.assertEqual((en.document_type, en.legal_force, en.verification_status), ("bill", "proposed_law", "extracted"))
        self.assertEqual(en.published_on, date(2022, 3, 1))
        self.assertEqual(by[("CA/bill/44-1/C-14", "en")].metadata["bill"]["file"], "session-list")

    def test_rerun_of_unchanged_files_emits_nothing(self):
        http = FakeHttp({"44-1": [bill("C-14")]})
        self.connector(http, sessions=["44-1"]).run()
        again = self.connector(http, sessions=["44-1"]).run()
        self.assertEqual((len(again.records), again.duplicates), (0, 1))

    def test_one_bad_bill_does_not_stop_the_run(self):
        c13 = bill("C-13", assent=True)
        http = FakeHttp({"44-1": [c13, bill("C-14"), bill("Q-1")]}, broken={"https://www.parl.ca/legisinfo/en/bill/44-1/c-13/json"})
        report = self.connector(http, sessions=["44-1"]).run()
        self.assertEqual(report.failed, 2)  # the missing bill file and the malformed number
        self.assertEqual({r.canonical_identifier for r in report.records}, {"CA/bill/44-1/C-14"})

    def test_detail_none_uses_lists_only(self):
        http = FakeHttp({"44-1": [bill("C-13", assent=True)]})
        self.connector(http, sessions=["44-1"], detail="none").run()
        self.assertFalse(any("/bill/" in u for u in http.calls))

    def test_reextract_rebuilds_one_language(self):
        c13 = bill("C-13", assent=True)
        http = FakeHttp({"44-1": [c13]}, {("44-1", "C-13"): detail_of(c13)})
        rec = next(r for r in self.connector(http, sessions=["44-1"]).run().records if r.language == "fr")
        raw = json.loads(json.dumps(asdict(rec), default=str))
        again = self.connector(FakeHttp({}), sessions=["44-1"]).reextract(raw)
        self.assertEqual([(r.language, r.title, r.checksum) for r in again], [("fr", rec.title, rec.checksum)])

    def test_bad_sessions_are_refused(self):
        with self.assertRaises(ValueError):
            self.connector(FakeHttp({}), sessions=["44"])


class CitationTests(unittest.TestCase):
    XML = b"""<Statute><Identification>
      <RecentAmendments><Amendment><AmendmentCitation>2024, c. 16</AmendmentCitation>
        <AmendmentDate>2024-08-19</AmendmentDate></Amendment></RecentAmendments></Identification>
      <Body><Section><HistoricalNote><HistoricalNoteSubItem>R.S., 1985, c. H-6, s. 2; 1998, c. 9, s. 9; 2012, c. 1, s. 138(E)</HistoricalNoteSubItem>
        <HistoricalNoteSubItem>2024, c. 16, s. 1</HistoricalNoteSubItem></HistoricalNote></Section></Body>
      <Schedule id="NifProvs"><Text>2025, c. 3, s. 4</Text></Schedule>
      <Schedule id="RelatedProvs"><Text>2010, c. 7, s. 1</Text><HistoricalNote><HistoricalNoteSubItem>2011, c. 2</HistoricalNoteSubItem></HistoricalNote></Schedule>
    </Statute>"""

    def test_reads_annual_statute_citations(self):
        cites = {(c["year"], c["chapter"]): c for c in amending_citations(parse_xml(self.XML))}
        self.assertEqual(sorted(cites), [(1998, 9), (2012, 1), (2024, 16), (2025, 3)])
        self.assertEqual(cites[(2024, 16)]["bases"], ["recent-amendments", "historical-note"])
        self.assertEqual(cites[(2024, 16)]["dates"], ["2024-08-19"])
        self.assertEqual(cites[(2025, 3)]["bases"], ["not-in-force"])

    def test_french_citations(self):
        xml = b"<Statute><Body><HistoricalNote><HistoricalNoteSubItem>L.R. (1985), ch. H-6, art. 2; 2012, ch. 1, art. 138(A)</HistoricalNoteSubItem></HistoricalNote></Body></Statute>"
        self.assertEqual([(c["year"], c["chapter"]) for c in amending_citations(parse_xml(xml))], [(2012, 1)])


class LoadTests(unittest.TestCase):
    def test_bilingual_file_loads_both_languages_and_newest_sets_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            store = BronzeStore(data / "bronze")
            c13 = bill("C-13", assent=True)
            silver = data / "silver" / "legisinfo"
            silver.mkdir(parents=True)
            records = []
            for body in ([c13], [dict(c13, StatusNameEn="Royal assent received (updated)")]):
                http = FakeHttp({"44-1": body})
                records += LegisInfoConnector(store, http=http, sessions=["44-1"], detail="none",
                                              sleep=lambda s: None).run().records
            with open(silver / "records.jsonl", "w") as fh:
                for r in records:
                    fh.write(json.dumps(asdict(r), default=lambda o: o.isoformat()) + "\n")
            plan = plan_load(data)
            self.assertEqual(len(plan.records), 4)  # 2 files x EN/FR
            self.assertTrue(all(b["uri"].endswith(".json") and b["uri"].count(".") == 1 for _, b in plan.records))
            sql = build_sql(plan)
            self.assertEqual(sql.count("core.load_bill_record("), 2)
            self.assertEqual(sql.count("core.load_extracted_record("), 2)
            newest = [line for line in sql.splitlines() if "core.load_bill_record(" in line]
            self.assertTrue(all("(updated)" in line for line in newest))
            self.assertIn("legal.link_bills_to_acts()", sql)


if __name__ == "__main__":
    unittest.main()


class CitationStringTests(unittest.TestCase):
    def test_bare_chapters_take_the_year_before_them(self):
        self.assertEqual(citations_in("R.S., 1985, c. H-6, s. 3; 1996, c. 14, s. 2; 2012, c. 1, s. 138(E); "
                                      "2017, c. 3, ss. 10, 11, c. 13, s. 2"),
                         [(1996, 14), (2012, 1), (2017, 3), (2017, 13)])
        self.assertEqual(citations_in("L.R. (1985), ch. H-6, art. 3; 2017, ch. 3, art. 10 et 11, ch. 13, art. 2"),
                         [(2017, 3), (2017, 13)])

    def test_revised_statute_chapters_and_supplements_are_not_annual_statutes(self):
        self.assertEqual(citations_in("R.S., 1985, c. H-6, s. 2, c. 31 (1st Supp.), s. 62; 1998, c. 9, s. 9"), [(1998, 9)])
        self.assertEqual(citations_in("R.S., 1985, c. 31 (1st Supp.), s. 1, c. 32 (2nd Supp.)"), [])
        self.assertEqual(citations_in("L.R. (1985), ch. 31 (1er suppl.), art. 62"), [])

    def test_a_new_year_or_semicolon_resets(self):
        self.assertEqual(citations_in("2001, c. 4, s. 1, 2003, c. 2, s. 5, c. 7"), [(2001, 4), (2003, 2), (2003, 7)])
        self.assertEqual(citations_in("2001, c. 4; s. 9, c. 8"), [(2001, 4)])
