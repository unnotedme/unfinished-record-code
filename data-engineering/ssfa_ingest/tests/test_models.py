import unittest
from dataclasses import replace
from datetime import datetime, timezone

from ssfa_ingest.models import DocumentRecord, sha256, validate_record

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


def record(**overrides) -> DocumentRecord:
    base = DocumentRecord(
        canonical_identifier="CA/act/H-6", title="Canadian Human Rights Act",
        record_family="legislative", document_type="act", legal_force="binding_law",
        language="en", jurisdiction_code="CA", source_id="justice-laws",
        source_identifier="H-6", source_url="https://laws-lois.justice.gc.ca/eng/acts/h-6/",
        checksum=sha256(b"x"), retrieved_at=NOW,
    )
    return replace(base, **overrides)


class ValidationTests(unittest.TestCase):
    def test_valid_record(self):
        self.assertEqual(validate_record(record()), [])

    def test_ai_or_connector_cannot_mark_human_verified(self):
        for status in ("human_verified", "published"):
            errors = validate_record(record(verification_status=status))
            self.assertTrue(any("verified_by" in e for e in errors), status)

    def test_human_verified_with_reviewer_is_allowed(self):
        self.assertEqual(validate_record(record(verification_status="human_verified",
                                                verified_by="reviewer-a", verified_at=NOW)), [])

    def test_bill_cannot_be_binding_law(self):
        errors = validate_record(record(document_type="bill"))
        self.assertTrue(any("bill cannot be binding_law" in e for e in errors))

    def test_failed_bill_is_valid_as_proposed_law(self):
        self.assertEqual(validate_record(record(document_type="bill", legal_force="proposed_law")), [])

    def test_unknown_vocabulary_values_rejected(self):
        errors = validate_record(record(jurisdiction_code="XX", candidate_domains=["DEI-99"], language="de"))
        self.assertEqual(len(errors), 3)

    def test_bad_checksum_rejected(self):
        self.assertTrue(validate_record(record(checksum="abc")))

    def test_missing_source_url_rejected(self):
        self.assertIn("source_url: required", validate_record(record(source_url="")))


if __name__ == "__main__":
    unittest.main()
