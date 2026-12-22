"""A review screen in the browser, for reviewers who would rather not use a terminal (ADR-014).

It is a thin page over the same database functions the `review` command uses: every rule
(registered reviewer, five tests, a domain and a source to verify, notes to reject, a reason to
defer) is enforced by Postgres, not here. The page never pre-fills an answer.

It listens on 127.0.0.1 only and is meant for one person on their own machine, like the terminal
command: whoever can open it can record reviews under any registered name, unless it was started
with --as NAME. It refuses requests whose Host is not this machine (DNS rebinding) and form
posts without the token printed into its own pages (cross-site requests).
"""
from __future__ import annotations

import html
import json
import secrets
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, quote, urlsplit

from . import review as rv

DECISIONS = [("verified", "Verified: the record is right and belongs in the collection"),
             ("needs_correction", "Needs correction: it belongs, but something in it is wrong"),
             ("rejected", "Rejected: it does not belong")]
STATUS_WORDS = {"open": "Open", "needs_source": "Waiting for a source", "deferred": "Deferred", "done": "Done"}

CSS = """
:root { color-scheme: light dark; --fg:#1b1b1b; --bg:#fff; --muted:#555; --line:#ccc; --accent:#0b5cad; --bad:#a4000f; --ok:#1d6b2f; }
@media (prefers-color-scheme: dark) { :root { --fg:#eee; --bg:#141414; --muted:#b5b5b5; --line:#444; --accent:#7ab7ff; --bad:#ff8a8a; --ok:#7fd48f; } }
* { box-sizing: border-box; }
body { font: 17px/1.5 system-ui, sans-serif; color: var(--fg); background: var(--bg); margin: 0; }
main { max-width: 52rem; margin: 0 auto; padding: 1.5rem 1rem 4rem; }
a { color: var(--accent); } a:focus, button:focus, input:focus, textarea:focus, select:focus { outline: 3px solid var(--accent); outline-offset: 2px; }
.skip { position: absolute; left: -999px; } .skip:focus { left: 1rem; top: 1rem; background: var(--bg); padding: .5rem; }
h1 { font-size: 1.6rem; margin: .2rem 0 1rem; } h2 { font-size: 1.25rem; margin-top: 2rem; border-top: 1px solid var(--line); padding-top: 1rem; }
.muted { color: var(--muted); } .notice { border-left: 4px solid var(--ok); padding: .5rem 1rem; }
.error { border-left: 4px solid var(--bad); padding: .5rem 1rem; }
table { border-collapse: collapse; width: 100%; } th, td { text-align: left; padding: .45rem .5rem; border-bottom: 1px solid var(--line); vertical-align: top; }
fieldset { border: 1px solid var(--line); margin: 1rem 0; padding: .75rem 1rem; } legend { font-weight: 600; padding: 0 .3rem; }
label { display: block; margin: .25rem 0; } .row label { display: inline-block; margin-right: 1.25rem; }
input[type=text], textarea, select { width: 100%; font: inherit; padding: .4rem; border: 1px solid var(--line); background: var(--bg); color: var(--fg); }
textarea { min-height: 5rem; } button { font: inherit; padding: .5rem 1.1rem; cursor: pointer; }
.hint { font-size: .92rem; color: var(--muted); margin: .1rem 0 .4rem; }
.doc { border: 1px solid var(--line); padding: .75rem 1rem; margin: 1rem 0; } .doc ul { margin: .3rem 0; padding-left: 1.2rem; }
.test { display: grid; grid-template-columns: 1fr auto; gap: .2rem 1rem; align-items: center; border-bottom: 1px solid var(--line); padding: .3rem 0; }
"""


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def page(title: str, body: str, *, lang: str = "en") -> bytes:
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{esc(title)} · SSFA review</title><style>{CSS}</style></head><body>"
            f'<a class="skip" href="#main">Skip to content</a><main id="main">{body}</main></body></html>').encode("utf-8")


