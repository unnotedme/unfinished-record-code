import json
import re
from html import unescape as html_unescape
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ssfa_site.build import Site
from ssfa_site.check import check
from ssfa_site.compare import compare, purpose, sections, word_diff
from ssfa_site.text import ClmlRenderer, JusticeRenderer

ACT_XML = """<Statute xmlns:lims="http://justice.gc.ca/lims" xml:lang="{lang}">
<Identification><LongTitle>An Act &lt;b&gt;to test</LongTitle></Identification>
<Body><Heading level="1"><TitleText>Part 1</TitleText></Heading>
<Section><MarginalNote>Short title</MarginalNote><Label>1</Label><Text>This Act may be cited as the <Emphasis style="italic">Test Act</Emphasis>.</Text></Section>
<Section><Label>2</Label><Subsection><Label>(1)</Label><Text>In this Act, <DefinedTermEn>barrier</DefinedTermEn> means anything.</Text>
<Paragraph><Label>(a)</Label><Text>first <Sup>1</Sup></Text></Paragraph></Subsection>
<HistoricalNote><HistoricalNoteSubItem>2023, c. 8, s. 1</HistoricalNoteSubItem></HistoricalNote></Section>
<Section><Label>3</Label><Text>See table.</Text><TableGroup><table><tgroup><thead><row><entry>A</entry></row></thead>
<tbody><row><entry>x &lt;script&gt;</entry></row></tbody></tgroup></table></TableGroup></Section>
<Heading level="2"><TitleText>Division A</TitleText></Heading><Heading level="2"><TitleText>Division B</TitleText></Heading>
</Body></Statute>"""
CLML = b"""<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation"><Primary><Body>
<P1 id="s-15"><Pnumber>15</Pnumber><P1para><P2><Pnumber>1</Pnumber><P2para><Text>Every individual is equal</Text></P2para></P2></P1para></P1>
</Body></Primary></Legislation>"""


