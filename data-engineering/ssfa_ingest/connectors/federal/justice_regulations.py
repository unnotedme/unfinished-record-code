"""Federal regulations from Justice Canada's XML repository (same repository and licence as the Acts).

Each regulation is a pair of files, eng/regulations/<number>.xml and fra/reglements/<numéro>.xml,
listed in lookup/lookup.xml with the other language's entry (olid). A regulation names the Act it is
made under in its own <EnablingAuthority>; lookup.xml's Act-to-regulation relationships are the
fallback. Links are written by legal.link_regulations_to_acts() as 'regulates_under' (ADR-016).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date, datetime
from typing import Iterable, Sequence

from ...models import DocumentRecord
from ..base import FetchedDocument, SourceRef
from .justice_laws import (LIMS, XML_LANG, JusticeLawsConnector, NotAStatuteError, _date, _iso, _text,
                           parse_xml, text_checksum)

REG_DIRS = {"en": "eng/regulations", "fr": "fra/reglements"}
REG_PAGE = {"en": "https://laws-lois.justice.gc.ca/eng/regulations/{stem}/",
            "fr": "https://laws-lois.justice.gc.ca/fra/reglements/{stem}/"}


def file_stem(alpha_number: str) -> str:
    """'SOR/2021-241' -> 'SOR-2021-241'; 'C.R.C., c. 10' -> 'C.R.C.,_c._10' (the repository's file names)."""
    return alpha_number.strip().replace("/", "-").replace(" ", "_")


def parse_lookup_regulations(content: bytes) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """({lookup id: regulation entry}, {lookup id of a regulation: [enabling Act chapters]})."""
    root = parse_xml(content)
    regs = {}
    for g in root.iterfind("./Regulations/Regulation"):
        regs[g.get("id")] = {
            "lookup_id": g.get("id"), "other_language_id": g.get("olid"),
            "number": (g.findtext("AlphaNumber") or "").strip(),
            "language": (g.findtext("Language") or "").strip(),
            "short_title": (g.findtext("ShortTitle") or "").strip(),
            "last_consolidation": _date(g.findtext("LastConsolidationDate")),
            "consolidated": (g.findtext("ConsolidateFlag") or "").strip() == "True",
        }
    acts_of: dict[str, list[str]] = {}
    for s in root.iterfind("./Statutes/Statute"):
        ch = (s.findtext("ChapterNumber") or "").strip()
        for rel in s.iterfind("./Relationships/Relationship"):
            acts_of.setdefault(rel.get("rid"), []).append(ch)
    return regs, acts_of


def _ymd(el: ET.Element | None):
    """<X><Date><YYYY>2021</YYYY><MM>12</MM><DD>13</DD></Date></X> -> date."""
    d = el.find("Date") if el is not None else None
    if d is None:
        return None
    try:   # months and days are not always zero-padded (<MM>3</MM>)
        return date(int(d.findtext("YYYY")), int(d.findtext("MM")), int(d.findtext("DD")))
    except (TypeError, ValueError):
        return None


def parse_regulation(content: bytes) -> dict:
    root = parse_xml(content)
    if root.tag != "Regulation":
        raise NotAStatuteError(f"root element is <{root.tag}>, expected <Regulation>")
    ident = root.find("Identification")
    if ident is None:
        raise NotAStatuteError("missing <Identification>")
    enabling = []
    for auth in ident.iterfind("EnablingAuthority"):
        for x in auth.iter("XRefExternal"):
            if x.get("reference-type") == "act" and x.get("link"):
                enabling.append({"chapter": x.get("link").strip(), "name": " ".join("".join(x.itertext()).split())})
    body = root.find("Body")
    sections = list(body.iterfind("Section")) if body is not None else []
    return {
        "language": root.get(XML_LANG),
        "number": _text(ident.find("InstrumentNumber")),
        "regulation_type": root.get("regulation-type"),
        "gazette_part": root.get("gazette-part"),
        "registered_on": _ymd(ident.find("RegistrationDate")),
        "consolidated_on": _ymd(ident.find("ConsolidationDate")),
        "long_title": _text(ident.find("LongTitle")),
        "short_title": _text(ident.find("ShortTitle")),
        "enabling_authority": _text(ident.find("EnablingAuthority")),
        "enabling_acts": enabling,
        "maker_order": _text(ident.find("RegulationMakerOrder")),
        "in_force": {"yes": True, "no": False}.get(root.get("in-force")),
        "pit_date": _date(root.get(f"{LIMS}pit-date")),
        "last_amended": _date(root.get(f"{LIMS}lastAmendedDate")),
        "current_to": _date(root.get(f"{LIMS}current-date")),
        "enacted_on": _date(root.get(f"{LIMS}enacted-date")),
        "text_checksum": text_checksum(root),
        "section_count": len(sections),
        "repealed_section_count": sum(s.find("./Text/Repealed") is not None for s in sections),
    }


class JusticeRegulationsConnector(JusticeLawsConnector):
    source_id = "justice-laws-regulations"
    connector_version = "0.1.0"

    def __init__(self, store, *, acts: Sequence[str] | None = None, numbers: Sequence[str] | None = None, **kwargs):
        """acts: only regulations made under these Act chapters (by lookup.xml). numbers: only these
        regulation numbers (English, e.g. SOR/2021-241). Neither: every consolidated regulation."""
        super().__init__(store, chapters=None, **kwargs)
        self.acts = None if acts is None else set(acts)
        self.numbers = None if numbers is None else set(numbers)
        self._regs: dict[str, dict] = {}
        self._acts_of: dict[str, list[str]] = {}
        self._by_path: dict[str, dict] = {}

    def _canonical(self, entry: dict) -> str:
        en = entry if entry["language"] == "en" else self._regs.get(entry["other_language_id"], entry)
        return f"CA/regulation/{file_stem(en['number'])}"

    def discover(self, since: datetime | None = None) -> Iterable[SourceRef]:
        self._regs, self._acts_of = parse_lookup_regulations(self.http.get(self.raw_url("lookup/lookup.xml")).content)
        if self.numbers:
            unknown = self.numbers - {r["number"] for r in self._regs.values() if r["language"] == "en"}
            if unknown:
                raise ValueError(f"regulations not in lookup.xml at {self.commit[:7]}: {sorted(unknown)}")
        for entry in sorted(self._regs.values(), key=lambda r: (r["language"], r["number"])):
            if entry["language"] not in self.languages or not entry["consolidated"]:
                continue
            en = entry if entry["language"] == "en" else self._regs.get(entry["other_language_id"], entry)
            if self.numbers is not None and en["number"] not in self.numbers:
                continue
            if self.acts is not None and not self.acts & set(self._acts_of.get(entry["lookup_id"], [])):
                continue
            if since and entry["last_consolidation"] and entry["last_consolidation"] < since.date():
                continue
            path = f"{REG_DIRS[entry['language']]}/{file_stem(entry['number'])}.xml"
            self._by_path[path] = entry
            yield SourceRef(self.source_id, path, self.raw_url(path))

    def path_language(self, identifier: str) -> str:
        return "en" if identifier.startswith("eng/") else "fr"

    def extract_metadata(self, document: FetchedDocument) -> dict:
        meta = parse_regulation(document.content)
        path = document.ref.source_identifier
        if meta["language"] != self.path_language(path):
            raise NotAStatuteError(f"xml:lang={meta['language']!r} but file is in the {self.path_language(path)} folder")
        entry = self._by_path.get(path)
        if entry is None:
            raise NotAStatuteError(f"{path} is not in lookup.xml")
        if file_stem(meta["number"]) != file_stem(entry["number"]):
            raise NotAStatuteError(f"number {meta['number']!r} does not match lookup entry {entry['number']!r}")
        meta["lookup"] = entry
        meta["canonical_identifier"] = self._canonical(entry)
        meta["lookup_enabling_acts"] = sorted(set(self._acts_of.get(entry["lookup_id"], [])))
        return meta

    def reextract(self, record: dict) -> DocumentRecord:
        m = record["metadata"]
        self._regs[m["lookup_id"]] = {"lookup_id": m["lookup_id"], "other_language_id": None,
                                      "number": m["number"], "language": record["language"],
                                      "short_title": "", "last_consolidation": None, "consolidated": True}
        self._by_path[record["source_identifier"]] = self._regs[m["lookup_id"]]
        self._acts_of[m["lookup_id"]] = m.get("lookup_enabling_acts", [])
        content = self.store.read(self.store.uri_for(self.source_id, record["checksum"], "application/xml"))
        ref = SourceRef(self.source_id, record["source_identifier"], record["source_url"])
        document = FetchedDocument(ref, content, "application/xml", datetime.fromisoformat(record["retrieved_at"]))
        if document.checksum != record["checksum"]:
            raise NotAStatuteError(f"stored file for {record['source_identifier']} does not match its checksum")
        meta = self.extract_metadata(document)
        meta["canonical_identifier"] = record["canonical_identifier"]     # pairing came from lookup.xml at fetch time
        return self.normalize(document, meta)

    def version_start(self, document, metadata):
        for field in ("last_amended", "pit_date", "registered_on"):
            if metadata.get(field):
                return metadata[field], {"last_amended": "lastAmendedDate", "pit_date": "pit-date",
                                         "registered_on": "RegistrationDate"}[field]
        return None, "none"

    def normalize(self, document: FetchedDocument, metadata: dict) -> DocumentRecord:
        lang = metadata["language"]
        stem = document.ref.source_identifier.rsplit("/", 1)[-1].removesuffix(".xml")
        valid_from, basis = self.version_start(document, metadata)
        # The file's own statement wins; lookup.xml fills in when the file names no Act.
        enabling = [a["chapter"] for a in metadata["enabling_acts"]] or metadata["lookup_enabling_acts"]
        return DocumentRecord(
            canonical_identifier=metadata["canonical_identifier"],
            title=metadata["short_title"] or metadata["long_title"] or metadata["number"],
            record_family="legislative",
            document_type="regulation",
            legal_force="binding_law",
            language=lang,
            jurisdiction_code="CA",
            source_id=self.source_id,
            source_identifier=document.ref.source_identifier,
            source_url=document.ref.url,
            checksum=document.checksum,
            retrieved_at=document.retrieved_at,
            verification_status="extracted",
            published_on=metadata["registered_on"] or metadata["pit_date"],
            candidate_domains=[],
            valid_from=valid_from,
            valid_from_precision="day",
            text_checksum=metadata["text_checksum"],
            metadata={
                **self.provenance(document),
                "valid_from_basis": basis,
                "official_page": REG_PAGE[lang].format(stem=stem),
                "number": metadata["number"],
                "lookup_id": metadata["lookup"]["lookup_id"],
                "regulation_type": metadata["regulation_type"],
                "gazette_part": metadata["gazette_part"],
                "long_title": metadata["long_title"],
                "registered_on": _iso(metadata["registered_on"]),
                "enabling_authority": metadata["enabling_authority"],
                "enabling_acts": sorted(set(enabling)),
                "enabling_acts_basis": "file" if metadata["enabling_acts"] else "lookup.xml",
                "lookup_enabling_acts": metadata["lookup_enabling_acts"],
                "maker_order": metadata["maker_order"],
                "in_force": metadata["in_force"],
                "pit_date": _iso(metadata["pit_date"]),
                "last_amended": _iso(metadata["last_amended"]),
                "current_to": _iso(metadata["current_to"]),
                "consolidated_on": _iso(metadata["consolidated_on"]),
                "section_count": metadata["section_count"],
                "repealed_section_count": metadata["repealed_section_count"],
                "connector_version": self.connector_version,
                "notice": "Unofficial reproduction. Consult the official page for the authoritative text.",
            },
        )
