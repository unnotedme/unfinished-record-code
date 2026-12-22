"""S3 signing and the bronze upload rules (no network)."""
import hashlib
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from ssfa_ingest.connectors import TransientError
from ssfa_ingest.models import FetchedDocument, SourceRef
from ssfa_ingest.s3 import EMPTY_SHA256, ObjectInfo, S3Client, sign
from ssfa_ingest.storage import BronzeStore
from ssfa_ingest.upload import UploadError, plan_upload, upload


class SigningTests(unittest.TestCase):
    def test_matches_the_aws_documentation_example(self):
        # "GET Object" example from the AWS Signature Version 4 documentation for S3.
        h = sign("GET", "examplebucket.s3.amazonaws.com", "/test.txt", "", {"Range": "bytes=0-9"}, EMPTY_SHA256,
                 "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1",
                 datetime(2013, 5, 24, tzinfo=timezone.utc))
        self.assertEqual(h["authorization"],
                         "AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/s3/aws4_request, "
                         "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date, "
                         "Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
        self.assertNotIn("host", h)

    def test_rejects_bad_endpoints(self):
        for bad in ("127.0.0.1:8333", "ftp://x", "http://"):
            with self.assertRaises(ValueError):
                S3Client(bad, "a", "b")


class FakeS3:
    def __init__(self, fail_puts=0):
        self.objects, self.puts, self.fail_puts = {}, [], fail_puts

    def head(self, bucket, key):
        o = self.objects.get((bucket, key))
        return None if o is None else ObjectInfo(len(o[0]), hashlib.md5(o[0]).hexdigest(), o[1])

    def put(self, bucket, key, body, content_type, metadata):
        if self.fail_puts:
            self.fail_puts -= 1
            raise TransientError("503")
        self.puts.append((key, content_type))
        self.objects[(bucket, key)] = (body, dict(metadata))
        return hashlib.md5(body).hexdigest()


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        store = BronzeStore(self.data / "bronze")
        for i in range(2):
            doc = FetchedDocument(SourceRef("src", f"a/{i}.xml", f"https://example.test/{i}"),
                                  f"<Statute n='{i}'/>".encode(), "application/xml", datetime.now(timezone.utc))
            store.put(doc)

    def tearDown(self):
        self.tmp.cleanup()

    def originals(self):
        return sorted(p for p in (self.data / "bronze").rglob("*.xml"))

    def test_plans_originals_and_sidecars_not_the_snapshot_log(self):
        items = plan_upload(self.data)
        self.assertEqual(len(items), 4)
        self.assertTrue(all(i.key.startswith("bronze/src/") for i in items))
        self.assertFalse(any(i.key.endswith("snapshots.jsonl") for i in items))
        self.assertEqual({i.content_type for i in items}, {"application/xml", "application/json"})
        xml = next(i for i in items if i.key.endswith(".xml"))
        self.assertEqual(xml.key, f"bronze/src/{xml.sha256[:2]}/{xml.sha256}.xml")

    def test_altered_original_stops_everything(self):
        target = self.originals()[0]
        target.chmod(0o644)
        target.write_bytes(b"<Statute tampered='1'/>")
        with self.assertRaisesRegex(UploadError, "does not match its name"):
            plan_upload(self.data)

    def test_unknown_files_are_refused(self):
        (self.originals()[0].parent / "notes.txt").write_text("hi")
        with self.assertRaisesRegex(UploadError, "refusing to guess"):
            plan_upload(self.data)

    def test_upload_then_rerun_sends_nothing(self):
        s3 = FakeS3()
        first = upload(s3, "b", plan_upload(self.data))
        self.assertEqual((first.uploaded, first.already_there, first.errors), (4, 0, []))
        stored = s3.objects[("b", next(k for _, k in s3.objects if k.endswith(".xml")))]
        self.assertEqual(stored[1]["sha256"], hashlib.sha256(stored[0]).hexdigest())
        again = upload(s3, "b", plan_upload(self.data))
        self.assertEqual((again.uploaded, again.already_there, len(s3.puts)), (0, 4, 4))

    def test_never_overwrites_a_different_object(self):
        s3 = FakeS3()
        items = plan_upload(self.data)
        s3.objects[("b", items[0].key)] = (b"something else", {"sha256": "0" * 64})
        report = upload(s3, "b", items)
        self.assertEqual((report.uploaded, len(report.errors)), (3, 1))
        self.assertIn("never overwritten", report.errors[0])
        self.assertEqual(s3.objects[("b", items[0].key)][0], b"something else")

    def test_transient_errors_are_retried(self):
        s3 = FakeS3(fail_puts=2)
        report = upload(s3, "b", plan_upload(self.data), sleep=lambda s: None)
        self.assertEqual((report.uploaded, report.errors), (4, []))

    def test_mismatch_after_upload_is_an_error(self):
        class Corrupting(FakeS3):
            def put(self, bucket, key, body, content_type, metadata):
                return super().put(bucket, key, body[:-1], content_type, metadata)
        report = upload(Corrupting(), "b", plan_upload(self.data))
        self.assertEqual(len(report.errors), 4)
        self.assertIn("does not match the file after upload", report.errors[0])


if __name__ == "__main__":
    unittest.main()
