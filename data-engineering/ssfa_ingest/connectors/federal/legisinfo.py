"""LEGISinfo connector: federal bills since 1994 (35th Parliament), with their stage dates.

Source: Parliament of Canada, LEGISinfo JSON exports (Library of Parliament).

    https://www.parl.ca/legisinfo/en/bills/json?parlsession=44-1      every bill in a session
    https://www.parl.ca/legisinfo/en/bill/44-1/c-13/json              one bill, with stages

Both files are bilingual (fields ending En/Fr), so each bill becomes an English and a French
document sharing one stored file (ADR-008, ADR-013). What is fetched:

* every session list (35-1 onward; earlier sessions return an empty list);
* the bill file for every bill that received Royal Assent, since only it gives the statute
  citation (StatuteYear, StatuteChapter) that links a bill to the Acts it enacted or amended;
* the bill file for every bill in a session still under way, so a bill's version changes only
  when that bill changes, not whenever any bill in the session does.

Dates. The bill files give local dates without a zone ("2023-06-20T00:00:00"). The session
lists give the same values shifted, as if those local times were UTC and then converted to
Eastern time ("2023-06-19T20:00:00-04:00"). Converting a zoned value back to UTC recovers the
local date; tests/test_legisinfo.py pins this against a real pair.

Royal Assent by written declaration: LEGISinfo's date is the day both Houses were notified,
which can differ from the declaration itself. The Act's own enacted date is compared when the
two are linked; differences are logged, not resolved.

Terms: content is under Crown and parliamentary copyright (parl.ca Important Notices). The
originals are kept for research and are not republished; see the source register.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timezone

from ...httpclient import HttpClient, PermanentFetchError
from ...models import DocumentRecord, FetchedDocument, SourceRef, validate_record
from ..base import BaseConnector, IngestionReport

BASE = "https://www.parl.ca/legisinfo/en"
FIRST_PARLIAMENT = 35  # LEGISinfo starts in 1994; the 34th returns an empty list
SESSION = re.compile(r"^(\d{1,2})-(\d)$")
BILL_NUMBER = re.compile(r"^([CS])-(\d+[A-Z]?)$")

# Source field -> (event type, chamber). Readings are the only stages both files carry.
EVENT_FIELDS = [
    ("PassedHouseFirstReadingDateTime", "first_reading", "house"),
    ("PassedHouseSecondReadingDateTime", "second_reading", "house"),
    ("PassedHouseThirdReadingDateTime", "third_reading", "house"),
    ("PassedSenateFirstReadingDateTime", "first_reading", "senate"),
    ("PassedSenateSecondReadingDateTime", "second_reading", "senate"),
    ("PassedSenateThirdReadingDateTime", "third_reading", "senate"),
    ("ReceivedRoyalAssentDateTime", "royal_assent", None),
]


class LegisInfoError(Exception):
    pass


def source_date(value: str | None) -> date | None:
    """A LEGISinfo date or datetime as the local calendar date (see module docstring)."""
    if not value or value.startswith("0001-01-01"):
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.date()


def _clean(value) -> str:
    return " ".join(str(value).split()) if value else ""


def bill_facts(b: dict, file_kind: str) -> dict:
    """Language-neutral facts about one bill from a session-list or bill file entry."""
    number = _clean(b.get("NumberCode")).upper()
    m = BILL_NUMBER.match(number)
    if not m:
        raise LegisInfoError(f"unexpected bill number {number!r}")
    parliament, session = int(b["ParliamentNumber"]), int(b["SessionNumber"])
    events = []
    for name, kind, chamber in EVENT_FIELDS:
        d = source_date(b.get(name))
        if d:
            events.append({"type": kind, "chamber": chamber, "date": d.isoformat(), "source_field": name})
    year, chapter = b.get("StatuteYear"), b.get("StatuteChapter")
    statute = {"year": int(year), "chapter": int(chapter)} if year and chapter else None
    sponsor = _clean(b.get("SponsorPersonName"))
    return {
        "number": number,
        "parliament": parliament,
        "session": session,
        "chamber": "house" if m.group(1) == "C" else "senate",
        "legisinfo_id": b.get("Id"),
        "bill_type": _clean(b.get("BillDocumentTypeName")) or None,
        "is_government_bill": b.get("IsGovernmentBill"),
        "is_pro_forma": bool(b.get("IsProForma")),
        # The last stage reached. For a session that has ended, a bill "at second reading"
        # went no further; LEGISinfo does not record that as an event, and neither do we.
        "status": {"en": _clean(b.get("StatusNameEn")) or None, "fr": _clean(b.get("StatusNameFr")) or None},
        "sponsor": {"name": sponsor or None, "title": _clean(b.get("SponsorAffiliationTitle")) or None} if sponsor else None,
        "statute": statute,
        "reinstated_from": _clean(b.get("ReinstatedFromBillNumberCode")) or None,
        "reinstated_as": _clean(b.get("ReinstatedAsBillNumberCode")) or None,
        "events": events,
        "file": file_kind,
    }


def titles(b: dict, lang: str) -> tuple[str, str | None]:
    suffix = "En" if lang == "en" else "Fr"
    long_title = _clean(b.get(f"LongTitle{suffix}"))
    short_title = _clean(b.get(f"ShortTitle{suffix}")) or None
    if not long_title:
        long_title = short_title or (f"Bill {b['NumberCode']}" if lang == "en" else f"Projet de loi {b['NumberCode']}")
    return long_title, short_title


def bill_url(parliament: int, session: int, number: str) -> str:
    return f"{BASE}/bill/{parliament}-{session}/{number.lower()}/json"


def _entries(content: bytes) -> list[dict]:
    try:
        data = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise LegisInfoError(f"not JSON: {exc}") from exc
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
        raise LegisInfoError("expected a list of bill objects")
    return data


class LegisInfoConnector(BaseConnector):
    source_id = "legisinfo"
    connector_version = "0.1.0"
    min_interval = 1.0  # parl.ca: one request a second

    def __init__(self, store, *, sessions: Sequence[str] | None = None, detail: str = "auto",
                 http: HttpClient | None = None, **kwargs):
        """sessions=None discovers every session from 35-1. detail: 'auto' (assented bills and
        sessions under way), 'all', or 'none'."""
        super().__init__(store, **kwargs)
        if detail not in ("auto", "all", "none"):
            raise ValueError("detail must be auto, all or none")
        for s in sessions or []:
            if not SESSION.match(s):
                raise ValueError(f"bad session {s!r}; expected e.g. 44-1")
        self.sessions = list(sessions) if sessions else None
        self.detail = detail
        self.http = http or HttpClient()
        self.lists: dict[str, list[dict]] = {}

    # -- discovery -------------------------------------------------------------
    def _get_list(self, session: str) -> tuple[FetchedDocument, list[dict]]:
        ref = SourceRef(self.source_id, f"sessions/{session}.json", f"{BASE}/bills/json?parlsession={session}")
        doc = self.fetch_with_retry(ref)
        return doc, _entries(doc.content)

    def _session_lists(self) -> Iterable[tuple[str, FetchedDocument, list[dict]]]:
        if self.sessions is not None:
            for s in self.sessions:
                doc, entries = self._get_list(s)
                yield s, doc, entries
            return
        parliament = FIRST_PARLIAMENT
        while True:
            found_any = False
            for number in range(1, 10):
                s = f"{parliament}-{number}"
                doc, entries = self._get_list(s)
                if not entries:
                    break
                found_any = True
                yield s, doc, entries
            if not found_any:
                return
            parliament += 1

    def discover(self, since: datetime | None = None) -> Iterable[SourceRef]:
        raise NotImplementedError("LEGISinfo runs through run(): lists and bills are fetched together")

    def run(self, since: datetime | None = None) -> IngestionReport:
        report = IngestionReport(self.source_id, self.connector_version, started_at=datetime.now().astimezone())
        for session, doc, entries in self._session_lists():
            report.discovered += 1
            self.lists[session] = entries
            ongoing = any(e.get("IsSessionOngoing") for e in entries)
            wanted = [e for e in entries if self._wants_detail(e, ongoing)]
            detailed = {_clean(e.get("NumberCode")).upper() for e in wanted}
            # The list is the original for every bill whose own file is not fetched.
            self._accept(doc, [e for e in entries if _clean(e.get("NumberCode")).upper() not in detailed],
                         "session-list", report)
            for e in wanted:
                report.discovered += 1
                number = _clean(e.get("NumberCode")).upper()
                ref = SourceRef(self.source_id, f"bills/{session}/{number}.json",
                                bill_url(int(e["ParliamentNumber"]), int(e["SessionNumber"]), number))
                try:
                    bill_doc = self.fetch_with_retry(ref)
                    bill_entries = _entries(bill_doc.content)
                except Exception as exc:
                    report.failed += 1
                    report.errors.append({"source_identifier": ref.source_identifier, "stage": "fetch", "error": str(exc)})
                    continue
                self._accept(bill_doc, bill_entries, "bill-detail", report)
        report.finished_at = datetime.now().astimezone()
        return report

    def _wants_detail(self, entry: dict, ongoing: bool) -> bool:
        if self.detail == "none":
            return False
        return self.detail == "all" or ongoing or bool(entry.get("ReceivedRoyalAssent"))

    def _accept(self, doc: FetchedDocument, entries: list[dict], kind: str, report: IngestionReport) -> None:
        """Store the original first, then emit an EN and FR record for each bill it evidences."""
        result = self.store.put(doc)
        if result.outcome == "duplicate":
            report.duplicates += 1
            return
        if result.outcome == "changed":
            report.changed += 1
        else:
            report.stored_new += 1
        for entry in entries:
            try:
                records = self.records_for(doc, entry, kind)
            except Exception as exc:
                report.failed += 1
                report.errors.append({"source_identifier": doc.ref.source_identifier,
                                      "stage": "normalize", "error": f"{entry.get('NumberCode')}: {exc}"})
                continue
            for record in records:
                problems = validate_record(record)
                if problems:
                    report.invalid += 1
                    report.errors.append({"source_identifier": record.source_identifier, "stage": "validate",
                                          "error": problems})
                else:
                    report.records.append(record)

    # -- extraction ------------------------------------------------------------
    def fetch(self, ref: SourceRef) -> FetchedDocument:
        resp = self.http.get(ref.url, headers={"Accept": "application/json"})
        head = resp.content[:256].lstrip(b"\xef\xbb\xbf \r\n\t")
        if not head.startswith((b"[", b"{")):
            raise PermanentFetchError(f"{ref.url} did not return JSON")
        return FetchedDocument(ref, resp.content, "application/json", datetime.now(timezone.utc))

    def records_for(self, doc: FetchedDocument, entry: dict, kind: str) -> list[DocumentRecord]:
        facts = bill_facts(entry, kind)
        session = f"{facts['parliament']}-{facts['session']}"
        canonical = f"CA/bill/{session}/{facts['number']}"
        first = next((e["date"] for e in facts["events"] if e["type"] == "first_reading"), None)
        records = []
        for lang in ("en", "fr"):
            long_title, short_title = titles(entry, lang)
            records.append(DocumentRecord(
                canonical_identifier=canonical,
                title=long_title,
                record_family="legislative",
                document_type="bill",
                legal_force="proposed_law",
                language=lang,
                jurisdiction_code="CA",
                source_id=self.source_id,
                source_identifier=f"{session}/{facts['number']}",
                source_url=bill_url(facts["parliament"], facts["session"], facts["number"]).removesuffix("/json")
                           .replace("/legisinfo/en/", f"/legisinfo/{lang}/"),
                checksum=doc.checksum,
                retrieved_at=doc.retrieved_at,
                verification_status="extracted",
                published_on=date.fromisoformat(first) if first else None,
                metadata={"bill": facts, "short_title": short_title, "file_identifier": doc.ref.source_identifier},
            ))
        return records

    def extract_metadata(self, document: FetchedDocument) -> dict:
        return {"entries": _entries(document.content)}

    def normalize(self, document: FetchedDocument, metadata: dict) -> DocumentRecord:
        raise NotImplementedError("one LEGISinfo file yields many records; use records_for()")

    def reextract(self, record: dict) -> list[DocumentRecord]:
        """Rebuild the records for one bill from its stored original, fetching nothing."""
        content = self.store.read(self.store.uri_for(self.source_id, record["checksum"], "application/json"))
        ref = SourceRef(self.source_id, record["metadata"]["file_identifier"], record["source_url"])
        doc = FetchedDocument(ref, content, "application/json", datetime.fromisoformat(record["retrieved_at"]))
        if doc.checksum != record["checksum"]:
            raise LegisInfoError(f"stored file for {record['source_identifier']} does not match its checksum")
        number = record["source_identifier"].split("/")[1]
        entry = next((e for e in _entries(content) if _clean(e.get("NumberCode")).upper() == number), None)
        if entry is None:
            raise LegisInfoError(f"{number} not in {ref.source_identifier}")
        return [r for r in self.records_for(doc, entry, record["metadata"]["bill"]["file"])
                if r.language == record["language"]]
