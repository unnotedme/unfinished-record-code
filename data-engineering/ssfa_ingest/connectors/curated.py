"""Curated records: subjects no bulk connector covers, listed one by one in research/curated/records.json.

Each entry names the record (identifier, type, titles per language), where its original comes from, and the
evidence for every fact it states. Three kinds of original:

- "url":   an openly licensed file fetched politely (e.g. legislation.gov.uk XML, which asks for 5 s between requests);
- "inbox": a file a person downloaded by hand and put under <data>/inbox/ (for sites that refuse automated access);
- neither: a citation-only record. Its original is the entry itself, stored in bronze under source "ssfa-curated",
           because the source's terms do not allow keeping a copy (BAILII, UN).

Nothing here is verified: records load as extracted (with a file) or discovered (citation only), and the
review workflow decides. Facts an entry states without a file to back them carry their basis in metadata.
"""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

from ..httpclient import HttpClient
from ..models import DocumentRecord, FetchedDocument, SourceRef, validate_record
from .base import BaseConnector, IngestionReport, TransientError

CURATED_SOURCE = "ssfa-curated"
MIME = {".xml": "application/xml", ".pdf": "application/pdf", ".html": "text/html", ".json": "application/json"}


def element_text(content: bytes, element_id: str) -> str:
    """Whitespace-normalized words of the element with this id (any namespace)."""
    root = ET.fromstring(content)
    for el in root.iter():
        if el.get("id") == element_id:
            return " ".join(" ".join(el.itertext()).split())
    raise ValueError(f"no element with id {element_id!r}")


