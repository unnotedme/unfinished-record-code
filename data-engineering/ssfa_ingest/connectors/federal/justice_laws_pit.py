"""Justice Laws point-in-time connector: every version of each Act since 2003.

Source: Justice Canada's bulk point-in-time XML (open-data dataset 4d277b82, Open Government
Licence – Canada), served by anonymous FTP at ftp://205.193.86.89/PITXML/. Layout:

    PITXML/acts/<chapter>/<yyyymmdd>/<chapter>.xml     English
    PITXML/lois/<chapter>/<yyyymmdd>/<chapter>.xml     French

Each folder holds the version that started on that date (PITXML-INFO.txt). The files use the
same <Statute> schema as the current XML, so parsing and text hashing are shared with
JusticeLawsConnector. Two differences:

* The folder name is the version's start. Most files were regenerated in June 2026 and carry
  the *current* lastAmendedDate and current-date (H-6 folder 20021231 says "last amended
  2024-08-19"), so the file's own dates cannot be used here.
* Some folders repeat the previous text: Justice's version changed (usually the editorial
  annexes), the law's words did not. The database treats those as the same legal version.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, datetime, timezone

from ...ftpclient import FtpClient
from ...httpclient import PermanentFetchError
from ...models import FetchedDocument, SourceRef
from ..base import TransientError
from .justice_laws import PILOT_CHAPTERS, JusticeLawsConnector, NotAStatuteError, _date

PIT_HOST = "205.193.86.89"
PIT_ROOT = "/PITXML"
PIT_DIRS = {"en": "acts", "fr": "lois"}


class JusticeLawsPitConnector(JusticeLawsConnector):
    source_id = "justice-laws-pit"
    connector_version = "0.3.0"
    min_interval = 0.5  # a government FTP server; one request at a time, politely spaced

    def __init__(self, store, *, chapters: Sequence[str] | None = PILOT_CHAPTERS,
                 languages: Sequence[str] = ("en", "fr"), ftp: FtpClient | None = None,
                 until: date | None = None, skip_missing: bool = False, **kwargs):
        """chapters=None means every Act folder on the server. until: skip versions starting on
        or after this date (e.g. those already covered by repository history)."""
        super().__init__(store, chapters=chapters, languages=languages, **kwargs)
        self.ftp = ftp or FtpClient(PIT_HOST)
        self.until = until
        self.skip_missing = skip_missing
        self._folder_dates: dict[str, date] = {}
        # Folders skipped while listing every Act (a missing French folder, an empty one).
        self.skipped: list[dict] = []

    def _list(self, path: str) -> list[str]:
        for attempt in range(1, self.retry.max_attempts + 1):
            self._rate_limit()
            try:
                return self.ftp.list(path)
            except TransientError:
                if attempt == self.retry.max_attempts:
                    raise
                self._sleep(self.retry.delay(attempt))
        raise AssertionError("unreachable")

    def discover(self, since: datetime | None = None) -> Iterable[SourceRef]:
        if self.chapters is None:
            wanted = self._list(f"{PIT_ROOT}/{PIT_DIRS['en']}")  # one folder per Act
        else:
            wanted = self.chapters
        for ch in wanted:
            for lang in self.languages:
                folder = f"{PIT_ROOT}/{PIT_DIRS[lang]}/{ch}"
                try:
                    versions = [n for n in self._list(folder) if len(n) == 8 and n.isdigit()]
                    if not versions:
                        raise ValueError(f"no point-in-time versions for {ch} ({lang}) at {folder}")
                except (ValueError, PermanentFetchError, TransientError) as exc:
                    if self.chapters is not None and not self.skip_missing:
                        raise
                    # One odd folder must not end a multi-hour run over every Act.
                    self.skipped.append({"chapter": ch, "language": lang, "error": str(exc)})
                    continue
                for v in versions:
                    start = _date(v)
                    if start is None:
                        continue
                    if self.until and start >= self.until:
                        continue
                    if since and start < since.date():
                        continue
                    identifier = f"{PIT_DIRS[lang]}/{ch}/{v}/{ch}.xml"
                    self._folder_dates[identifier] = start
                    yield SourceRef(self.source_id, identifier, f"ftp://{PIT_HOST}{PIT_ROOT}/{identifier}")

    def fetch(self, ref: SourceRef) -> FetchedDocument:
        content = self.ftp.get(f"{PIT_ROOT}/{ref.source_identifier}")
        head = content[:512].lstrip(b"\xef\xbb\xbf \r\n\t").lower()
        if head.startswith((b"<!doctype html", b"<html")):
            raise NotAStatuteError(f"received HTML instead of XML for {ref.source_identifier}")
        return FetchedDocument(ref, content, "application/xml", datetime.now(timezone.utc))

    def store_document(self, document: FetchedDocument):
        # Each version has its own path, so the normal snapshot log applies.
        return self.store.put(document)

    # -- hooks ---------------------------------------------------------------
    def path_language(self, identifier: str) -> str:
        return "en" if identifier.startswith(PIT_DIRS["en"] + "/") else "fr"

    def _folder_date(self, identifier: str) -> date | None:
        if identifier in self._folder_dates:
            return self._folder_dates[identifier]
        parts = identifier.split("/")
        return _date(parts[2]) if len(parts) == 4 else None

    def version_start(self, document: FetchedDocument, metadata: dict):
        start = self._folder_date(document.ref.source_identifier)
        if start is None:
            raise NotAStatuteError(f"no version folder date in {document.ref.source_identifier}")
        return start, "pit-folder"

    def provenance(self, document: FetchedDocument) -> dict:
        start = self._folder_date(document.ref.source_identifier)
        return {"pit_folder": start.isoformat() if start else None, "dataset": "open.canada.ca 4d277b82"}

    def reextract(self, record: dict):
        """Rebuild a record from its stored original, fetching nothing."""
        ref = SourceRef(self.source_id, record["source_identifier"], record["source_url"])
        content = self.store.read(self.store.uri_for(self.source_id, record["checksum"], "application/xml"))
        document = FetchedDocument(ref, content, "application/xml", datetime.fromisoformat(record["retrieved_at"]))
        if document.checksum != record["checksum"]:
            raise NotAStatuteError(f"stored file for {record['source_identifier']} does not match its checksum")
        return self.normalize(document, self.extract_metadata(document))
