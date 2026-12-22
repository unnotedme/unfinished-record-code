"""Common interface every SSFA source connector implements (charter §15).

Subclasses implement discover / fetch / extract_metadata / normalize.
The base class provides retry with exponential backoff, rate limiting,
validation, immutable storage, change detection and a run report.
"""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime

from ..models import DocumentRecord, FetchedDocument, SourceRef, validate_record
from ..storage import BronzeStore, StoreResult

log = logging.getLogger("ssfa.ingest")


class TransientError(Exception):
    """A failure worth retrying (timeout, HTTP 429/5xx)."""


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 4
    base_delay: float = 1.0
    max_delay: float = 30.0

    def delay(self, attempt: int) -> float:
        return min(self.max_delay, self.base_delay * (2 ** (attempt - 1)))


@dataclass
class IngestionReport:
    source_id: str
    connector_version: str
    started_at: datetime
    finished_at: datetime | None = None
    discovered: int = 0
    stored_new: int = 0
    changed: int = 0
    duplicates: int = 0
    invalid: int = 0
    failed: int = 0
    records: list[DocumentRecord] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)


class BaseConnector(ABC):
    source_id: str = ""
    connector_version: str = "0.0.0"
    #: Minimum seconds between fetches. Respect each source's terms of use.
    min_interval: float = 1.0

    def __init__(
        self,
        store: BronzeStore,
        retry: RetryPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        if not self.source_id:
            raise TypeError(f"{type(self).__name__} must set source_id")
        self.store = store
        self.retry = retry or RetryPolicy()
        self._sleep = sleep
        self._clock = clock
        self._last_fetch: float | None = None

    # -- to implement ------------------------------------------------------
    @abstractmethod
    def discover(self, since: datetime | None = None) -> Iterable[SourceRef]:
        """Yield available source records, optionally only those changed since a time."""

    @abstractmethod
    def fetch(self, ref: SourceRef) -> FetchedDocument:
        """Retrieve one document. Raise TransientError for retryable failures."""

    @abstractmethod
    def extract_metadata(self, document: FetchedDocument) -> dict:
        """Pull source metadata (title, dates, identifiers) from the raw document."""

    @abstractmethod
    def normalize(self, document: FetchedDocument, metadata: dict) -> DocumentRecord:
        """Map to the SSFA record model."""

    # -- provided ----------------------------------------------------------
    def validate(self, record: DocumentRecord) -> list[str]:
        return validate_record(record)

    def store_document(self, document: FetchedDocument) -> StoreResult:
        return self.store.put(document)

    def _rate_limit(self) -> None:
        if self._last_fetch is not None:
            wait = self.min_interval - (self._clock() - self._last_fetch)
            if wait > 0:
                self._sleep(wait)
        self._last_fetch = self._clock()

    def fetch_with_retry(self, ref: SourceRef) -> FetchedDocument:
        for attempt in range(1, self.retry.max_attempts + 1):
            self._rate_limit()
            try:
                return self.fetch(ref)
            except TransientError as exc:
                if attempt == self.retry.max_attempts:
                    raise
                delay = self.retry.delay(attempt)
                log.warning("transient failure on %s (attempt %d): %s; retrying in %.1fs",
                            ref.source_identifier, attempt, exc, delay)
                self._sleep(delay)
        raise AssertionError("unreachable")

    def process(self, ref: SourceRef, report: IngestionReport) -> None:
        """Fetch, store, normalize and validate one reference. Safe to call for manual reprocessing."""
        try:
            document = self.fetch_with_retry(ref)
        except Exception as exc:  # one bad record never stops a run
            report.failed += 1
            report.errors.append({"source_identifier": ref.source_identifier, "stage": "fetch", "error": str(exc)})
            return

        # Store the original before anything else can go wrong: bronze is the evidence.
        result = self.store_document(document)
        if result.outcome == "duplicate":
            report.duplicates += 1
            return

        try:
            record = self.normalize(document, self.extract_metadata(document))
        except Exception as exc:
            report.failed += 1
            report.errors.append({"source_identifier": ref.source_identifier, "stage": "normalize", "error": str(exc)})
            return

        problems = self.validate(record)
        if problems:
            report.invalid += 1
            report.errors.append({"source_identifier": ref.source_identifier, "stage": "validate", "error": problems})
            return

        if result.outcome == "changed":
            report.changed += 1
        elif result.outcome == "new":
            report.stored_new += 1
        else:  # "existing": original already in bronze (history runs re-extract it)
            report.duplicates += 1
        report.records.append(record)

    def run(self, since: datetime | None = None) -> IngestionReport:
        report = IngestionReport(self.source_id, self.connector_version, started_at=datetime.now().astimezone())
        for ref in self.discover(since):
            report.discovered += 1
            self.process(ref, report)
        report.finished_at = datetime.now().astimezone()
        log.info("ingestion %s: %d discovered, %d new, %d changed, %d duplicate, %d invalid, %d failed",
                 self.source_id, report.discovered, report.stored_new, report.changed,
                 report.duplicates, report.invalid, report.failed)
        return report
