import json
import unittest
from urllib.parse import urlencode

from ssfa_ingest import review as rv
from ssfa_ingest.review_web import ReviewApp

PACKET = {"item": {"id": 7, "queue": "seed-backlog", "priority": 3, "subject": "Act <script>alert(1)</script>",
                   "status": "open", "guidance": None, "mapping_note": None},
          "documents": [{"language": "en", "canonical": "CA/act/X", "title": "X Act", "type": "act", "status": "extracted",
                         "sources": [{"source": "s", "url": "https://example.org/x?a=1&b=2", "retrieved": "2026-12-22"}]},
                        {"language": "fr", "canonical": "CA/act/X", "title": "Loi X", "type": "act", "status": "extracted"}],
          "taxonomy": [{"code": "DEI-03", "name": "Disability"}]}
HOST = {"Host": "127.0.0.1:8765"}


class FakeDb:
    def __init__(self, fail=None):
        self.sql, self.fail = [], fail

    def __call__(self, sql):
        self.sql.append(sql)
        if "research.review_queue" in sql:
            return json.dumps([{"id": 7, "priority": 3, "subject": "Act <b>", "status": "open", "documents": "CA/act/X en=extracted"}])
        if "jsonb_build_object(\n  'item'" in sql:
            return json.dumps(PACKET)
        if "research.reviewers" in sql:
            return json.dumps(["Reviewer A"])
        if self.fail:
            raise rv.ReviewError(self.fail)
        return "item 7 deferred"


class ReviewWebTests(unittest.TestCase):
    def app(self, db=None, **kw):
        self.db = db or FakeDb()
        return ReviewApp(self.db, port=8765, token="T", **kw)

    def post(self, app, path, fields, headers=HOST):
        return app.handle("POST", path, headers, urlencode(fields, doseq=True).encode())

    def full_review(self, **over):
        f = {"token": "T", "reviewer": "Reviewer A", "decision": "verified", "languages": ["en", "fr"],
             "categories": ["DEI-03"], "sources": "https://example.org/x\n", "notes": "Checked"}
        f.update({t: "yes" for t in rv.TESTS})
        f.update(over)
        return f

    def test_pages_escape_what_the_database_returns(self):
        status, _, body = self.app().handle("GET", "/", HOST)
        self.assertEqual(status, 200)
        self.assertIn(b"Act &lt;b&gt;", body)
        status, _, body = self.app().handle("GET", "/item/7", HOST)
        self.assertNotIn(b"<script>alert", body)
        self.assertIn(b"https://example.org/x?a=1&amp;b=2", body)

    def test_nothing_is_prefilled(self):
        _, _, body = self.app().handle("GET", "/item/7", HOST)
        self.assertNotIn(b"\" checked", body); self.assertNotIn(b"required checked", body)
        self.assertNotIn(b" selected>", body)

    def test_other_hosts_are_refused(self):
        status, _, _ = self.app().handle("GET", "/", {"Host": "evil.example:8765"})
        self.assertEqual(status, 421)

    def test_posts_need_the_page_token_and_a_local_origin(self):
        app = self.app()
        self.assertEqual(self.post(app, "/item/7/record", self.full_review(token="wrong"))[0], 403)
        self.assertEqual(self.post(app, "/item/7/record", self.full_review(), {**HOST, "Origin": "https://evil.example"})[0], 403)
        self.assertFalse([s for s in self.db.sql if "record_review" in s])

    def test_a_complete_review_goes_to_the_database_function(self):
        app = self.app()
        status, headers, _ = self.post(app, "/item/7/record", self.full_review())
        self.assertEqual((status, headers["Location"].split("?")[0]), (303, "/item/7"))
        sql = next(s for s in self.db.sql if "record_review" in s)
        self.assertIn("'Reviewer A'", sql)
        self.assertIn("ARRAY['en','fr']", sql)

    def test_missing_test_answer_is_refused_and_the_form_keeps_what_was_typed(self):
        f = self.full_review(notes="My notes"); del f["source_traceability"]
        status, _, body = self.post(self.app(), "/item/7/record", f)
        self.assertEqual(status, 422)
        self.assertIn(b"Source traceability", body)
        self.assertIn(b"My notes", body)

    def test_database_refusals_are_shown(self):
        status, _, body = self.post(self.app(FakeDb(fail="verified needs at least one source")), "/item/7/record", self.full_review())
        self.assertEqual(status, 422)
        self.assertIn(b"verified needs at least one source", body)

    def test_defer_and_locked_reviewer(self):
        app = self.app(locked_reviewer="Reviewer B")
        status, _, _ = self.post(app, "/item/7/defer", {"token": "T", "reviewer": "Someone Else", "reason": "Waiting for partners"})
        self.assertEqual(status, 303)
        self.assertIn("'Reviewer B'", self.db.sql[-1])
        self.assertNotIn("Someone Else", self.db.sql[-1])


if __name__ == "__main__":
    unittest.main()