def doc(canonical, lang, title, type_="act", status="extracted", file=None, **meta):
    return {"canonical": canonical, "lang": lang, "title": title, "type": type_, "status": status, "verified_on": None,
            "jurisdiction": "CA", "legal_force": "binding_law",
            "sources": [{"source_id": "justice-laws-xml", "url": "https://example.org/x.xml", "retrieved": "2026-12-22"}],
            "meta": meta, "versions": [{"n": 1, "from": "2019-06-21", "to": "2023-04-27", "precision": "day", "file": file},
                                       {"n": 2, "from": "2023-04-27", "to": None, "precision": "day", "file": file}],
            "regulations": [], "enabling": []}


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "bronze/justice-laws-xml/aa").mkdir(parents=True)
        (root / "bronze/legislation-gov-uk/bb").mkdir(parents=True)
        for lang in ("en", "fr"):
            (root / f"bronze/justice-laws-xml/aa/{lang}.xml").write_text(ACT_XML.format(lang=lang), encoding="utf-8")
        (root / "bronze/legislation-gov-uk/bb/c.xml").write_bytes(CLML)
        reg = doc("CA/regulation/SOR-1", "en", "Test Regulations", "regulation", number="SOR/1")
        reg["enabling"] = [{"canonical": "CA/act/T-1", "title": "Test Act"}]
        act_en = doc("CA/act/T-1", "en", "Test Act <script>", status="human_verified", file="bronze/justice-laws-xml/aa/en.xml",
                     enacted_on="2019-06-21", official_number="2019, c. 10", section_count=3,
                     official_page="https://laws-lois.justice.gc.ca/eng/acts/T-1/",
                     enacted_by={"year": 2019, "chapter": 10},
                     amending_citations=[{"year": 2019, "chapter": 10}, {"year": 2023, "chapter": 8}])
        act_en["verified_on"] = "2026-12-22"
        act_en["regulations"] = [{"canonical": "CA/regulation/SOR-1", "title": "Test Regulations"}]
        act_fr = doc("CA/act/T-1", "fr", "Loi d'essai", file="bronze/justice-laws-xml/aa/fr.xml", enacted_on="2019-06-21")
        s15 = doc("CA/constitution/1982/charter/s15", "en", "Charter s. 15", "constitutional_provision",
                  file="bronze/legislation-gov-uk/bb/c.xml", element_id="s-15", valid_from_basis="s. 32(2)")
        self.data = {"documents": [act_en, act_fr, reg, s15],
                     "bills": {("CA/act/T-1", "en"): [{"bill": "C-81", "session": "42-1", "link": "enacts",
                                                       "citation": "2019, c. 10", "assent": "2019-06-21"}]},
                     "queue": [{"priority": 1, "subject": "Test", "status": "open", "canonical": "CA/act/T-1"}],
                     "sources": [{"id": "justice-laws-xml", "name": "Justice XML", "institution": "Justice", "url": "https://github.com/x",
                                  "licence": "OGL-Canada"}]}
        self.root = root

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, **kw):
        out = self.root / "site"
        Site(self.data, data_root=self.root, out=out, today=date(2026, 12, 22), **kw).build()
        return out

    def read(self, out, path):
        return (out / path / "index.html").read_text(encoding="utf-8")

    def test_public_build_passes_the_checker_and_has_both_languages(self):
        out = self.build()
        self.assertEqual(check(out), [])
        for path in ("en", "fr", "en/acts/T-1", "fr/lois/T-1", "en/acts/T-1/text", "fr/lois/T-1/texte",
                     "en/regulations/SOR-1", "fr/reglements/SOR-1", "en/timeline", "fr/chronologie", "en/about", "fr/a-propos"):
            self.assertTrue((out / path / "index.html").exists(), path)

    def test_every_page_has_the_tab_icon(self):
        out = self.build()
        for page in (out / "index.html", out / "404.html", out / "en/index.html", out / "fr/lois/T-1/index.html"):
            html = page.read_text(encoding="utf-8")
            self.assertIn('<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">', html, page)
            self.assertIn('<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">', html, page)
        self.assertTrue((out / "assets/favicon.svg").exists())
        self.assertTrue((out / "assets/favicon.ico").read_bytes().startswith(b"\x00\x00\x01\x00"))   # for older browsers
        self.assertIn('href="/assets/favicon.ico"', self.read(out, "en"))
        self.assertTrue((out / "assets/apple-touch-icon.png").exists())

    def test_ruler_labels_never_share_a_row_when_they_would_touch(self):
        site = Site(self.data, data_root=self.root, out=Path(self.tmp.name) / "ruler", today=date(2026, 12, 22))
        html = site.ruler([(1900, 1)], "fr", "x", highlights=[(1867, "AANB"), (1982, "Charte"), (1985, "art. 15 en vigueur"),
                                                              (2019, "Loi canadienne sur l'accessibilité")])
        tops = {html_unescape(text): top for top, text in re.findall(r'class="hl-label" style="[^"]*;top:([\d.]+)rem">([^<]+)<', html)}
        # the three late labels overlap in width, so each gets its own row; the 1867 label shares the first row
        self.assertEqual(len({tops["Charte, 1982"], tops["art. 15 en vigueur, 1985"], tops["Loi canadienne sur l'accessibilité, 2019"]}), 3)
        self.assertEqual(tops["AANB, 1867"], "0.00")
        self.assertIn("--rows:3", html)

    def test_historical_laws_and_decisions_show_with_summaries_years_and_categories(self):
        def curated(canonical, type_, title, lang, **meta):
            d = doc(canonical, lang, title, type_, status="discovered", **meta)
            d["versions"] = []
            return d
        summary = {"en": "Banned an entire group.", "fr": "Interdisait tout un groupe."}
        hist = curated("CA/historical/1911/order-x", "historical_policy", "Order X", "en", citation="P.C. 1911-1",
                       summary=summary, categories=["DEI-05"],
                       cited_source={"source_id": "pier21", "url": "https://pier21.ca/research/immigration-history/x"})
        dec = [curated("CA/decision/scc/1997/eldridge", "court_decision", t, lang, citation="[1997] 3 S.C.R. 624",
                       summary={"en": "Sign language in hospitals.", "fr": "Interprétation gestuelle à l'hôpital."}, categories=["DEI-03"])
               for t, lang in (("Eldridge v. BC", "en"), ("Eldridge c. C.-B.", "fr"))]
        self.data["documents"] += [hist, *dec]
        out = self.build(taxonomy={"DEI-03": {"en": "Disability", "fr": "Handicap"}, "DEI-05": {"en": "Race", "fr": "Race"}})
        self.assertEqual(check(out), [])
        listing = self.read(out, "en/historical-laws")
        self.assertIn("Order X", listing)
        self.assertIn("<td>1911</td>", listing)
        self.assertIn("P.C. 1911-1", listing)
        page = self.read(out, "fr/lois-historiques/1911-order-x")
        self.assertIn("Interdisait tout un groupe.", page)          # the summary in the page's language
        self.assertIn("Pas encore comparée au texte original.", page)
        self.assertIn("Source citée :", html_unescape(page))
        self.assertNotIn("act-T-1", page)
        dpage = self.read(out, "en/constitution-and-courts/decision-scc-1997-eldridge")
        self.assertIn("Sign language in hospitals.", dpage)
        self.assertIn("Not yet checked against the original text.", dpage)
        self.assertIn("<dd>1997</dd>", dpage)
        timeline = self.read(out, "en/timeline")
        self.assertIn('data-kind="historical"', timeline)
        self.assertIn('data-cats="DEI-03"', timeline)
        self.assertIn("Interprétation gestuelle", self.read(out, "fr/chronologie"))
        cat = self.read(out, "en/categories/dei-05")
        self.assertIn("Historical laws, decisions and treaties", cat)
        self.assertIn("waiting for the project lead", cat)
        hist["meta"]["categories_approved_on"] = "2026-12-23"
        hist["meta"]["summary_checked_on"] = "2026-12-23"
        out = self.build(taxonomy={"DEI-03": {"en": "Disability", "fr": "Handicap"}, "DEI-05": {"en": "Race", "fr": "Race"}})
        self.assertIn("approved by the project lead", self.read(out, "en/categories/dei-05"))
        self.assertIn("checked against it on December 23, 2026. Not yet checked against the original decision", self.read(out, "en/historical-laws/1911-order-x"))
        self.assertIn(">Historical laws<", self.read(out, "en/explore"))

    def test_what_came_after_related_records_citing_feed_and_paged_records(self):
        def curated(canonical, type_, title, lang, **meta):
            d = doc(canonical, lang, title, type_, status="discovered", **meta)
            d["versions"] = []
            return d
        later = [{"year": 1947, "en": "Repealed.", "fr": "Abrogée.", "evidence": "https://pier21.ca/x"},
                 {"year": 1930, "en": "Amended.", "fr": "Modifiée.", "record": "CA/historical/1930/order-y"}]
        x = curated("CA/historical/1911/order-x", "historical_policy", "Order X", "en", later=later, related=["CA/act/T-1"],
                    evidence=[{"url": "https://pier21.ca/x", "read_on": "2026-12-20", "facts": ["summary"]}],
                    summary={"en": "Banned a group.", "fr": "Interdisait un groupe."})
        y = curated("CA/historical/1930/order-y", "historical_policy", "Order Y", "en")
        tri = [curated("CA/decision/chrt/2016/case", "tribunal_decision", t, lang, citation={"en": "2016 CHRT 2", "fr": "2016 TCDP 2"})
               for t, lang in (("Case decision", "en"), ("Décision", "fr"))]
        self.data["documents"] += [x, y, *tri]
        out = self.build(indexable=True, site_url="https://me.github.io/site/", base="/site/")
        self.assertEqual(check(out, base="/site/"), [])
        page = self.read(out, "en/historical-laws/1911-order-x")
        # what came after, oldest first, linking a record when there is one and its source when given
        self.assertLess(page.index("Amended."), page.index("Repealed."))
        self.assertIn('href="/site/en/historical-laws/1930-order-y/">See Order Y</a>', page)
        self.assertIn('<a class="quiet" href="https://pier21.ca/x">(source)</a>', page)
        # related records show on both pages
        self.assertIn('<h2 id="related">Related records</h2>', page)
        self.assertIn('href="/site/en/acts/T-1/"', page)
        self.assertIn('href="/site/en/historical-laws/1911-order-x/"', self.read(out, "en/acts/T-1"))
        # cite this page, with the absolute address
        self.assertIn("“Order X.” Canada&#x27;s Unfinished Record. https://me.github.io/site/en/historical-laws/1911-order-x/.", page)
        cite = self.read(out, "fr/recherche/comment-citer")
        self.assertIn("Comment citer", cite)
        self.assertIn("https://me.github.io/site/data/records.csv", cite)
        # a tribunal decision, with the citation in the page's language
        dec = self.read(out, "fr/constitution-et-tribunaux/decision-chrt-2016-case")
        self.assertIn("2016 TCDP 2", dec)
        self.assertIn("Décision de tribunal", self.read(out, "fr/constitution-et-tribunaux"))
        # updates page and Atom feed, linked from every page
        self.assertIn("Nouveau texte : Order X", self.read(out, "fr/recherche/mises-a-jour"))
        feed = (out / "en" / "feed.xml").read_text(encoding="utf-8")
        self.assertIn("<title>New record: Order X</title>", feed)
        self.assertIn("<link href=\"https://me.github.io/site/en/historical-laws/1911-order-x/\"/>", feed)
        self.assertIn('type="application/atom+xml"', self.read(out, "en"))
        # records.json carries what came after and related records
        data = json.loads((out / "data" / "records.json").read_text(encoding="utf-8"))
        rec = next(r for r in data["records"] if r["id"] == "CA/historical/1911/order-x")
        self.assertEqual(rec["related"], ["CA/act/T-1"])
        self.assertEqual(rec["later"][0]["year"], 1947)
        # all records: one page here, with the search-everything index
        records = self.read(out, "en/all-records")
        self.assertIn('data-index="/site/data/records-en.json"', records)
        index = json.loads((out / "data" / "records-en.json").read_text(encoding="utf-8"))
        self.assertIn("Order X", [r[0] for r in index])

    def test_grounds_list_reads_subsection_3_1(self):
        from ssfa_site.build import Site
        en = ("(1) For all purposes of this Act, the prohibited grounds of discrimination are race, national or ethnic origin, "
              "colour, sex, gender identity or expression, disability and conviction for an offence for which a pardon has been granted. Idem (2) ...")
        self.assertEqual(Site.grounds_list(en, "en"), ["race", "national or ethnic origin", "colour", "sex", "gender identity or expression",
                                                       "disability", "conviction for an offence for which a pardon has been granted"])
        fr = ("(1) Pour l’application de la présente loi, les motifs de distinction illicite sont ceux qui sont fondés sur la race, "
              "l’identité ou l’expression de genre, l’état de personne graciée ou la déficience. Idem (2) ...")
        self.assertEqual(Site.grounds_list(fr, "fr"), ["la race", "l’identité ou l’expression de genre", "l’état de personne graciée", "la déficience"])
        self.assertIsNone(Site.grounds_list("No list here.", "en"))

    def test_all_records_split_into_pages(self):
        from ssfa_site.build import Site
        old = Site.RECORDS_PER_PAGE
        Site.RECORDS_PER_PAGE = 1
        try:
            out = self.build()
        finally:
            Site.RECORDS_PER_PAGE = old
        self.assertEqual(check(out), [])
        first = self.read(out, "en/all-records")
        self.assertIn('<nav class="pager"', first)
        self.assertIn('aria-current="page"', first)
        self.assertTrue((out / "en" / "all-records" / "2" / "index.html").exists())
        self.assertIn("Page 2 of", self.read(out, "en/all-records/2"))

    def test_site_structure_groups_and_home_sections(self):
        out = self.build()
        self.assertEqual(check(out), [])
        home = self.read(out, "en")
        # five groups in the main bar (Across Canada needs the coverage register, absent here)
        for label in (">Explore<", ">Progress and gaps<", ">Research<", ">About<"):
            self.assertIn(label, home)
        self.assertNotIn(">Across Canada<", home)
        self.assertIn('<meta name="description"', home)
        self.assertIn('property="og:locale" content="en_CA"', home)
        self.assertIn("How far have we come", home)
        for h in ("What “unfinished” means", "Four ways in", "The gap between law and reality", "What the record holds, and what it doesn&#x27;t", "Help improve the record"):
            self.assertIn(h, home)
        self.assertIn("not all rights laws", home)                      # 898 Acts are not 898 rights laws
        self.assertIn("Canada&#x27;s Unfinished Record: the evolving history", home)   # footer
        # inside a group: the group is marked and its pages listed underneath
        acts = self.read(out, "en/acts")
        self.assertIn('<a href="/en/explore/" aria-current="true">Explore</a>', acts)
        self.assertIn('<nav class="subnav" aria-label="In this section: Explore">', acts)
        self.assertIn('<a href="/en/legislation/" aria-current="true">Legislation and regulations</a>', acts)
        # every item of the navigation has a page
        for page in ("en/all-records", "en/legislation", "en/jurisdictions/federal", "en/progress-and-gaps/implementation",
                     "en/progress-and-gaps/commitments", "en/progress-and-gaps/historical-change", "en/progress-and-gaps/unresolved",
                     "en/research/data", "en/about/editorial-principles", "fr/tous-les-textes", "fr/a-propos/principes-editoriaux"):
            self.assertTrue((out / page / "index.html").exists(), page)
        records = self.read(out, "en/all-records")
        self.assertIn("data-filterable", records)
        self.assertIn("<td>Act</td>", records)
        self.assertIn("Show the record, not a verdict", self.read(out, "en/about/editorial-principles"))
        self.assertIn("Repealed and expired", self.read(out, "en/progress-and-gaps/unresolved"))
        # data files exist and are linked
        self.assertTrue((out / "data" / "records.csv").exists())
        self.assertTrue((out / "data" / "records.csv").read_text().startswith("id,kind,title_en,title_fr,year"))
        self.assertIn('href="/data/records.csv" download', self.read(out, "en/research/data"))
        # landing pages in both languages
        self.assertIn('<a href="/en/categories/">Topics and rights</a>', self.read(out, "en/explore"))
        self.assertIn("<h1>Recherche</h1>", self.read(out, "fr/recherche"))
        gaps = self.read(out, "fr/progres-et-ecarts")
        self.assertIn("Pourquoi il n&#x27;y a pas de note", gaps)
        self.assertIn("Aucune autre loi", self.read(out, "fr/progres-et-ecarts/mise-en-oeuvre"))
        fr = self.read(out, "fr")
        self.assertNotIn("vérifié", fr.lower())

    def test_titles_and_law_text_are_escaped(self):
        out = self.build()
        self.assertIn("Test Act &lt;script&gt;", self.read(out, "en/acts/T-1"))
        self.assertNotIn("<script>", self.read(out, "en/acts/T-1/text").replace('<script src="/assets/filter.js" defer></script>', ""))

    def test_no_legisinfo_and_noindex_unless_asked(self):
        out = self.build()
        page = self.read(out, "en/acts/T-1")
        self.assertNotIn("C-81", page)
        self.assertIn('content="noindex, nofollow"', page)
        self.assertIn("Disallow: /", (out / "robots.txt").read_text())
        out = self.build(with_legisinfo=True, indexable=True)
        self.assertIn("C-81", self.read(out, "en/acts/T-1"))
        self.assertTrue(check(out))                     # the checker refuses it as a public build

    def test_no_checking_labels_or_page(self):
        out = self.build()
        for page in ("en/acts/T-1", "fr/lois/T-1", "en", "en/acts"):
            html = self.read(out, page).lower()
            self.assertNotIn("checked", html)
            self.assertNotIn("vérifié", html)
        self.assertFalse((out / "en" / "checking").exists())

    def test_approved_categories_are_shown_and_inherited(self):
        tax = {"DEI-03": {"en": "Disability rights and accessibility", "fr": "Droits des personnes handicapées et accessibilité"}}
        out = self.build(categories={"CA/act/T-1": ["DEI-03"]}, taxonomy=tax)
        self.assertEqual(check(out), [])
        page = self.read(out, "en/acts/T-1")
        self.assertIn('href="/en/categories/dei-03/"', page)
        cat = self.read(out, "fr/categories/dei-03")
        self.assertIn("Droits des personnes handicapées", cat)
        self.assertIn("approuvées par la personne responsable", cat)
        self.assertIn("Disability rights", self.read(out, "en/categories"))

    def test_sheet_decisions(self):
        import csv as _csv
        from ssfa_site.categories import SheetError, approved
        known = {"DEI-01", "DEI-03", "DEI-14"}
        path = Path(self.tmp.name) / "acts.csv"
        def sheet(rows):
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                w = _csv.DictWriter(fh, ["chapter", "title", "suggested", "why", "decision", "your_categories", "regulations_follow"], restval="")
                w.writeheader(); w.writerows(rows)
        sheet([{"chapter": "A-0.6", "title": "x", "suggested": "DEI-03 Disability rights", "why": "", "decision": "Yes", "your_categories": ""},
               {"chapter": "B-1", "title": "x", "suggested": "Not in scope", "why": "", "decision": "no", "your_categories": ""},
               {"chapter": "H-6", "title": "x", "suggested": "DEI-14 Intersectional", "why": "", "decision": "", "your_categories": "14; 3"},
               {"chapter": "Z-1", "title": "x", "suggested": "DEI-01 Indigenous", "why": "", "decision": "", "your_categories": ""}])
        self.assertEqual(approved(path, known), {"CA/act/A-0.6": ["DEI-03"], "CA/act/B-1": [], "CA/act/H-6": ["DEI-14", "DEI-03"]})
        from ssfa_site.categories import read_sheet
        sheet([{"chapter": "C-46", "title": "x", "suggested": "DEI-14 Intersectional, overlapping", "why": "", "decision": "yes",
                "your_categories": "", "regulations_follow": "no"}])
        self.assertEqual(read_sheet(path, known), ({"CA/act/C-46": ["DEI-14"]}, {"CA/act/C-46"}))
        sheet([{"chapter": "A-0.6", "title": "x", "suggested": "", "why": "", "decision": "maybe", "your_categories": ""}])
        with self.assertRaises(SheetError):
            approved(path, known)
        sheet([{"chapter": "A-0.6", "title": "x", "suggested": "", "why": "", "decision": "", "your_categories": "DEI-99"}])
        with self.assertRaises(SheetError):
            approved(path, known)

    def test_methods_page_in_both_languages_and_linked_from_about(self):
        out = self.build()
        en, fr = self.read(out, "en/methods"), self.read(out, "fr/methodes")
        self.assertIn("Methodology and limitations", en)
        self.assertIn("Repealed and expired Acts", en)
        self.assertIn("Méthodologie et limites", fr)
        self.assertIn('href="/en/methods/"', self.read(out, "en/about"))
        self.assertIn('href="/fr/methodes/"', self.read(out, "fr"))      # in the navigation

    def test_versions_are_compared(self):
        v2 = ACT_XML.replace("means anything.", "means anything that hinders.").replace(
            "<Section><Label>3</Label>", "<Section><Label>2.1</Label><Text>New rule.</Text></Section><Section><Label>3</Label>")
        for lang in ("en", "fr"):
            (self.root / f"bronze/justice-laws-xml/aa/{lang}2.xml").write_text(v2.format(lang=lang), encoding="utf-8")
        for d in self.data["documents"][:2]:
            d["versions"][1]["file"] = d["versions"][1]["file"].replace(".xml", "2.xml")
        out = self.build()
        self.assertEqual(check(out), [])
        record = self.read(out, "en/acts/T-1")
        self.assertIn('href="/en/acts/T-1/changes/2/">Compare with version 1</a>', record)
        page = self.read(out, "en/acts/T-1/changes/2")
        self.assertIn("Sections changed: 1. Added: 1. Removed: 0.", page)
        self.assertIn('<ins><span class="sr">added: </span>anything that hinders.</ins>', page)
        self.assertIn("Section 2.1", page)
        self.assertIn('hreflang="fr" href="/fr/lois/T-1/modifications/2/"', page)
        self.assertTrue((out / "fr/lois/T-1/modifications/2/index.html").exists())

    def test_same_file_versions_have_no_comparison(self):
        out = self.build()
        self.assertFalse((out / "en/acts/T-1/changes").exists())
        self.assertNotIn("Compare with", self.read(out, "en/acts/T-1"))

    def test_compare_sections(self):
        old = ACT_XML.format(lang="en").encode()
        keys = [k for k, _, _ in sections(old)]
        self.assertEqual(keys, ["1", "2", "3"])
        self.assertNotIn("2023, c. 8", sections(old)[1][2])           # amendment notes are not compared
        new = old.replace(b"<Section><Label>3</Label>", b"<Section><Label>9</Label>")
        self.assertEqual([(c["kind"], c["key"]) for c in compare(old, new)], [("removed", "3"), ("added", "9")])
        self.assertEqual(compare(old, old), [])
        self.assertEqual(word_diff("a b c", "a x c", "-", "+"),
                         'a <del><span class="sr">- </span>b</del> <ins><span class="sr">+ </span>x</ins> c')
        long = " ".join(f"w{i}" for i in range(200))
        self.assertIn("…", word_diff(long + " end", long + " fin", "-", "+"))

    def history_build(self, **kw):
        imgs = self.root / "imgs"
        imgs.mkdir(exist_ok=True)
        (imgs / "t.jpg").write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x10\x00\x20" + b"\x00" * 20)
        image = {"file": "t.jpg", "canonical": "CA/act/T-1", "lang": None, "source_url": "https://commons.wikimedia.org/wiki/File:T.jpg",
                 "licence": "CC BY-SA 4.0", "licence_url": "https://creativecommons.org/licenses/by-sa/4.0",
                 "author": {"en": "A. Person", "fr": "A. Person"}, "alt": {"en": "A test picture", "fr": "Une image d'essai"},
                 "caption": {"en": "Test caption", "fr": "Légende d'essai"}}
        return self.build(categories={"CA/act/T-1": ["DEI-03"]}, taxonomy={"DEI-03": {"en": "Disability", "fr": "Handicap"}},
                          images=[image], images_dir=imgs, **kw)

    def test_history_lists_acts_changes_and_constitution_with_filters(self):
        out = self.history_build()
        self.assertEqual(check(out), [])
        page = self.read(out, "en/timeline")
        self.assertIn("<h1>Timeline and historical milestones</h1>", page)
        self.assertIn('class="history-filters" hidden', page)                 # shown by the script only
        self.assertIn('<option value="DEI-03">Disability</option>', page)
        self.assertIn('data-decade="2010" data-cats="DEI-03" data-kind="act"', page)
        self.assertIn('data-decade="2020" data-cats="DEI-03" data-kind="amended"', page)
        self.assertIn('data-kind="constitution"', page)                        # Charter s. 15, 1985
        self.assertIn('<h2 id="figures">In figures</h2>', page)
        self.assertIn('src="/assets/history.js"', page)
        # decade strip: each bar is a plain link to its decade, labelled with its count, works without the script
        self.assertIn('<nav class="decade-strip" aria-label="Entries by decade"', page)
        self.assertRegex(page, r'<a href="#d2010" data-decade="2010" data-dec-label="2010s" aria-label="2010s: \d+ entr(y|ies)">')
        self.assertIn('id="d2010"', page)
        self.assertIn('<input type="search" name="q"', page)
        fr = self.read(out, "fr/chronologie")
        self.assertIn("<h1>Chronologie et jalons historiques</h1>", fr)
        self.assertRegex(fr, r'aria-label="Années 2010 : \d+ entr')

    def test_images_carry_their_source_and_licence(self):
        out = self.history_build()
        record = self.read(out, "en/acts/T-1")
        self.assertIn('alt="A test picture" width="32" height="16" loading="lazy"', record)
        self.assertIn('Source: A. Person, <a href="https://creativecommons.org/licenses/by-sa/4.0">CC BY-SA 4.0</a>, via '
                      '<a href="https://commons.wikimedia.org/wiki/File:T.jpg">Wikimedia Commons</a>.', record)
        self.assertIn("Source : A. Person", self.read(out, "fr/lois/T-1"))
        self.assertTrue((out / "assets/history/t.jpg").exists())
        sources = self.read(out, "en/sources")
        self.assertIn('<h2 id="images">Images</h2>', sources)
        self.assertIn("Test caption", sources)

    def test_checker_flags_an_image_without_a_description(self):
        out = self.history_build()
        page = out / "en/acts/T-1/index.html"
        page.write_text(page.read_text().replace('alt="A test picture"', 'alt=""'))
        self.assertIn("en/acts/T-1/index.html: image without a description", check(out))

    def profile(self, cite):
        return {"CA/act/T-1": {"canonical": "CA/act/T-1", "written": "2026-12-22", "based_on_version": 2, "sections": [
            {"heading": {"en": "Obligations", "fr": "Obligations"},
             "items": [{"en": "Defines a barrier.", "fr": "Définit un obstacle.", "cite": cite}]},
            {"heading": {"en": "Court decisions", "fr": "Décisions"}, "items": [],
             "empty": {"en": "None in the collection yet.", "fr": "Aucune pour l'instant."}}]}}

    def test_at_a_glance_and_research_profile_with_section_links(self):
        out = self.build(profiles=self.profile(["2"]))
        self.assertEqual(check(out), [])
        page = self.read(out, "en/acts/T-1")
        self.assertIn("At a glance", page)
        self.assertIn("<dt>Jurisdiction</dt><dd>Federal</dd>", page)
        self.assertIn('Defines a barrier. <span class="cites">(<a href="/en/acts/T-1/text/#s-2">s.\u00a02</a>)</span>', page)
        self.assertIn("None in the collection yet.", page)
        self.assertIn("Research profile written December 22, 2026, from version 2", page)
        self.assertIn('art.\u00a02</a>', self.read(out, "fr/lois/T-1"))

    def test_profile_citing_a_missing_section_is_a_build_problem(self):
        out = self.root / "site"
        manifest = Site(self.data, data_root=self.root, out=out, today=date(2026, 12, 22), profiles=self.profile(["99"])).build()
        self.assertTrue(any("profile cites missing section(s) 99" in p for p in manifest["problems"]))

    def test_purpose_section_is_found(self):
        xml = ACT_XML.format(lang="en").replace("<Section><Label>2</Label>", "<Section><MarginalNote>Purpose</MarginalNote><Label>2</Label>").encode()
        self.assertEqual(purpose(xml)[0], "2")
        self.assertIsNone(purpose(ACT_XML.format(lang="en").encode()))

    def test_coverage_page_lists_sources_checks_and_gaps(self):
        from ssfa_site import coverage
        out = self.build(coverage=coverage.load())
        self.assertEqual(check(out), [])
        page = self.read(out, "en/coverage")
        compare = self.read(out, "en/jurisdictions/comparison")
        self.assertIn("Human Rights Code", compare)                          # Ontario, from the linked records
        self.assertIn("Not yet listed", compare)
        self.assertIn("City of Toronto", self.read(out, "en/jurisdictions/municipal"))
        self.assertIn("Refused automated reading", self.read(out, "en/progress-and-gaps/unresolved"))
        # the same clickable map, opening on automated reading
        self.assertEqual(page.count('<a class="tile '), 13)
        self.assertIn('data-start="access"', page)
        self.assertIn('<input type="radio" name="jmap-mode" value="access" checked>', page)
        self.assertIn('<a class="tile st-warn" href="/en/jurisdictions/qc/"', page)   # Quebec refused automated reading
        self.assertIn('src="/assets/jmap.js"', page)
        self.assertIn("<h1>Research coverage</h1>", page)
        self.assertIn('<a href="https://www.bclaws.gov.bc.ca/">BC Laws</a> <span class="quiet">(pilot)</span>', page)
        self.assertIn('<span class="cov cov-blocked">Refused</span>', page)            # LégisQuébec turned automated reading away
        self.assertIn("Halifax Regional Municipality", page)
        self.assertIn("1 of 14 jurisdictions collected. 13 provincial and territorial legislation sources registered, 7 of them open to automated reading when checked; terms of use read for 1 of them.", page)
        fr = self.read(out, "fr/couverture")
        self.assertIn("<h1>Couverture de la recherche</h1>", fr)
        self.assertIn("Colombie-Britannique", fr)

    def test_jurisdiction_pages_list_laws_by_link_without_copying_them(self):
        from ssfa_site import coverage
        out = self.build(coverage=coverage.load())
        self.assertEqual(check(out), [])
        index = self.read(out, "en/jurisdictions")
        self.assertIn('<a href="/en/jurisdictions/ns/">Nova Scotia</a>', index)
        self.assertIn("<dt>D. Link only</dt>", index)
        ns = self.read(out, "en/jurisdictions/ns")
        self.assertIn('<a href="https://nslegislature.ca/sites/default/files/legc/statutes/accessibility.pdf">Accessibility Act</a>', ns)
        self.assertIn("S.N.S. 2017, c. 2", ns)
        self.assertIn("Nova Scotia Human Rights Commission", ns)
        self.assertIn("Halifax Regional Municipality", ns)
        self.assertIn("have not been researched yet", self.read(out, "en/jurisdictions/sk"))
        # map: every province and territory is a tile linking to its page, labelled with its statuses, usable without the script
        self.assertEqual(index.count('<a class="tile '), 13)
        self.assertIn('<a class="tile st-strong" href="/en/jurisdictions/ns/" aria-label="Nova Scotia. Listed with a link: 3. Automated reading: Open. Terms of use: Read. Pilot jurisdiction."', index)
        self.assertIn('data-st-access="warn"', index)                              # Quebec refused automated reading
        self.assertIn('<fieldset class="jmap-modes" hidden>', index)
        self.assertIn('src="/assets/jmap.js"', index)
        self.assertIn('<section class="jmap jmap-real"', index)                    # real borders from research/maps/canada.json
        self.assertIn("Natural Earth (public domain)", index)
        self.assertIn('class="callout"', index)                                    # small provinces get a labelled box
        self.assertIn("Natural Earth", self.read(out, "en/sources"))
        on = self.read(out, "fr/competences/on")
        self.assertIn("Code des droits de la personne", on)                       # official French title
        self.assertIn('lang="en">Human Rights Code</a>', self.read(out, "fr/competences/bc"))   # no official French title

    def test_coverage_register_rejects_unknown_values(self):
        from ssfa_site import coverage
        bad = self.root / "bad.csv"
        bad.write_text(coverage.REGISTER.read_text(encoding="utf-8").replace(",ok,not_read,no,D,", ",maybe,not_read,no,D,", 1), encoding="utf-8")
        with self.assertRaises(ValueError):
            coverage.load(bad)

    def test_english_only_record_falls_back_with_a_note(self):
        out = self.build()
        page = self.read(out, "fr/constitution-et-tribunaux/constitution-1982-charter-s15")
        self.assertIn("Disponible en anglais seulement", page)
        self.assertIn('<h1 lang="en">', page)

    def test_own_enacting_statute_is_not_listed_as_an_amendment(self):
        page = self.read(self.build(), "en/acts/T-1")
        self.assertIn("S.C. 2023, c. 8", page)
        self.assertNotIn("S.C. 2019, c. 10", page)

    def test_regulation_links_to_its_act_and_back(self):
        out = self.build()
        self.assertIn('href="/en/acts/T-1/"', self.read(out, "en/regulations/SOR-1"))
        self.assertIn('href="/en/regulations/SOR-1/"', self.read(out, "en/acts/T-1"))

    def test_base_path_for_a_project_site(self):
        out = self.build(base="/ssfa/")
        self.assertIn('href="/ssfa/en/explore/"', self.read(out, "en"))
        self.assertIn('href="/ssfa/en/acts/"', self.read(out, "en/legislation"))
        self.assertEqual(check(out, base="/ssfa/"), [])


    def test_public_build_reports_errors_and_lists_itself(self):
        out = self.build(base="/ssfa/", indexable=True, site_url="https://me.github.io/ssfa/", issues_repo="me/ssfa")
        self.assertEqual(check(out, base="/ssfa/"), [])
        page = self.read(out, "en/acts/T-1")
        self.assertIn("https://github.com/me/ssfa/issues/new?template=report-error.yml", page)
        self.assertIn("page=https%3A%2F%2Fme.github.io%2Fssfa%2Fen%2Facts%2FT-1%2F", page)
        self.assertIn("record=CA%2Fact%2FT-1%20%28en%29", page)
        self.assertIn("Report an error on this page", self.read(out, "en/acts/T-1/text"))
        self.assertIn("Signaler une erreur", self.read(out, "fr/signaler-une-erreur"))
        self.assertIn("Reports are public", self.read(out, "en/report-an-error"))
        self.assertIn('href="/ssfa/en/report-an-error/"', self.read(out, "en"))
        sitemap = (out / "sitemap.xml").read_text()
        self.assertIn("<loc>https://me.github.io/ssfa/fr/lois/T-1/</loc>", sitemap)
        self.assertIn("Sitemap: https://me.github.io/ssfa/sitemap.xml", (out / "robots.txt").read_text())
        self.assertNotIn("noindex", page)

    def test_no_report_links_without_a_repository(self):
        out = self.build()
        self.assertNotIn("issues/new", self.read(out, "en/acts/T-1"))
        self.assertFalse((out / "sitemap.xml").exists())


