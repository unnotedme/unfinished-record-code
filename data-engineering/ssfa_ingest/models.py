"""SSFA record model shared by every connector."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime

from .vocab import jurisdiction_codes, taxonomy_codes, vocabularies

LANGUAGES = {"en", "fr", "iu", "cr", "oj", "mi", "xx"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class SourceRef:
    """A record a connector has discovered but not yet fetched."""
    source_id: str
    source_identifier: str
    url: str


@dataclass(frozen=True)
class FetchedDocument:
    ref: SourceRef
    content: bytes
    mime_type: str
    retrieved_at: datetime

    @property
    def checksum(self) -> str:
        return sha256(self.content)


@dataclass
class DocumentRecord:
    """Normalized SSFA record. Mirrors core.documents plus provenance."""
    canonical_identifier: str
    title: str
    record_family: str
    document_type: str
    legal_force: str
    language: str
    jurisdiction_code: str
    source_id: str
    source_identifier: str
    source_url: str
    checksum: str
    retrieved_at: datetime
    verification_status: str = "ingested"
    published_on: date | None = None
    candidate_domains: list[str] = field(default_factory=list)
    verified_by: str | None = None
    verified_at: datetime | None = None
    metadata: dict = field(default_factory=dict)
    # For legal texts: the date this text took effect, and a hash of the text alone (no
    # metadata), so files that differ only in labels map to the same legal version.
    valid_from: date | None = None
    valid_from_precision: str = "day"
    text_checksum: str | None = None


def validate_record(record: DocumentRecord) -> list[str]:
    """Return a list of problems; empty means valid. Rules follow the charter §9 and §18."""
    v = vocabularies()
    errors: list[str] = []

    def check_in(name: str, value: str, allowed) -> None:
        if value not in allowed:
            errors.append(f"{name}: {value!r} is not an allowed value")

    for name in ("canonical_identifier", "title", "source_identifier", "source_url"):
        if not getattr(record, name):
            errors.append(f"{name}: required")

    check_in("record_family", record.record_family, v["record_family"])
    check_in("document_type", record.document_type, v["document_type"])
    check_in("legal_force", record.legal_force, v["legal_force"])
    check_in("verification_status", record.verification_status, v["verification_status"])
    check_in("language", record.language, LANGUAGES)
    check_in("valid_from_precision", record.valid_from_precision, v["date_precision"])
    check_in("jurisdiction_code", record.jurisdiction_code, jurisdiction_codes())
    for code in record.candidate_domains:
        check_in("candidate_domains", code, taxonomy_codes())

    for name in ("checksum", "text_checksum"):
        value = getattr(record, name)
        if name == "text_checksum" and value is None:
            continue
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            errors.append(f"{name}: must be a lowercase SHA-256 hex digest")

    # A bill is never binding law; an Act is never merely proposed.
    if record.document_type == "bill" and record.legal_force == "binding_law":
        errors.append("legal_force: a bill cannot be binding_law; link the resulting Act instead")
    if record.document_type == "act" and record.legal_force == "proposed_law":
        errors.append("legal_force: an act cannot be proposed_law; use document_type 'bill'")

    # ADR-006: connectors and models never verify.
    if record.verification_status in v["human_only_statuses"]:
        if not (record.verified_by and record.verified_at):
            errors.append("verification_status: human_verified/published require verified_by and verified_at")

    for name in ("published_on", "valid_from"):
        value = getattr(record, name)
        if value and not (1600 <= value.year <= date.today().year + 5):
            errors.append(f"{name}: outside plausible range")

    return errors
