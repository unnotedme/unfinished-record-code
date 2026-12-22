"""Check a built site: internal links resolve, every page has a language, a title and one h1,
images and charts are labelled, and no LEGISinfo content slipped into a public build."""
from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.h1 = 0
        self.title = ""
        self._in_title = False
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.unlabelled_svg = 0
        self.no_alt = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self._in_title = True
        if "id" in a:
            self.ids.add(a["id"])
        if tag in ("a", "link") and a.get("href"):
            self.links.append(a["href"])
        if tag == "img":
            if a.get("src"):
                self.links.append(a["src"])
            if not (a.get("alt") or "").strip():
                self.no_alt += 1
        if tag == "script" and a.get("src"):
            self.links.append(a["src"])
        if tag == "svg" and not (a.get("aria-label") or a.get("aria-hidden") == "true"):
            self.unlabelled_svg += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def check(site: Path, base: str = "/", public: bool = True) -> list[str]:
    problems = []
    pages = sorted(site.rglob("*.html"))
    parsed = {}
    for p in pages:
        text = p.read_text(encoding="utf-8")
        page = _Page()
        page.feed(text)
        parsed[p] = page
        rel = p.relative_to(site)
        if page.lang not in ("en", "fr"):
            problems.append(f"{rel}: no lang")
        if not page.title.strip():
            problems.append(f"{rel}: no title")
        if page.h1 != 1:
            problems.append(f"{rel}: {page.h1} h1")
        if page.no_alt:
            problems.append(f"{rel}: image without a description")
        if page.unlabelled_svg:
            problems.append(f"{rel}: chart without a text alternative")
        if public and 'data-source="legisinfo"' in text:
            problems.append(f"{rel}: LEGISinfo content in a public build")
    for p, page in parsed.items():
        for href in page.links:
            u = urlsplit(href)
            if u.scheme or u.netloc or href.startswith("mailto:"):
                continue
            if not u.path:
                if u.fragment and u.fragment not in page.ids:
                    problems.append(f"{p.relative_to(site)}: missing anchor #{u.fragment}")
                continue
            path = u.path[len(base):] if u.path.startswith(base) else u.path.lstrip("/")
            target = site / path
            if path.endswith("/") or path == "":
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{p.relative_to(site)}: broken link {href}")
            elif u.fragment and target in parsed and u.fragment not in parsed[target].ids:
                problems.append(f"{p.relative_to(site)}: missing anchor {href}")
    return problems


if __name__ == "__main__":
    site = Path(sys.argv[1] if len(sys.argv) > 1 else ".data/site")
    found = check(site, sys.argv[2] if len(sys.argv) > 2 else "/")
    print(f"{len(list(site.rglob('*.html')))} pages, {len(found)} problems")
    for line in found[:40]:
        print(" ", line)
    sys.exit(1 if found else 0)
