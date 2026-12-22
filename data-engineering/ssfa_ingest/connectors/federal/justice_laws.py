"""Justice Laws connector: consolidated federal Acts in XML.

Source: Justice Canada's official repository github.com/justicecanada/laws-lois-xml
(Open Government Licence – Canada). We use it rather than laws-lois.justice.gc.ca/eng/XML
because the website serves a bot-check page to automated clients, and the repository's
git history preserves earlier consolidations.

Every run pins one commit, so a run is reproducible: source URLs point at that commit,
and the commit SHA is stored with each record.

History mode (history=True) also fetches every earlier copy of each file from the
repository's commit history, which starts on 2021-02-26. Each copy becomes a record
pinned to its own commit. Two dates in a file can disagree: lims:pit-date sometimes
changes when the text does not, and has moved backwards between commits (H-6: 2023-06-22,
then 2021-08-31). lims:lastAmendedDate tracks the text. So a legal version is identified by
a hash of its text alone (text_checksum) and starts on lastAmendedDate (valid_from).

Scope today: Acts (Statutes) only. Regulations, annual statutes (2001+) and the
Constitution Acts (not in the lookup file) are later work.
"""
from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timezone
from urllib.parse import quote

from ...httpclient import HttpClient, PermanentFetchError
from ..base import TransientError
from ...models import DocumentRecord, FetchedDocument, SourceRef
from ..base import BaseConnector

REPO = "justicecanada/laws-lois-xml"
RAW = "https://raw.githubusercontent.com/" + REPO
API_HEAD = f"https://api.github.com/repos/{REPO}/commits/main"
API_COMMITS = f"https://api.github.com/repos/{REPO}/commits"
LIMS = "{http://justice.gc.ca/lims}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
LANG_DIRS = {"en": "eng/acts", "fr": "fra/lois"}
OFFICIAL_PAGE = {"en": "https://laws-lois.justice.gc.ca/eng/acts/{ch}/",
                 "fr": "https://laws-lois.justice.gc.ca/fra/lois/{ch}/"}

# Justice's point-in-time data begins on 2003-01-01; every version older than that is dated
# 2002-12-31, in the PIT folders and in current files alike (the 1960 Canadian Bill of Rights
# is "last amended 2002-12-31"). Such a version was in force by then and began earlier.
PIT_FLOOR = date(2002, 12, 31)

# Current consolidated Acts behind the research backlog. Chapter numbers were checked
# against lookup/lookup.xml on 2026-12-22. Note C-29 is the 1977 Citizenship Act and
# E-5.401 the 1995 Employment Equity Act; their predecessors are not consolidated.
PILOT_CHAPTERS = (
    "A-0.6",    # Accessible Canada Act (2019)
    "C-3.45",   # Canada Disability Benefit Act (2023)
    "C-12.3",   # Canadian Bill of Rights (1960)
    "C-18.7",   # Canadian Multiculturalism Act (1985/1988)
    "C-29",     # Citizenship Act (1977)
    "C-31.5",   # Civil Marriage Act (2005)
    "E-5.401",  # Employment Equity Act (1995)
    "H-6",      # Canadian Human Rights Act (1977)
    "I-5",      # Indian Act
    "O-3.01",   # Official Languages Act (1988)
    "P-4.2",    # Pay Equity Act (2018)
    "U-2.2",    # UN Declaration on the Rights of Indigenous Peoples Act (2021)
)


class NotAStatuteError(PermanentFetchError):
    """The response was not a Justice Laws <Statute> document (e.g. an HTML bot-check page)."""


def parse_xml(content: bytes) -> ET.Element:
    # Source files start with a UTF-8 BOM. Refuse entity declarations outright:
    # legislation XML never needs them and they are the usual XML-bomb vector.
    if b"<!ENTITY" in content[:4096]:
        raise NotAStatuteError("document declares XML entities; refusing to parse")
    try:
        return ET.fromstring(content.removeprefix(b"\xef\xbb\xbf"))
    except ET.ParseError as exc:
        raise NotAStatuteError(f"not well-formed XML: {exc}") from exc