class TextTests(unittest.TestCase):
    def test_justice_renderer(self):
        r = JusticeRenderer()
        out = r.render(ACT_XML.format(lang="en").encode())
        self.assertIn('<section class="law-s" id="s-1">', out)
        self.assertIn('<span class="lbl">1</span> This Act may be cited as the <em>Test Act</em>.', out)
        self.assertIn("<dfn>barrier</dfn>", out)
        self.assertIn('<p class="hist">2023, c. 8, s. 1</p>', out)
        self.assertIn("<td>x &lt;script&gt;</td>", out)
        self.assertEqual([t[2] for t in r.toc], ["Part 1", "Division A", "Division B"])
        self.assertNotIn("An Act", out)                 # the Identification block is not law text

    def test_clml_renderer_one_element(self):
        out = ClmlRenderer().render(CLML, "s-15")
        self.assertIn('<span class="lbl">(1)</span> Every individual is equal', out)
        with self.assertRaises(ValueError):
            ClmlRenderer().render(CLML, "missing")


if __name__ == "__main__":
    unittest.main()


class DeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.site = Path(self.tmp.name)
        (self.site / "en").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def manifest(self, **kw):
        import json
        m = {"built": "2026-12-22", "base": "/ssfa-site/", "pages": 1, "with_legisinfo": False, "problems": []}
        m.update(kw)
        (self.site / "build.json").write_text(json.dumps(m))

    def test_guards(self):
        from ssfa_site.deploy import expected_base, preflight
        self.assertEqual(expected_base("me/ssfa-site", False), "/ssfa-site/")
        self.assertEqual(expected_base("me/me.github.io", False), "/")
        self.assertEqual(expected_base("me/ssfa-site", True), "/")
        self.manifest(with_legisinfo=True, base="/")
        problems, _ = preflight(self.site, "unnotedme/unfinished-record-code")
        joined = " ".join(problems)
        self.assertIn("code repository", joined)
        self.assertIn("LEGISinfo", joined)
        self.assertIn("code repository", " ".join(preflight(self.site, "unnotedme/still-so-far-away")[0]))   # its old name
        self.assertIn("rebuild with make site BASE=/unfinished-record-code/", joined)
        self.manifest()
        self.manifest(issues_repo="other/repo", indexable=True)
        problems, _ = preflight(self.site, "me/ssfa-site")
        self.assertTrue(any("error reports go to other/repo" in p for p in problems))
        self.assertTrue(any("needs --site-url" in p for p in problems))
        self.manifest()
        problems, m = preflight(self.site, "me/ssfa-site")
        self.assertEqual(problems, [])
        self.assertGreater(m["size_bytes"], 0)