class ReviewApp:
    """Request handling without sockets, so it can be tested with a fake database."""

    def __init__(self, run: Callable[[str], str], *, port: int, locked_reviewer: str | None = None,
                 token: str | None = None):
        self.run = run
        self.port = port
        self.locked_reviewer = locked_reviewer
        self.token = token or secrets.token_urlsafe(24)
        self.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    # -- data ---------------------------------------------------------------
    def query(self, sql: str):
        return json.loads(self.run(sql) or "null")

    def reviewers(self) -> list[str]:
        if self.locked_reviewer:
            return [self.locked_reviewer]
        return self.query("SELECT COALESCE(jsonb_agg(name ORDER BY name), '[]') FROM research.reviewers WHERE active;") or []

    # -- entry point --------------------------------------------------------
    def handle(self, method: str, target: str, headers: dict, body: bytes = b"") -> tuple[int, dict, bytes]:
        h = {k.lower(): v for k, v in headers.items()}
        if h.get("host") not in self.allowed_hosts:
            return self._plain(HTTPStatus.MISDIRECTED_REQUEST, "This review screen answers only on this computer.")
        path = urlsplit(target).path
        query = parse_qs(urlsplit(target).query)
        try:
            if method == "GET" and path == "/":
                return self._ok(self.queue_page(show_all="all" in query, message=query.get("msg", [""])[0]))
            if method == "GET" and path.startswith("/item/") and path.count("/") == 2:
                return self._ok(self.item_page(int(path.split("/")[2]), message=query.get("msg", [""])[0]))
            if method == "POST" and path.startswith("/item/") and path.count("/") == 3:
                _, _, item, action = path.split("/")
                origin = h.get("origin")
                if origin and urlsplit(origin).netloc not in self.allowed_hosts:
                    return self._plain(HTTPStatus.FORBIDDEN, "Form posted from another site; nothing was recorded.")
                form = {k: v for k, v in parse_qs(body.decode("utf-8"), keep_blank_values=True).items()}
                if not secrets.compare_digest(form.get("token", [""])[0], self.token):
                    return self._plain(HTTPStatus.FORBIDDEN, "This form is out of date or came from elsewhere; reload the page.")
                return self.post(int(item), action, form)
        except ValueError:
            pass
        return self._plain(HTTPStatus.NOT_FOUND, "Not found.")

    def post(self, item: int, action: str, form: dict) -> tuple[int, dict, bytes]:
        one = lambda k: (form.get(k, [""])[0] or "").strip()
        reviewer = self.locked_reviewer or one("reviewer")
        try:
            if action == "record":
                tests = {}
                for t in rv.TESTS:
                    if one(t) not in ("yes", "no"):
                        raise rv.ReviewError(f"answer every inclusion test (missing: {rv.TEST_LABELS[t]})")
                    tests[t] = one(t) == "yes"
                interp = None
                if one("function") or one("effects") or one("rationale"):
                    interp = {"document_function": one("function"),
                              "historical_effects": [e.strip() for e in one("effects").split(",") if e.strip()],
                              "rationale": one("rationale")}
                sql = rv.record_sql(item, reviewer, one("decision"), form.get("languages", []), tests,
                                    form.get("categories", []),
                                    [s.strip() for s in one("sources").splitlines() if s.strip()],
                                    one("notes") or None, interp)
                self.run(sql)
                msg = f"Review recorded for item {item} by {reviewer}."
            elif action in ("defer", "reopen"):
                msg = self.run(rv.item_action_sql(action, item, reviewer, one("reason")))
            else:
                return self._plain(HTTPStatus.NOT_FOUND, "Not found.")
        except rv.ReviewError as exc:
            # Show the form again with what was typed, and the database's reason.
            return self._ok(self.item_page(item, error=str(exc), form=form), status=HTTPStatus.UNPROCESSABLE_ENTITY)
        return HTTPStatus.SEE_OTHER, {"Location": f"/item/{item}?msg={quote(msg)}"}, b""

    # -- pages --------------------------------------------------------------
    def queue_page(self, show_all: bool = False, message: str = "") -> bytes:
        rows = self.query(rv.queue_sql(show_all)) or []
        out = ["<h1>Review queue</h1>"]
        if message:
            out.append(f'<p class="notice" role="status">{esc(message)}</p>')
        out.append('<p class="muted">Pick an item, check the record against its sources yourself, then record what you found. '
                   "Nothing here is filled in for you.</p>")
        out.append(f'<p><a href="/{"" if show_all else "?all=1"}">{"Hide done items" if show_all else "Show done items too"}</a></p>')
        if not rows:
            out.append("<p>Nothing waiting.</p>")
        else:
            out.append('<table><caption class="muted" style="text-align:left">Items by status, then priority</caption>'
                       '<thead><tr><th scope="col">Item</th><th scope="col">Priority</th><th scope="col">Subject</th>'
                       '<th scope="col">Status</th></tr></thead><tbody>')
            for r in rows:
                extra = ""
                if r.get("deferred_reason"):
                    extra = f'<div class="hint">Deferred by {esc(r["deferred_by"])}: {esc(r["deferred_reason"])}</div>'
                elif r.get("documents"):
                    extra = f'<div class="hint">{esc(r["documents"])}</div>'
                out.append(f'<tr><td><a href="/item/{int(r["id"])}">{int(r["id"])}</a></td><td>{esc(r["priority"])}</td>'
                           f'<td><a href="/item/{int(r["id"])}">{esc(r["subject"])}</a>{extra}</td>'
                           f'<td>{esc(STATUS_WORDS.get(r["status"], r["status"]))}</td></tr>')
            out.append("</tbody></table>")
        return page("Review queue", "".join(out))

    def item_page(self, item: int, *, message: str = "", error: str = "", form: dict | None = None) -> bytes:
        p = self.query(rv.show_sql(item)) or {}
        it = p.get("item")
        if not it:
            return page("Not found", '<p><a href="/">← Queue</a></p><h1>No such review item</h1>')
        form = form or {}
        val = lambda k: (form.get(k, [""])[0] or "")
        out = ['<p><a href="/">← Queue</a></p>', f"<h1>Item {int(it['id'])}: {esc(it['subject'])}</h1>",
               f'<p class="muted">{esc(it["queue"])} · priority {esc(it["priority"])} · '
               f'{esc(STATUS_WORDS.get(it["status"], it["status"]))}</p>']
        if message:
            out.append(f'<p class="notice" role="status">{esc(message)}</p>')
        if error:
            out.append(f'<div class="error" role="alert" tabindex="-1" id="error"><strong>Not recorded.</strong> {esc(error)}</div>')
        if it.get("deferred_reason"):
            out.append(f'<p class="notice">Deferred by {esc(it.get("deferred_by"))}: {esc(it["deferred_reason"])}</p>')
        if it.get("guidance"):
            out.append(f"<p><strong>Research notes:</strong> {esc(it['guidance'])}</p>")
        if it.get("mapping_note"):
            out.append(f"<p><strong>Why this record was proposed (check it):</strong> {esc(it['mapping_note'])}</p>")
        docs = p.get("documents") or []
        if it["status"] == "needs_source" or not docs:
            out.append("<p>No document yet. This subject needs a source before it can be reviewed.</p>")
        for d in docs:
            out.append(self._doc_html(d))
        if docs and it["status"] in ("open", "done"):
            out.append(self._record_form(item, docs, p.get("taxonomy") or [], val, form))
        out.append(self._item_action_form(item, it["status"], val))
        return page(f"Item {item}", "".join(out))

    def _doc_html(self, d: dict) -> str:
        lang = "fr" if d["language"] == "fr" else "en"
        li = []
        for s in d.get("sources") or []:
            li.append(f'<li>Source to check: <a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["url"])}</a> '
                      f'<span class="muted">({esc(s["source"])}, retrieved {esc(s["retrieved"])})</span></li>')
        if d.get("in_force_today"):
            v = d["in_force_today"]
            li.append(f"<li>Text in force today: version {esc(v['version'])} of {esc(d['versions'])}, from {esc(v['from'])}"
                      + (" (on or before)" if v.get("precision") == "on_or_before" else "") + "</li>")
        for e in d.get("events") or []:
            li.append(f"<li>{esc(e['date'])}: {esc(e['type'].replace('_', ' '))}"
                      + (f" ({esc(e['chamber'])})" if e.get("chamber") else "") + "</li>")
        for l in d.get("bill_changed") or []:
            li.append(f"<li>This bill {esc(l['link'])} {esc(l['act'])} ({esc(l['citation'])})</li>")
        c = d.get("changed_by_bills") or {}
        if c.get("enacted_by") or c.get("amending_bills"):
            li.append(f"<li>Bills since 1994: enacted by {esc(c.get('enacted_by') or '— (before 1994)')}; "
                      f"amended by {esc(c.get('amending_bills'))}</li>")
        if d.get("categories"):
            li.append("<li>Domains: " + esc(", ".join(d["categories"])) + "</li>")
        for x in d.get("interpretations") or []:
            li.append(f"<li>Interpretation ({esc(x['reviewer'])}): {esc(x['function'])} → {esc(', '.join(x['effects']))}. "
                      f"{esc(x['rationale'])}</li>")
        for r in d.get("reviews") or []:
            li.append(f"<li>Review {esc(r['at'])} by {esc(r['reviewer'])}: {esc(r['decision'])}"
                      + (f" — {esc(r['notes'])}" if r.get("notes") else "") + "</li>")
        verified = f" (verified by {esc(d['verified_by'])})" if d.get("verified_by") else ""
        return (f'<section class="doc" aria-labelledby="doc-{lang}"><h2 id="doc-{lang}" lang="{lang}" style="border:0;margin:0;padding:0">'
                f"[{esc(d['language'].upper())}] {esc(d['title'])}</h2>"
                f'<p class="muted">{esc(d["canonical"])} · {esc(d["type"])} · status {esc(d["status"])}{verified}</p>'
                f"<ul>{''.join(li)}</ul></section>")

    def _reviewer_field(self, form_id: str, val) -> str:
        names = self.reviewers()
        if self.locked_reviewer:
            return f'<p>Recording as <strong>{esc(self.locked_reviewer)}</strong>.</p>'
        if not names:
            return '<p class="error">No registered reviewers yet. Register with <code>make review ARGS="add-reviewer ..."</code>.</p>'
        opts = "".join(f'<option{" selected" if val("reviewer") == n else ""}>{esc(n)}</option>' for n in names)
        return (f'<label for="{form_id}-reviewer">Your name (registered reviewer)</label>'
                f'<select id="{form_id}-reviewer" name="reviewer" required><option value="">Choose…</option>{opts}</select>')

    def _record_form(self, item: int, docs: list, taxonomy: list, val, form: dict) -> str:
        checked = lambda k, v: " checked" if v in form.get(k, []) else ""
        langs = "".join(f'<label><input type="checkbox" name="languages" value="{esc(d["language"])}"'
                        f'{checked("languages", d["language"])}> {esc(d["language"].upper())}: {esc(d["title"])}</label>'
                        for d in docs)
        decisions = "".join(f'<label><input type="radio" name="decision" value="{v}" required{checked("decision", v)}> {esc(t)}</label>'
                            for v, t in DECISIONS)
        tests = "".join(
            f'<fieldset class="test"><legend>{n}. {esc(rv.TEST_LABELS[t])}</legend><div class="row">'
            f'<label><input type="radio" name="{t}" value="yes" required{checked(t, "yes")}> Passes</label>'
            f'<label><input type="radio" name="{t}" value="no"{checked(t, "no")}> Does not pass</label></div></fieldset>'
            for n, t in enumerate(rv.TESTS, 1))
        cats = "".join(f'<label><input type="checkbox" name="categories" value="{esc(c["code"])}"{checked("categories", c["code"])}> '
                       f'{esc(c["code"])} {esc(c["name"])}</label>' for c in taxonomy)
        return f"""
<h2 id="record">Record your review</h2>
<form method="post" action="/item/{int(item)}/record" aria-describedby="record-rules">
<input type="hidden" name="token" value="{esc(self.token)}">
<p id="record-rules" class="hint">The database checks the rules: to verify, every test must pass and you need at least one domain
and one source you checked. Rejecting or asking for a correction needs notes.</p>
{self._reviewer_field("rec", val)}
<fieldset><legend>Languages you checked</legend>{langs}</fieldset>
<fieldset><legend>Decision</legend>{decisions}</fieldset>
<fieldset><legend>Inclusion tests</legend>{tests}</fieldset>
<fieldset><legend>Domains</legend>{cats}</fieldset>
<label for="rec-sources">Sources you checked, one web address per line</label>
<textarea id="rec-sources" name="sources">{esc(val("sources"))}</textarea>
<label for="rec-notes">Notes: what you checked, and anything wrong</label>
<textarea id="rec-notes" name="notes">{esc(val("notes"))}</textarea>
<details{" open" if val("function") or val("effects") or val("rationale") else ""}><summary>Add an impact interpretation (optional)</summary>
<label for="rec-function">What the document did (function)</label><input type="text" id="rec-function" name="function" value="{esc(val("function"))}">
<label for="rec-effects">Historical effects, separated by commas</label><input type="text" id="rec-effects" name="effects" value="{esc(val("effects"))}">
<label for="rec-rationale">Your reasoning</label><textarea id="rec-rationale" name="rationale">{esc(val("rationale"))}</textarea>
</details>
<p><button type="submit">Record review</button></p>
</form>"""

    def _item_action_form(self, item: int, status: str, val) -> str:
        if status in ("open", "needs_source"):
            action, heading, button, hint = ("defer", "Defer this item", "Defer",
                                             "Takes it out of the open queue until someone reopens it. Say why.")
        elif status == "deferred":
            action, heading, button, hint = "reopen", "Reopen this item", "Reopen", "Puts it back in the queue. Say why."
        else:
            return ""
        return f"""
<h2>{heading}</h2>
<form method="post" action="/item/{int(item)}/{action}">
<input type="hidden" name="token" value="{esc(self.token)}">
<p class="hint">{hint}</p>
{self._reviewer_field(action, val)}
<label for="{action}-reason">Reason</label>
<textarea id="{action}-reason" name="reason" required>{esc(val("reason"))}</textarea>
<p><button type="submit">{button}</button></p>
</form>"""

    # -- responses ----------------------------------------------------------
    @staticmethod
    def _ok(body: bytes, status: int = HTTPStatus.OK) -> tuple[int, dict, bytes]:
        return status, {"Content-Type": "text/html; charset=utf-8"}, body

    @staticmethod
    def _plain(status: int, text: str) -> tuple[int, dict, bytes]:
        return status, {"Content-Type": "text/plain; charset=utf-8"}, text.encode("utf-8")


def serve(port: int = 8765, psql: str | None = None, locked_reviewer: str | None = None) -> None:
    psql = psql or rv.default_psql()
    app = ReviewApp(lambda sql: rv.run_sql(sql, psql), port=port, locked_reviewer=locked_reviewer)

    class Handler(BaseHTTPRequestHandler):
        def _respond(self, method: str):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(length, 1_000_000)) if length else b""
            status, headers, payload = app.handle(method, self.path, dict(self.headers), body)
            self.send_response(status)
            for k, v in {**headers, "Content-Length": str(len(payload)), "Cache-Control": "no-store",
                         "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                         "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            self._respond("GET")

        def do_POST(self):
            self._respond("POST")

        def log_message(self, fmt, *args):   # keep form contents out of the log
            print(f"{self.command} {urlsplit(self.path).path} {args[1] if len(args) > 1 else ''}")

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Review screen at http://127.0.0.1:{port}/  (this computer only; Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