def _date(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    try:
        if len(value) == 8 and value.isdigit():          # lookup: 20261130
            return date(int(value[:4]), int(value[4:6]), int(value[6:]))
        return date.fromisoformat(value)                # statute: 2024-08-19
    except ValueError:
        return None


def parse_lookup(content: bytes) -> list[dict]:
    """Statute entries from lookup/lookup.xml."""
    root = parse_xml(content)
    out = []
    for s in root.iterfind("./Statutes/Statute"):
        out.append({
            "lookup_id": s.get("id"),
            "chapter": (s.findtext("ChapterNumber") or "").strip(),
            "official_number": (s.findtext("OfficialNumber") or "").strip(),
            "language": (s.findtext("Language") or "").strip(),
            "short_title": (s.findtext("ShortTitle") or "").strip(),
            "last_consolidation": _date(s.findtext("LastConsolidationDate")),
            "consolidated": (s.findtext("ConsolidateFlag") or "").strip() == "True",
            "regulation_ids": [r.get("rid") for r in s.iterfind("./Relationships/Relationship")],
        })
    return out


def _text(el: ET.Element | None) -> str:
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


# Parts of a file that are not the law's text in force: metadata, the "recent amendments"
# list, and two editorial annexes printed after the Act: amendments not yet in force
# (Schedule id="NifProvs") and provisions of amending Acts reproduced for convenience
# (Schedule id="RelatedProvs"). These change without the Act's text changing.
NOT_TEXT = {"Identification", "RecentAmendments"}
EDITORIAL_SCHEDULES = {"NifProvs", "RelatedProvs"}
# Inside the text: amendment citations under each section ("2002, c. 7, s. 144(F).").
# Their punctuation differs between Justice's two feeds for the same text, and they change
# only when the text is amended, so they add nothing to a version's identity.
NOT_TEXT_INLINE = {"HistoricalNote"}


def _is_text(el: ET.Element) -> bool:
    return el.tag not in NOT_TEXT and not (el.tag == "Schedule" and el.get("id") in EDITORIAL_SCHEDULES)


def _words(el: ET.Element):
    """Text of el and its descendants, skipping NOT_TEXT_INLINE subtrees (but not their tails)."""
    if el.text:
        yield el.text
    for child in el:
        if child.tag not in NOT_TEXT_INLINE:
            yield from _words(child)
        if child.tail:
            yield child.tail


def text_checksum(root: ET.Element) -> str:
    """SHA-256 of the law's words only: titles, preamble, body, schedules.

    Attributes (dates, ids) and whitespace are ignored, so files that differ only in
    consolidation labels get the same value.
    """
    ident = root.find("Identification")
    parts = [_text(ident.find("LongTitle")) if ident is not None else "",
             _text(ident.find("ShortTitle")) if ident is not None else ""]
    for child in root:
        if _is_text(child):
            parts.append(child.tag)
            parts.append(" ".join(" ".join(_words(child)).split()))
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


# "2012, c. 19, s. 694" / "2012, ch. 19, art. 694". Revised-statute chapters ("R.S., 1985, c. H-6")
# have letters and are not annual statutes, so they never match.
# A note lists several chapters of one year without repeating it: "2017, c. 3, ss. 9, 11, c. 13, s. 1"
# (French "2017, ch. 3, art. 9 et 11, ch. 13, art. 1"). Supplements to the Revised Statutes,
# "c. 31 (1st Supp.)" / "ch. 31 (1er suppl.)", are not annual statutes.
_CITE_TOKEN = re.compile(r"(?<![\d-])(?P<year>(?:18|19|20)\d{2}),\s*ch?\.\s*(?P<ch>\d{1,4})(?![\d-])"
                         r"|,\s*ch?\.\s*(?P<bare>\d{1,4})(?![\d-])|(?P<stop>;|R\.S\.|L\.R\.)")
_SUPPLEMENT = re.compile(r"\s*\(\d+\w*\s*(?:Supp|suppl)", re.I)


def citations_in(text: str) -> list[tuple[int, int]]:
    """(year, chapter) pairs in a citation string, carrying the year over to bare chapters."""
    out, year = [], None
    for m in _CITE_TOKEN.finditer(text or ""):
        if m.group("stop"):
            year = None
            continue
        if _SUPPLEMENT.match(text, m.end()):
            year = None
            continue
        if m.group("year"):
            year = int(m.group("year"))
            out.append((year, int(m.group("ch"))))
        elif year is not None:
            out.append((year, int(m.group("bare"))))
    return out


def amending_citations(root: ET.Element) -> list[dict]:
    """Annual statutes (year, chapter) that amended this Act, with where each was cited.

    basis: recent-amendments (Identification/RecentAmendments, which gives a date),
    historical-note (a provision's history), not-in-force (Schedule NifProvs: passed, not yet
    in force). Related-provisions annexes are not amendments of the text and are skipped.
    """
    found: dict[tuple[int, int], dict] = {}

    def add(text: str, basis: str, when: str | None = None):
        for key in citations_in(text):
            entry = found.setdefault(key, {"year": key[0], "chapter": key[1], "bases": [], "dates": []})
            if basis not in entry["bases"]:
                entry["bases"].append(basis)
            if when and when not in entry["dates"]:
                entry["dates"].append(when)

    for a in root.iterfind("./Identification/RecentAmendments/Amendment"):
        add(_text(a.find("AmendmentCitation")), "recent-amendments", (a.findtext("AmendmentDate") or "").strip() or None)
    skip = set()
    for sched in root.iterfind("Schedule"):
        if sched.get("id") in EDITORIAL_SCHEDULES:
            skip.update(id(e) for e in sched.iter())
            if sched.get("id") == "NifProvs":
                for e in sched.iter():
                    if e.text:
                        add(e.text, "not-in-force")
    for note in root.iter("HistoricalNoteSubItem"):
        if id(note) not in skip:
            add(_text(note), "historical-note")
    return sorted(found.values(), key=lambda e: (e["year"], e["chapter"]))


def parse_statute(content: bytes) -> dict:
    """Metadata and section outline from one consolidated Act."""
    root = parse_xml(content)
    if root.tag != "Statute":
        raise NotAStatuteError(f"root element is <{root.tag}>, expected <Statute>")
    ident = root.find("Identification")
    if ident is None:
        raise NotAStatuteError("missing <Identification>")

    consolidation = None
    for stage in ident.iterfind("./BillHistory/Stages"):
        if stage.get("stage") == "consolidation":
            d = stage.find("Date")
            if d is not None:
                try:
                    consolidation = date(int(d.findtext("YYYY")), int(d.findtext("MM")), int(d.findtext("DD")))
                except (TypeError, ValueError):
                    pass

    sections = []
    body = root.find("Body")
    for sec in (body.iterfind("Section") if body is not None else []):
        sections.append({
            "label": _text(sec.find("Label")),
            "marginal_note": _text(sec.find("MarginalNote")),
            "inforce_start": sec.get(f"{LIMS}inforce-start-date"),
            "last_amended": sec.get(f"{LIMS}lastAmendedDate"),
            # Whole section repealed: <Section><Label/><Text><Repealed>[Repealed, …]</Repealed></Text>
            "repealed": sec.find("./Text/Repealed") is not None,
            # Some subsection or paragraph repealed, section itself still standing.
            "partly_repealed": sec.find("./Text/Repealed") is None and sec.find(".//Repealed") is not None,
            "historical_notes": [_text(n) for n in sec.iterfind("./HistoricalNote/HistoricalNoteSubItem")],
        })

    return {
        "language": root.get(XML_LANG),
        "chapter": _text(ident.find("./Chapter/ConsolidatedNumber")),
        # The annual statute that enacted this Act (S.C. 2019, c. 10 for A-0.6), if stated.
        "enacted_by": _annual_statute(ident.find("./Chapter/AnnualStatuteId")),
        "enacted_on": _date((ident.find("Chapter").get(f"{LIMS}enacted-date") if ident.find("Chapter") is not None else None)),
        "amending_citations": amending_citations(root),
        "long_title": _text(ident.find("LongTitle")),
        "short_title": _text(ident.find("ShortTitle")),
        # The attribute is often absent (e.g. A-0.6, U-2.2): None means "not stated", not "not in force".
        "in_force": {"yes": True, "no": False}.get(root.get("in-force")),
        "bill_origin": root.get("bill-origin"),
        "bill_type": root.get("bill-type"),
        "has_previous_version": root.get("hasPreviousVersion") == "true",
        # pit-date: the point-in-time this consolidated text represents.
        "pit_date": _date(root.get(f"{LIMS}pit-date")),
        "last_amended": _date(root.get(f"{LIMS}lastAmendedDate")),
        "current_to": _date(root.get(f"{LIMS}current-date")),
        "consolidated_on": consolidation,
        "text_checksum": text_checksum(root),
        "has_amendments_not_in_force": root.find("./Schedule[@id='NifProvs']") is not None,
        "section_count": len(sections),
        "repealed_section_count": sum(s["repealed"] for s in sections),
        "partly_repealed_section_count": sum(s["partly_repealed"] for s in sections),
        "sections": sections,
    }


def _annual_statute(el: ET.Element | None) -> dict | None:
    if el is None:
        return None
    try:
        return {"year": int(el.findtext("YYYY")), "chapter": int(el.findtext("AnnualStatuteNumber"))}
    except (TypeError, ValueError):
        return None


class JusticeLawsConnector(BaseConnector):
    source_id = "justice-laws-xml"
    connector_version = "0.7.0"
    min_interval = 0.5  # raw.githubusercontent.com; be polite

    def __init__(self, store, *, chapters: Sequence[str] | None = PILOT_CHAPTERS,
                 languages: Sequence[str] = ("en", "fr"), http: HttpClient | None = None,
                 commit: str | None = None, history: bool = False, api_token: str | None = None,
                 **kwargs):
        """chapters=None means every consolidated Act (about 975 per language).

        history=True fetches every copy of each file in the repository's history up to the
        pinned commit. It lists commits through the GitHub API: one request per file, and
        GitHub allows 60 an hour without a token (api_token raises that limit).
        """
        super().__init__(store, **kwargs)
        unknown = set(languages) - set(LANG_DIRS)
        if unknown:
            raise ValueError(f"unsupported languages: {sorted(unknown)}")
        self.chapters = None if chapters is None else list(dict.fromkeys(chapters))
        self.languages = tuple(languages)
        self.http = http or HttpClient()
        self.commit = commit
        self.history = history
        self.api_token = api_token
        self._lookup: dict[tuple[str, str], dict] = {}
        self._commit_dates: dict[str, str] = {}

    # -- discovery ---------------------------------------------------------
    def resolve_commit(self) -> str:
        if not self.commit:
            resp = self.http.get(API_HEAD, headers={"Accept": "application/vnd.github.sha"})
            sha = resp.content.decode().strip()
            if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
                raise PermanentFetchError(f"unexpected commit id from GitHub: {sha[:60]!r}")
            self.commit = sha
        return self.commit

    def raw_url(self, path: str, commit: str | None = None) -> str:
        return f"{RAW}/{commit or self.resolve_commit()}/{path}"

    @staticmethod
    def commit_of(url: str) -> str:
        return url.removeprefix(RAW + "/").split("/", 1)[0]

    def _api_get(self, url: str):
        headers = {"Accept": "application/vnd.github+json"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        for attempt in range(1, self.retry.max_attempts + 1):
            self._rate_limit()
            try:
                return self.http.get(url, headers=headers)
            except TransientError:
                if attempt == self.retry.max_attempts:
                    raise
                self._sleep(self.retry.delay(attempt))
            except PermanentFetchError as exc:
                if "HTTP 403" in str(exc) or "HTTP 429" in str(exc):
                    raise PermanentFetchError(
                        f"{exc}. GitHub limits API use to 60 requests an hour without a token; "
                        "wait for the limit to reset or set GITHUB_TOKEN") from exc
                raise
        raise AssertionError("unreachable")

    def file_history(self, path: str) -> list[tuple[str, str]]:
        """(commit, committed_at) for every commit that changed path, oldest first."""
        out, page = [], 1
        while True:
            url = f"{API_COMMITS}?path={quote(path)}&sha={self.resolve_commit()}&per_page=100&page={page}"
            try:
                items = json.loads(self._api_get(url).content)
            except ValueError as exc:
                raise PermanentFetchError(f"unreadable commit list for {path}: {exc}") from exc
            if not isinstance(items, list):
                raise PermanentFetchError(f"unexpected commit list for {path}: {str(items)[:120]}")
            for c in items:
                sha = c.get("sha", "")
                if len(sha) != 40 or any(ch not in "0123456789abcdef" for ch in sha):
                    raise PermanentFetchError(f"unexpected commit id in history of {path}: {sha[:60]!r}")
                out.append((sha, c["commit"]["committer"]["date"]))
            if len(items) < 100:
                break
            page += 1
        return list(reversed(out))

    def discover(self, since: datetime | None = None) -> Iterable[SourceRef]:
        lookup = parse_lookup(self.http.get(self.raw_url("lookup/lookup.xml")).content)
        self._lookup = {(e["chapter"], e["language"]): e for e in lookup}
        wanted = self.chapters if self.chapters is not None else sorted({e["chapter"] for e in lookup})

        missing = [ch for ch in wanted for lang in self.languages if (ch, lang) not in self._lookup]
        if missing:
            # Surface typos and renumbered chapters instead of silently skipping them.
            raise ValueError(f"chapters not in lookup.xml at {self.commit[:7]}: {sorted(set(missing))}")

        for ch in wanted:
            for lang in self.languages:
                entry = self._lookup[(ch, lang)]
                if not entry["consolidated"]:
                    continue
                if since and entry["last_consolidation"] and entry["last_consolidation"] < since.date():
                    continue
                path = f"{LANG_DIRS[lang]}/{ch}.xml"
                # Identifier is the path, stable across commits, so a new consolidation
                # registers as "changed" for the same identifier.
                if not self.history:
                    yield SourceRef(self.source_id, path, self.raw_url(path))
                    continue
                for sha, committed_at in self.file_history(path):
                    if since and datetime.fromisoformat(committed_at) < since:
                        continue
                    self._commit_dates[sha] = committed_at
                    yield SourceRef(self.source_id, path, self.raw_url(path, sha))

    def reextract(self, record: dict) -> DocumentRecord:
        """Rebuild a record from its stored original, without fetching anything.

        Used when extraction improves. Facts that came from lookup.xml or the commit list
        at fetch time are carried over from the earlier record.
        """
        m = record["metadata"]
        commit = self.commit_of(record["source_url"])
        if m.get("committed_at"):
            self._commit_dates[commit] = m["committed_at"]
        lang = record["language"]
        ch = record["canonical_identifier"].rsplit("/", 1)[-1]
        self._lookup[(ch, lang)] = {"official_number": m.get("official_number"), "lookup_id": m.get("lookup_id"),
                                    "regulation_ids": m.get("regulation_ids", [])}
        ref = SourceRef(self.source_id, record["source_identifier"], record["source_url"])
        content = self.store.read(self.store.uri_for(self.source_id, record["checksum"], "application/xml"))
        document = FetchedDocument(ref, content, "application/xml", datetime.fromisoformat(record["retrieved_at"]))
        if document.checksum != record["checksum"]:
            raise NotAStatuteError(f"stored file for {record['source_identifier']} does not match its checksum")
        return self.normalize(document, self.extract_metadata(document))

    def store_document(self, document: FetchedDocument):
        # Historical copies must not disturb change detection (see BronzeStore.archive).
        return self.store.archive(document) if self.history else self.store.put(document)

    # -- fetching and parsing ----------------------------------------------
    def fetch(self, ref: SourceRef) -> FetchedDocument:
        resp = self.http.get(ref.url)
        head = resp.content[:512].lstrip(b"\xef\xbb\xbf \r\n\t").lower()
        if head.startswith((b"<!doctype html", b"<html")):
            raise NotAStatuteError(f"received HTML instead of XML for {ref.source_identifier}")
        return FetchedDocument(ref, resp.content, "application/xml", datetime.now(timezone.utc))

    def extract_metadata(self, document: FetchedDocument) -> dict:
        meta = parse_statute(document.content)
        path_lang = self.path_language(document.ref.source_identifier)
        if meta["language"] != path_lang:
            raise NotAStatuteError(f"xml:lang={meta['language']!r} but file is in the {path_lang} folder")
        expected_ch = document.ref.source_identifier.rsplit("/", 1)[-1].removesuffix(".xml")
        if meta["chapter"] != expected_ch:
            raise NotAStatuteError(f"chapter {meta['chapter']!r} does not match file {expected_ch!r}")
        lookup = self._lookup.get((meta["chapter"], meta["language"]), {})
        meta["official_number"] = lookup.get("official_number")
        meta["lookup_id"] = lookup.get("lookup_id")
        meta["regulation_ids"] = lookup.get("regulation_ids", [])
        return meta

    # -- hooks the point-in-time connector overrides -----------------------
    def path_language(self, identifier: str) -> str:
        return "en" if identifier.startswith("eng/") else "fr"

    def version_start(self, document: FetchedDocument, metadata: dict) -> tuple[date | None, str]:
        """(date the text took effect, which field it came from). See ADR-011."""
        if metadata["last_amended"]:
            return metadata["last_amended"], "lastAmendedDate"
        return metadata["pit_date"], "pit-date"

    def provenance(self, document: FetchedDocument) -> dict:
        commit = self.commit_of(document.ref.url)
        return {"commit": commit, "committed_at": self._commit_dates.get(commit)}

    def normalize(self, document: FetchedDocument, metadata: dict) -> DocumentRecord:
        lang, ch = metadata["language"], metadata["chapter"]
        valid_from, basis = self.version_start(document, metadata)
        return DocumentRecord(
            canonical_identifier=f"CA/act/{ch}",          # shared by EN and FR (ADR-008)
            title=metadata["short_title"] or metadata["long_title"],
            record_family="legislative",
            document_type="act",
            # Enacted, consolidated law. Whether it is in force is kept separately:
            # an Act can be binding law with sections not yet in force.
            legal_force="binding_law",
            language=lang,
            jurisdiction_code="CA",
            source_id=self.source_id,
            source_identifier=document.ref.source_identifier,
            source_url=document.ref.url,                  # pinned to the commit
            checksum=document.checksum,
            retrieved_at=document.retrieved_at,
            verification_status="extracted",
            published_on=metadata["pit_date"],
            candidate_domains=[],                         # classification is ML-01, not ingestion
            valid_from=valid_from,
            valid_from_precision="on_or_before" if valid_from == PIT_FLOOR else "day",
            text_checksum=metadata["text_checksum"],
            metadata={
                **self.provenance(document),
                "valid_from_basis": basis,
                "official_page": OFFICIAL_PAGE[lang].format(ch=ch),
                "long_title": metadata["long_title"],
                "official_number": metadata["official_number"],
                "in_force": metadata["in_force"],
                "bill_origin": metadata["bill_origin"],
                "bill_type": metadata["bill_type"],
                "pit_date": _iso(metadata["pit_date"]),
                "last_amended": _iso(metadata["last_amended"]),
                "current_to": _iso(metadata["current_to"]),
                "consolidated_on": _iso(metadata["consolidated_on"]),
                "has_previous_version": metadata["has_previous_version"],
                "has_amendments_not_in_force": metadata["has_amendments_not_in_force"],
                "section_count": metadata["section_count"],
                "repealed_section_count": metadata["repealed_section_count"],
                "partly_repealed_section_count": metadata["partly_repealed_section_count"],
                "regulation_ids": metadata["regulation_ids"],
                "enacted_by": metadata["enacted_by"],
                "enacted_on": _iso(metadata["enacted_on"]),
                "amending_citations": metadata["amending_citations"],
                "sections": metadata["sections"],
                "connector_version": self.connector_version,
                "notice": "Unofficial reproduction. Consult the official page for the authoritative text.",
            },
        )


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None