def entry_bytes(entry: dict) -> bytes:
    return (json.dumps(entry, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


class CuratedConnector(BaseConnector):
    source_id = CURATED_SOURCE
    connector_version = "0.1.0"
    min_interval = 5.0   # the strictest crawl delay among the curated sources (legislation.gov.uk)

    def __init__(self, store, manifest: Path, inbox: Path, *, http: HttpClient | None = None, **kw):
        super().__init__(store, **kw)
        self.manifest = Path(manifest)
        self.inbox = Path(inbox)
        self.http = http or HttpClient()
        self.waiting: list[dict] = []      # inbox entries whose file has not been supplied yet

    # The base interface: entries are discovered from the manifest; run() below does the rest.
    def discover(self, since=None):
        for e in self.entries():
            yield SourceRef(self._source_of(e), self._identifier_of(e), self._url_of(e))

    def fetch(self, ref: SourceRef) -> FetchedDocument:
        resp = self.http.get(ref.url)     # raises TransientError / PermanentFetchError itself
        ctype = resp.content_type.split(";")[0].strip() or "application/octet-stream"
        return FetchedDocument(ref, resp.content, ctype, datetime.now().astimezone())

    def extract_metadata(self, document):
        return {}

    def normalize(self, document, metadata):
        raise NotImplementedError("curated records are built in run()")

    # -- manifest -----------------------------------------------------------
    def entries(self) -> list[dict]:
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        return data["records"]

    @staticmethod
    def _source_of(e: dict) -> str:
        o = e["original"]
        return o["source_id"] if ("url" in o or "inbox" in o) else CURATED_SOURCE

    @staticmethod
    def _identifier_of(e: dict) -> str:
        o = e["original"]
        if "url" in o:
            return o["url"].split("://", 1)[1]
        if "inbox" in o:
            return f"inbox/{o['inbox']}"
        return f"entries/{e['id']}.json"

    @staticmethod
    def _url_of(e: dict) -> str:
        o = e["original"]
        # a file a person supplied: the page they got it from if recorded, else where it sits
        return o.get("url") or o.get("page_url") or (f"inbox:{o['inbox']}" if "inbox" in o else "")

    # -- run ----------------------------------------------------------------
    def run(self, since=None) -> IngestionReport:
        report = IngestionReport(self.source_id, self.connector_version, started_at=datetime.now().astimezone())
        cache: dict[str, FetchedDocument] = {}
        stored: dict[str, str] = {}       # one original may back several records: store it once
        for e in self.entries():
            report.discovered += 1
            ref = SourceRef(self._source_of(e), self._identifier_of(e), self._url_of(e))
            try:
                doc = self._original(e, ref, cache)
            except FileNotFoundError:
                self.waiting.append({"id": e["id"], "inbox": e["original"]["inbox"]})
                continue
            except Exception as exc:
                report.failed += 1
                report.errors.append({"source_identifier": ref.source_identifier, "stage": "fetch", "error": str(exc)})
                continue
            first = ref.source_identifier not in stored
            outcome = self.store.put(doc).outcome if first else "duplicate"
            stored[ref.source_identifier] = outcome
            try:
                records = [self.record(e, lang, doc) for lang in e["languages"]]
            except Exception as exc:
                report.failed += 1
                report.errors.append({"source_identifier": ref.source_identifier, "stage": "normalize", "error": str(exc)})
                continue
            bad = {r.language: validate_record(r) for r in records if validate_record(r)}
            if bad:
                report.invalid += 1
                report.errors.append({"source_identifier": ref.source_identifier, "stage": "validate", "error": bad})
                continue
            if outcome == "duplicate":
                report.duplicates += 1
            elif outcome == "changed":
                report.changed += 1
            else:
                report.stored_new += 1
            report.records.extend(records)
        report.finished_at = datetime.now().astimezone()
        return report

    def _original(self, e: dict, ref: SourceRef, cache: dict) -> FetchedDocument:
        o = e["original"]
        key = ref.source_identifier
        if key in cache:
            return cache[key]
        if "url" in o:
            doc = self.fetch_with_retry(ref)
        elif "inbox" in o:
            path = self.inbox / o["inbox"]
            content = path.read_bytes()       # FileNotFoundError: still waiting for a person to supply it
            doc = FetchedDocument(ref, content, MIME.get(path.suffix.lower(), "application/octet-stream"),
                                  datetime.now().astimezone())
        else:
            doc = FetchedDocument(ref, entry_bytes(e), "application/json", datetime.now().astimezone())
        cache[key] = doc
        return doc

    def record(self, e: dict, lang: str, doc: FetchedDocument) -> DocumentRecord:
        spec = e["languages"][lang]
        has_file = "url" in e["original"] or "inbox" in e["original"]
        text_checksum = None
        if spec.get("element_id"):
            text_checksum = hashlib.sha256(element_text(doc.content, spec["element_id"]).encode("utf-8")).hexdigest()
        elif has_file and e["document_type"] in ("act", "regulation", "constitutional_provision", "constitutional_amendment"):
            text_checksum = doc.checksum
        meta = {k: e[k] for k in ("citation", "facts", "evidence", "entered_by", "notes", "valid_from_basis",
                                   "backlog_priority", "summary", "categories", "categories_approved_on", "summary_checked_on", "summary_checked_against", "later", "related") if e.get(k) is not None}
        meta["original_kind"] = "file" if has_file else "citation-only"
        if not has_file:
            meta["cited_source"] = {"source_id": e["original"]["source_id"], "url": e["original"].get("page_url")}
        if spec.get("element_id"):
            meta["element_id"] = spec["element_id"]
        return DocumentRecord(
            canonical_identifier=e["id"],
            title=spec["title"],
            record_family=e["record_family"],
            document_type=e["document_type"],
            legal_force=e["legal_force"],
            language=lang,
            jurisdiction_code=e["jurisdiction_code"],
            source_id=doc.ref.source_id,
            # one file can back several records (an Act and one of its sections): name the part
            source_identifier=f"{doc.ref.source_identifier}#{e['id']}" if has_file else doc.ref.source_identifier,
            source_url=spec.get("page_url") or e["original"].get("page_url") or doc.ref.url,
            checksum=doc.checksum,
            retrieved_at=doc.retrieved_at,
            verification_status="extracted" if has_file else "discovered",
            published_on=_date(e.get("published_on")),
            candidate_domains=e.get("candidate_domains", []),
            metadata=meta,
            valid_from=_date(e.get("valid_from")),
            valid_from_precision=e.get("valid_from_precision", "day"),
            text_checksum=text_checksum,
        )
