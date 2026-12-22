import tempfile
import unittest
from pathlib import Path

from ssfa_ingest.connectors import RetryPolicy
from ssfa_ingest.connectors.federal.justice_regulations import (
    JusticeRegulationsConnector, file_stem, parse_lookup_regulations, parse_regulation)
from ssfa_ingest.models import validate_record
from ssfa_ingest.storage import BronzeStore
from ssfa_ingest.tests.test_justice_laws import SHA, FakeHttp

LOOKUP = """<Database><Statutes>
<Statute id="1e"><ChapterNumber>A-0.6</ChapterNumber><Language>en</Language><Relationships><Relationship rid="10e"/></Relationships></Statute>
<Statute id="1f"><ChapterNumber>A-0.6</ChapterNumber><Language>fr</Language><Relationships><Relationship rid="10f"/></Relationships></Statute>
</Statutes><Regulations>
<Regulation id="10e" olid="10f"><AlphaNumber>SOR/2021-241</AlphaNumber><Language>en</Language><ShortTitle>Accessible Canada Regulations</ShortTitle><LastConsolidationDate>20251211</LastConsolidationDate><ConsolidateFlag>True</ConsolidateFlag></Regulation>
<Regulation id="10f" olid="10e"><AlphaNumber>DORS/2021-241</AlphaNumber><Language>fr</Language><ShortTitle>Règlement canadien sur l'accessibilité</ShortTitle><LastConsolidationDate>20251211</LastConsolidationDate><ConsolidateFlag>True</ConsolidateFlag></Regulation>
<Regulation id="20e" olid="20f"><AlphaNumber>C.R.C., c. 10</AlphaNumber><Language>en</Language><ShortTitle>Other</ShortTitle><ConsolidateFlag>True</ConsolidateFlag></Regulation>
<Regulation id="20f" olid="20e"><AlphaNumber>C.R.C., ch. 10</AlphaNumber><Language>fr</Language><ShortTitle>Autre</ShortTitle><ConsolidateFlag>True</ConsolidateFlag></Regulation>
</Regulations></Database>""".encode()


def reg_xml(lang, number, title, act="A-0.6", month="12", words="Every regulated entity must"):
    xref = f'<XRefExternal reference-type="act" link="{act}">ACT</XRefExternal>' if act else "ACT"
    return f"""<Regulation xmlns:lims="http://justice.gc.ca/lims" xml:lang="{lang}" regulation-type="SOR"
 lims:pit-date="2025-12-05" lims:lastAmendedDate="2021-12-13" lims:current-date="2025-12-10">
<Identification><InstrumentNumber>{number}</InstrumentNumber>
<RegistrationDate><Date><YYYY>2021</YYYY><MM>{month}</MM><DD>3</DD></Date></RegistrationDate>
<EnablingAuthority>{xref}</EnablingAuthority><LongTitle>{title}</LongTitle></Identification>
<Body><Section><Label>1</Label><Text>{words}</Text></Section></Body></Regulation>""".encode()


class RegulationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def connector(self, http, **kw):
        return JusticeRegulationsConnector(self.store, http=http, commit=SHA, sleep=lambda s: None,
                                           retry=RetryPolicy(max_attempts=1, base_delay=0), **kw)

    def files(self, **over):
        f = {"lookup/lookup.xml": LOOKUP,
             "eng/regulations/SOR-2021-241.xml": reg_xml("en", "SOR/2021-241", "Accessible Canada Regulations"),
             "fra/reglements/DORS-2021-241.xml": reg_xml("fr", "DORS/2021-241", "Règlement canadien sur l'accessibilité"),
             "eng/regulations/C.R.C.,_c._10.xml": reg_xml("en", "C.R.C., c. 10", "Other", act=None),
             "fra/reglements/C.R.C.,_ch._10.xml": reg_xml("fr", "C.R.C., ch. 10", "Autre", act=None)}
        f.update(over)
        return f

    def test_file_names(self):
        self.assertEqual(file_stem("SOR/2021-241"), "SOR-2021-241")
        self.assertEqual(file_stem("C.R.C., c. 10"), "C.R.C.,_c._10")

    def test_lookup_pairs_languages_and_enabling_acts(self):
        regs, acts_of = parse_lookup_regulations(LOOKUP)
        self.assertEqual(regs["10f"]["other_language_id"], "10e")
        self.assertEqual(acts_of["10e"], ["A-0.6"])

    def test_unpadded_registration_date(self):
        self.assertEqual(str(parse_regulation(reg_xml("en", "X", "X", month="6"))["registered_on"]), "2021-06-03")

    def test_both_languages_share_the_english_identifier_and_name_their_act(self):
        report = self.connector(FakeHttp(self.files()), acts=["A-0.6"]).run()
        self.assertEqual((report.failed, report.invalid, len(report.records)), (0, 0, 2))
        for r in report.records:
            self.assertEqual(r.canonical_identifier, "CA/regulation/SOR-2021-241")
            self.assertEqual(r.document_type, "regulation")
            self.assertEqual(r.metadata["enabling_acts"], ["A-0.6"])
            self.assertEqual(r.metadata["enabling_acts_basis"], "file")
            self.assertIn(SHA, r.source_url)
            self.assertEqual(validate_record(r), [])

    def test_lookup_fills_in_when_the_file_names_no_act(self):
        report = self.connector(FakeHttp(self.files()), numbers=["C.R.C., c. 10"]).run()
        self.assertEqual({r.canonical_identifier for r in report.records}, {"CA/regulation/C.R.C.,_c._10"})
        self.assertEqual(report.records[0].metadata["enabling_acts"], [])      # lookup lists no Act for it either

    def test_unknown_number_is_refused(self):
        with self.assertRaises(ValueError):
            list(self.connector(FakeHttp(self.files()), numbers=["SOR/1999-1"]).discover())

    def test_wrong_number_inside_the_file_fails_that_file(self):
        bad = self.files(**{"eng/regulations/SOR-2021-241.xml": reg_xml("en", "SOR/2021-999", "x")})
        report = self.connector(FakeHttp(bad), acts=["A-0.6"]).run()
        self.assertEqual(len(report.records), 1)
        self.assertEqual(report.failed + report.invalid, 1)


if __name__ == "__main__":
    unittest.main()
