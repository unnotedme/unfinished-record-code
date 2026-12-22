"""Point-in-time connector (FTP) and the FTP client's error handling."""
import ftplib
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ssfa_ingest.connectors import RetryPolicy, TransientError
from ssfa_ingest.connectors.federal.justice_laws import parse_statute
from ssfa_ingest.connectors.federal.justice_laws_pit import PIT_HOST, PIT_ROOT, JusticeLawsPitConnector
from ssfa_ingest.ftpclient import FtpClient
from ssfa_ingest.httpclient import PermanentFetchError
from ssfa_ingest.models import validate_record
from ssfa_ingest.storage import BronzeStore
from ssfa_ingest.tests.test_justice_laws import FIX

EN = (FIX / "H-6.en.xml").read_bytes()
FR = (FIX / "H-6.fr.xml").read_bytes()


def regenerated(content: bytes, folder: str) -> bytes:
    """Like Justice's June 2026 regeneration: pit-date is the folder, other dates are current."""
    iso = f"{folder[:4]}-{folder[4:6]}-{folder[6:]}"
    return content.replace(b'lims:pit-date="2024-08-19"', f'lims:pit-date="{iso}"'.encode())


def older_text(content: bytes) -> bytes:
    return content.replace(b"Short title", b"Title", 1).replace(b"Titre abr", b"Titre", 1)


class FakeFtp:
    def __init__(self, tree: dict[str, object], fail: dict[str, list] | None = None):
        self.tree, self.fail, self.calls, self.closed = tree, fail or {}, [], False

    def _maybe_fail(self, path):
        for marker, errors in self.fail.items():
            if path.endswith(marker) and errors:
                raise errors.pop(0)

    def list(self, path):
        self.calls.append(("list", path))
        self._maybe_fail(path)
        node = self.tree.get(path)
        if not isinstance(node, list):
            raise PermanentFetchError(f"FTP 550 for {path}")
        return node

    def get(self, path):
        self.calls.append(("get", path))
        self._maybe_fail(path)
        node = self.tree.get(path)
        if not isinstance(node, bytes):
            raise PermanentFetchError(f"FTP 550 for {path}")
        return node

    def close(self):
        self.closed = True


def tree(folders=("20021231", "20190712", "20230622")):
    t = {f"{PIT_ROOT}/acts/H-6": list(folders), f"{PIT_ROOT}/lois/H-6": list(folders)}
    for i, f in enumerate(folders):
        en, fr = (older_text(EN), older_text(FR)) if i == 0 else (EN, FR)
        t[f"{PIT_ROOT}/acts/H-6/{f}/H-6.xml"] = regenerated(en, f)
        t[f"{PIT_ROOT}/lois/H-6/{f}/H-6.xml"] = regenerated(fr, f)
    return t


class PitConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = BronzeStore(Path(self.tmp.name) / "bronze")

    def tearDown(self):
        self.tmp.cleanup()

    def connector(self, ftp, **kw):
        kw.setdefault("chapters", ["H-6"])
        return JusticeLawsPitConnector(self.store, ftp=ftp, sleep=lambda s: None,
                                       retry=RetryPolicy(max_attempts=3, base_delay=0), **kw)

    def test_one_record_per_version_folder_in_both_languages(self):
        report = self.connector(FakeFtp(tree())).run()
        self.assertEqual((report.discovered, report.stored_new, report.failed, report.invalid), (6, 6, 0, 0))
        en = [r for r in report.records if r.language == "en"]
        self.assertEqual([r.source_identifier for r in en],
                         ["acts/H-6/20021231/H-6.xml", "acts/H-6/20190712/H-6.xml", "acts/H-6/20230622/H-6.xml"])
        self.assertEqual(en[0].source_url, f"ftp://{PIT_HOST}{PIT_ROOT}/acts/H-6/20021231/H-6.xml")
        self.assertEqual({r.canonical_identifier for r in report.records}, {"CA/act/H-6"})
        for r in report.records:
            self.assertEqual(validate_record(r), [])
            self.assertEqual(r.source_id, "justice-laws-pit")

    def test_start_comes_from_the_folder_not_the_regenerated_dates(self):
        en = [r for r in self.connector(FakeFtp(tree())).run().records if r.language == "en"]
        # every file says "last amended 2024-08-19"; the folders say otherwise
        self.assertTrue(all(r.metadata["last_amended"] == "2024-08-19" for r in en))
        self.assertEqual([r.valid_from for r in en], [date(2002, 12, 31), date(2019, 7, 12), date(2023, 6, 22)])
        self.assertEqual({r.metadata["valid_from_basis"] for r in en}, {"pit-folder"})
        self.assertEqual(en[1].metadata["pit_folder"], "2019-07-12")
        self.assertNotIn("commit", en[1].metadata)

    def test_2002_12_31_is_a_floor(self):
        en = [r for r in self.connector(FakeFtp(tree())).run().records if r.language == "en"]
        self.assertEqual([r.valid_from_precision for r in en], ["on_or_before", "day", "day"])

    def test_repeated_text_keeps_its_checksum(self):
        en = [r for r in self.connector(FakeFtp(tree())).run().records if r.language == "en"]
        self.assertNotEqual(en[0].text_checksum, en[1].text_checksum)
        self.assertEqual(en[1].text_checksum, en[2].text_checksum)   # 2023 folder repeats 2019 text

    def test_until_skips_later_versions(self):
        report = self.connector(FakeFtp(tree()), until=date(2021, 2, 26)).run()
        self.assertEqual(report.discovered, 4)

    def test_rerun_is_all_duplicates(self):
        self.connector(FakeFtp(tree())).run()
        report = self.connector(FakeFtp(tree())).run()
        self.assertEqual((report.duplicates, len(report.records)), (6, 0))

    def test_missing_act_folder_fails_loudly(self):
        with self.assertRaises(PermanentFetchError):
            list(self.connector(FakeFtp(tree()), chapters=["Z-99"]).discover())

    def test_listing_every_act_skips_odd_folders(self):
        t = tree()
        t[f"{PIT_ROOT}/acts"] = ["H-6", "Z-1", "Z-2"]
        t[f"{PIT_ROOT}/acts/Z-1"] = []            # no version folders
        t[f"{PIT_ROOT}/acts/Z-2"] = ["20100101"]  # no French folder at all
        t[f"{PIT_ROOT}/acts/Z-2/20100101/Z-2.xml"] = regenerated(EN, "20100101").replace(b">H-6<", b">Z-2<")
        c = self.connector(FakeFtp(t), chapters=None)
        report = c.run()
        self.assertEqual(len(report.records), 7)  # H-6 in both languages, Z-2 in English
        self.assertEqual(sorted((x["chapter"], x["language"]) for x in c.skipped),
                         [("Z-1", "en"), ("Z-1", "fr"), ("Z-2", "fr")])

    def test_named_chapters_can_skip_missing_folders_when_asked(self):
        c = self.connector(FakeFtp(tree()), chapters=["Z-99", "H-6"], skip_missing=True)
        self.assertEqual(len(c.run().records), 6)
        self.assertEqual(len(c.skipped), 2)

    def test_missing_file_is_reported_and_run_continues(self):
        t = tree()
        del t[f"{PIT_ROOT}/acts/H-6/20190712/H-6.xml"]
        report = self.connector(FakeFtp(t)).run()
        self.assertEqual((report.failed, len(report.records)), (1, 5))

    def test_transient_errors_are_retried(self):
        ftp = FakeFtp(tree(), fail={"acts/H-6": [TransientError("timeout")],
                                    "20190712/H-6.xml": [TransientError("reset")]})
        report = self.connector(ftp).run()
        self.assertEqual((report.failed, len(report.records)), (0, 6))

    def test_wrong_language_in_folder_is_rejected(self):
        t = tree()
        t[f"{PIT_ROOT}/lois/H-6/20190712/H-6.xml"] = EN
        report = self.connector(FakeFtp(t)).run()
        self.assertEqual(report.failed, 1)

    def test_html_is_rejected(self):
        t = tree()
        t[f"{PIT_ROOT}/acts/H-6/20190712/H-6.xml"] = b"<!DOCTYPE html><html><title>Error</title></html>"
        self.assertEqual(self.connector(FakeFtp(t)).run().failed, 1)

    def test_reextract_needs_no_server(self):
        from dataclasses import asdict
        import json
        from ssfa_ingest.cli import _json_default
        first = self.connector(FakeFtp(tree())).run().records[0]
        saved = json.loads(json.dumps(asdict(first), default=_json_default))
        offline = FakeFtp({})
        again = self.connector(offline).reextract(saved)
        self.assertEqual(offline.calls, [])
        self.assertEqual((again.valid_from, again.valid_from_precision, again.text_checksum),
                         (first.valid_from, first.valid_from_precision, first.text_checksum))

    def test_all_lists_every_act_folder(self):
        t = tree()
        t[f"{PIT_ROOT}/acts"] = ["H-6"]
        report = self.connector(FakeFtp(t), chapters=None).run()
        self.assertEqual(report.discovered, 6)


class FloorInCurrentFilesTests(unittest.TestCase):
    def test_current_file_dated_on_the_floor(self):
        from ssfa_ingest.tests.test_justice_laws import FakeHttp, files
        from ssfa_ingest.connectors.federal.justice_laws import JusticeLawsConnector
        floored = EN.replace(b'lims:lastAmendedDate="2024-08-19"', b'lims:lastAmendedDate="2002-12-31"', 1)
        self.assertEqual(parse_statute(floored)["last_amended"], date(2002, 12, 31))
        with tempfile.TemporaryDirectory() as tmp:
            c = JusticeLawsConnector(BronzeStore(tmp), chapters=["H-6"], languages=["en"],
                                     http=FakeHttp(files(**{"eng/acts/H-6.xml": floored})), sleep=lambda s: None)
            (r,) = c.run().records
        self.assertEqual((r.valid_from, r.valid_from_precision), (date(2002, 12, 31), "on_or_before"))


class StubConn:
    def __init__(self, exc):
        self.exc, self.closed = exc, False

    def nlst(self, path):
        raise self.exc

    def close(self):
        self.closed = True


class FtpClientTests(unittest.TestCase):
    def client_with(self, exc):
        c = FtpClient("example.invalid")
        c._ftp = StubConn(exc)
        return c

    def test_not_found_is_permanent(self):
        c = self.client_with(ftplib.error_perm("550 The system cannot find the file specified."))
        with self.assertRaisesRegex(PermanentFetchError, "550"):
            c.list("/PITXML/acts/Z-99")

    def test_dropped_connection_is_transient_and_reconnects(self):
        c = self.client_with(EOFError())
        with self.assertRaises(TransientError):
            c.list("/PITXML/acts")
        self.assertIsNone(c._ftp)

    def test_names_not_paths(self):
        class Lister:
            def nlst(self, path):
                return ["/PITXML/acts/H-6/20021231", "20030401", "/PITXML/acts/H-6/20030401/"]
        c = FtpClient("example.invalid")
        c._ftp = Lister()
        self.assertEqual(c.list("/PITXML/acts/H-6"), ["20021231", "20030401"])


if __name__ == "__main__":
    unittest.main()
