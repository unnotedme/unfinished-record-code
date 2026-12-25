"""Build the static website from the database and the stored originals.

    PYTHONPATH=apps/web python3 -m ssfa_site --out .data/site [--data .data] [--base /] [--with-legisinfo] [--indexable]

Every page exists in English (/en/) and French (/fr/). Pages are plain HTML and work without JavaScript;
one small script adds filtering to the long lists. The build is noindex unless --indexable, so a preview
cannot end up in search results by accident.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from urllib.parse import quote

from . import compare as cmp
from .history import DIR as HISTORY_DIR
from .strings import ABOUT, METHODS, NAV_GROUPS, NAV_PARENT, REPORT, SECTIONS, SOURCE_NAMES_FR, T
from .text import ClmlRenderer, JusticeRenderer, anchor

LANGS = ("en", "fr")
RULER_START = 1867
TEXT = {"en": "text", "fr": "texte"}
CHANGES = {"en": "changes", "fr": "modifications"}
# records entered one by one, with a summary and suggested categories in their entry (research/curated/records.json)
CURATED_TYPES = ("court_decision", "tribunal_decision", "historical_policy", "international_convention")


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def sort_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().lstrip("«“\"'( ")


def fmt_date(d, lang: str) -> str:
    if not d:
        return ""
    y, m, dd = (int(x) for x in str(d)[:10].split("-"))
    months = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                     "October", "November", "December"],
              "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                     "octobre", "novembre", "décembre"]}[lang]
    if lang == "fr":
        return f"{'1er' if dd == 1 else dd} {months[m - 1]} {y}"
    return f"{months[m - 1]} {dd}, {y}"


def jpeg_size(path: Path) -> tuple[int, int]:
    """Width and height from a JPEG's frame header."""
    data = path.read_bytes()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    raise ValueError(f"{path.name}: not a JPEG")


def num(n: int, lang: str) -> str:
    s = f"{n:,}"
    return s.replace(",", "\u00a0") if lang == "fr" else s


class Site:
    def __init__(self, data: dict, *, data_root: Path, out: Path, base: str = "/", with_legisinfo: bool = False,
                 indexable: bool = False, text: bool = True, today: date | None = None,
                 site_url: str | None = None, issues_repo: str | None = None,
                 categories: dict[str, list[str]] | None = None, taxonomy: dict[str, dict[str, str]] | None = None,
                 no_inherit: set[str] | None = None, images: list[dict] | None = None, images_dir: Path | None = None,
                 profiles: dict[str, dict] | None = None, coverage: dict | None = None):
        self.coverage = coverage or {}
        self.profiles = profiles or {}
        self._facts: dict[tuple[str, str], dict] = {}
        self.images = images or []
        self.images_dir = images_dir or HISTORY_DIR / "images"
        self.data_root = data_root
        self.out = out
        self.base = "/" + base.strip("/") + "/" if base.strip("/") else "/"
        self.with_legisinfo = with_legisinfo
        self.indexable = indexable
        self.site_url = site_url.rstrip("/") + "/" if site_url else None
        self.issues_repo = issues_repo
        self.text = text
        self.today = today or date.today()
        self.groups: dict[str, dict[str, dict]] = defaultdict(dict)
        for d in data["documents"]:
            self.groups[d["canonical"]][d["lang"]] = d
        self.bills = data.get("bills") or {}
        self.sources = data.get("sources") or []
        self.source_names = {s["id"]: s["name"] for s in self.sources}
        self.source_urls = {s["id"]: s["url"] for s in self.sources if str(s.get("url") or "").startswith("https://")}
        self.written = 0
        self.problems: list[str] = []
        self.taxonomy = taxonomy or {}
        self.cats, self.cats_inherited = self.resolve_categories(categories or {}, no_inherit or set())
        # curated entries name related records; show each link on both pages
        self.related: dict[str, set[str]] = defaultdict(set)
        for canonical, g in self.groups.items():
            for other in (next(iter(g.values())).get("meta") or {}).get("related") or []:
                if other in self.groups and other != canonical:
                    self.related[canonical].add(other)
                    self.related[other].add(canonical)

    def resolve_categories(self, approved: dict[str, list[str]], no_inherit: set[str]) -> tuple[dict[str, list[str]], set[str]]:
        """Approved categories by law; regulations take those of the Acts they are made under."""
        cats = {c: codes for c, codes in approved.items() if c in self.groups and codes}
        for canonical, g in self.groups.items():
            d = next(iter(g.values()))
            entered = (d.get("meta") or {}).get("categories")
            if d["type"] in CURATED_TYPES and entered and canonical not in cats:
                cats[canonical] = [c for c in entered if not self.taxonomy or c in self.taxonomy]
        inherited = set()
        for canonical, g in self.groups.items():
            d = next(iter(g.values()))
            if d["type"] != "regulation" or canonical in cats:
                continue
            codes = []
            for doc in g.values():
                for a in doc.get("enabling") or []:
                    if a["canonical"] in no_inherit:
                        continue
                    codes += [c for c in cats.get(a["canonical"], []) if c not in codes]
            if codes:
                cats[canonical] = sorted(codes)
                inherited.add(canonical)
        return cats, inherited

    @staticmethod
    def cat_class(code: str) -> str:
        return "cat-" + code.rsplit("-", 1)[-1]

    def category_members(self) -> dict[str, list[str]]:
        members: dict[str, list[str]] = {c: [] for c in self.taxonomy}
        for canonical, codes in self.cats.items():
            for c in codes:
                members.setdefault(c, []).append(canonical)
        return members

    def category_grid(self, lang: str) -> str:
        """The categories as coloured tiles: name, counts, and a bar for the share of all categorized laws."""
        t = T[lang]
        members = self.category_members()
        kind = lambda c: next(iter(self.groups[c].values()))["type"]
        top = max((len(v) for v in members.values()), default=0) or 1
        items = []
        for code, names in self.taxonomy.items():
            laws = members.get(code) or []
            if not laws:
                continue
            acts = sum(kind(c) == "act" for c in laws)
            regs = sum(kind(c) == "regulation" for c in laws)
            words = t["count_words"]
            plural = (lambda n: n != 1) if lang == "en" else (lambda n: n > 1)
            count = t["categories_count"].format(acts=num(acts, lang), regs=num(regs, lang),
                                                 acts_w=words["act"][plural(acts)], regs_w=words["reg"][plural(regs)])
            items.append(f'<li class="{self.cat_class(code)}"><a href="{self.url(lang, "categories", code.lower())}">{esc(names[lang])}</a>'
                         f'<span class="n">{esc(count)}</span>'
                         f'<span class="cat-share" aria-hidden="true"><span style="width:{100 * len(laws) / top:.1f}%"></span></span></li>')
        return f'<ul class="cat-grid">{"".join(items)}</ul>' if items else ""

    def category_links(self, canonical: str, lang: str) -> str:
        codes = self.cats.get(canonical) or []
        links = ", ".join(f'<a class="cat-chip {self.cat_class(c)}" href="{self.url(lang, "categories", c.lower())}">{esc(self.taxonomy[c][lang])}</a>'
                          for c in codes if c in self.taxonomy)
        if links and canonical in self.cats_inherited:
            links += f' <span class="quiet">{esc(T[lang]["from_act"])}</span>'
        return links

    # -- addresses ----------------------------------------------------------
    def url(self, lang: str, section: str | None = None, slug: str | None = None, sub: str | None = None) -> str:
        parts = [lang] + ([SECTIONS[section][lang]] if section else []) + ([slug] if slug else []) + ([sub] if sub else [])
        return self.base + "/".join(parts) + "/"

    @staticmethod
    def section_of(doc_type: str) -> str:
        return {"act": "acts", "regulation": "regulations", "historical_policy": "historical"}.get(doc_type, "constitution")

    @staticmethod
    def slug(canonical: str, doc_type: str) -> str:
        if doc_type in ("act", "regulation"):
            return canonical.rsplit("/", 1)[-1]
        if doc_type == "historical_policy":     # CA/historical/1923/chinese-immigration-act -> 1923-chinese-immigration-act
            return canonical.split("/", 2)[-1].replace("/", "-")
        return canonical.split("/", 1)[-1].replace("/", "-")

    @staticmethod
    def canonical_year(canonical: str) -> int | None:
        m = re.search(r"/(1[89]\d\d|20\d\d)(/|$)", canonical)
        return int(m.group(1)) if m else None

    def doc_url(self, canonical: str, lang: str, sub: str | None = None) -> str:
        g = self.groups.get(canonical)
        if not g:
            return ""
        d = next(iter(g.values()))
        return self.url(lang, self.section_of(d["type"]), self.slug(canonical, d["type"]), sub)

    def pick(self, canonical: str, lang: str) -> tuple[dict, bool]:
        """The record in this language, or the other one with fallback=True."""
        g = self.groups[canonical]
        if lang in g:
            return g[lang], False
        return next(iter(g.values())), True

    # -- page frame ---------------------------------------------------------
    def nav_available(self, key: str) -> bool:
        if key in ("coverage", "jurisdictions", "municipal", "comparison", "federal", "data"):
            return bool(self.coverage) or key in ("federal", "data")
        if key == "report":
            return bool(self.issues_repo)
        return True

    def nav_html(self, lang: str, section: str | None, in_record: bool, home: bool) -> tuple[str, str]:
        """The five groups as the main bar, and the pages of the current group as a second row."""
        t = T[lang]
        top, sub = [], ""
        under = NAV_PARENT.get(section)
        if under:
            section, in_record = under, True
        for group, landing, children in NAV_GROUPS:
            if not self.nav_available(landing):
                continue
            here = not home and (section == landing or section in children)
            current = ' aria-current="page"' if section == landing and not in_record else (' aria-current="true"' if here else "")
            top.append(f'<li><a href="{self.url(lang, landing)}"{current}>{esc(t["groups"][group])}</a></li>')
            kids = [k for k in children if self.nav_available(k)]
            if here and len(kids) > 1:
                links = "".join(f'<li><a href="{self.url(lang, k)}"{(" aria-current=\"true\"" if in_record else " aria-current=\"page\"") if k == section else ""}>{esc(t["nav"][k])}</a></li>'
                                for k in kids)
                sub = f'<nav class="subnav" aria-label="{esc(t["subnav_label"])}: {esc(t["groups"][group])}"><ul>{links}</ul></nav>'
        return "".join(top), sub

    def page(self, lang: str, title: str, body: str, *, alt: str, section: str | None = None,
             crumbs: list[tuple[str, str]] | None = None, scripts: bool | str = False, home: bool = False) -> str:
        t = T[lang]
        other = t["other_lang_code"]
        nav, sub = self.nav_html(lang, section, bool(crumbs), home)
        crumb_html = ""
        if crumbs:
            items = [f'<li><a href="{self.url(lang)}">{esc(t["home"])}</a></li>']
            items += [f'<li><a href="{esc(h)}">{esc(n)}</a></li>' for n, h in crumbs]
            crumb_html = f'<nav class="crumbs" aria-label="{"Fil d’Ariane" if lang == "fr" else "Breadcrumb"}"><ol>{"".join(items)}</ol></nav>'
        robots = "" if self.indexable else '<meta name="robots" content="noindex, nofollow">'
        preview = f'<p class="preview" role="note" data-source="legisinfo">{esc(t["preview"])}</p>' if self.with_legisinfo else ""
        full_title = t["site"] if home else f"{title} · {t['site']}"
        script = (f'<script src="{self.base}assets/{scripts if isinstance(scripts, str) else "filter.js"}" defer></script>'
                  if scripts else "")
        return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{robots}
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(t["meta_description"])}">
<meta property="og:site_name" content="{esc(t["site"])}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(t["meta_description"])}">
<meta property="og:type" content="website">
<meta property="og:locale" content="{"fr_CA" if lang == "fr" else "en_CA"}">
<link rel="icon" href="{self.base}assets/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="{self.base}assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{self.base}assets/apple-touch-icon.png">
<link rel="stylesheet" href="{self.base}assets/site.css">
<link rel="alternate" hreflang="{other}" href="{esc(alt)}">
<link rel="alternate" type="application/atom+xml" title="{esc(t["feed_title"])} · {esc(t["site"])}" href="{self.base}{lang}/feed.xml">
{script}
</head>
<body>
<a class="skip" href="#main">{esc(t["skip"])}</a>
{preview}
<header class="masthead">
  <div class="bar">
    <a class="wordmark" href="{self.url(lang)}">{esc(t["site"])}</a>
    <a class="lang" href="{esc(alt)}" lang="{other}" hreflang="{other}">{esc(t["other_lang"])}</a>
  </div>
  <nav class="primary" aria-label="{esc(t["nav_label"])}"><ul>{nav}</ul></nav>
  {sub}
</header>
{crumb_html}
<main id="main" tabindex="-1">
{body}
</main>
<footer class="foot">
  <p class="foot-name">{esc(t["footer_name"])}</p>
  <p>{esc(t["footer_official"])}</p>
  <p>{esc(t["footer_ogl"])}</p>
  <p>{esc(t["footer_licence"])} <a href="{self.url(lang, "about")}">{esc(t["nav"]["about"])}</a></p>
  {f'<p><a href="{self.url(lang, "report")}">{esc(t["report_link"])}</a></p>' if self.issues_repo else ""}
</footer>
</body>
</html>
"""

    def absolute(self, url: str) -> str:
        return (self.site_url + url[len(self.base):]) if self.site_url else url

    def report_form(self, page_url: str | None = None, record: str | None = None, title: str | None = None) -> str:
        """GitHub issue form, with the page and record filled in."""
        params = ["template=report-error.yml"]
        if title:
            params.append("title=" + quote(f"Error: {title}"[:120]))
        if page_url:
            params.append("page=" + quote(self.absolute(page_url), safe=""))
        if record:
            params.append("record=" + quote(record, safe=""))
        return f"https://github.com/{self.issues_repo}/issues/new?" + "&".join(params)

    def report_line(self, lang: str, page_url: str, record: str, title: str) -> str:
        if not self.issues_repo:
            return ""
        return (f'<p class="report"><a href="{esc(self.report_form(page_url, record, title))}">{esc(T[lang]["report_this"])}</a></p>')

    def write(self, url: str, content: str) -> None:
        rel = url[len(self.base):]
        path = self.out / rel / "index.html" if rel else self.out / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self.written += 1

    # -- shared pieces ------------------------------------------------------
    # estimates for placing ruler labels: .85rem sans text, about 7.5px a character (rounded up), and the
    # narrowest content width at which labels sit beside the ruler (the 40rem breakpoint less page margins)
    LABEL_CHAR_PX, LABEL_GAP_PX, LABEL_MIN_WIDTH_PX = 8, 14, 600

    def ruler(self, marks: list[tuple[float, int]], lang: str, label: str, *, highlights: list[tuple[float, str]] = (),
              start: int = RULER_START) -> str:
        """The distance ruler: one tick per year with something in it, taller for more; the right end is today."""
        end = self.today.year
        width, height, pad = 1000, 120, 8
        span = max(end - start, 1)
        x = lambda y: pad + (y - start) / span * (width - 2 * pad)
        top = max((n for _, n in marks), default=1)
        ticks = []
        for year, n in marks:
            h = 10 + 70 * (n / top) ** 0.5
            ticks.append(f'<line x1="{x(year):.1f}" x2="{x(year):.1f}" y1="{96 - h:.1f}" y2="96" class="tick"/>')
        hl_lines, hl_labels, rows_end = [], [], []
        for year, text in sorted(highlights):
            hx = x(year)
            pct = hx / width * 100
            hl_lines.append(f'<line x1="{hx:.1f}" x2="{hx:.1f}" y1="98" y2="108" class="hl"/>')
            # labels are HTML so they never stretch. Each goes on the first row where it does not touch a neighbour,
            # judged by its estimated width on the narrowest screen that shows labels beside the ruler (narrower ones stack them)
            content = f"{text}, {int(year)}"
            extent = (len(content) * self.LABEL_CHAR_PX + self.LABEL_GAP_PX) / self.LABEL_MIN_WIDTH_PX * 100
            left, right = (pct, pct + extent) if pct < 50 else (pct - extent, pct)
            row = next((r for r, end in enumerate(rows_end) if left >= end), len(rows_end))
            if row == len(rows_end):
                rows_end.append(right)
            else:
                rows_end[row] = right
            pos = f"left:{pct:.2f}%" if pct < 50 else f"right:{100 - pct:.2f}%"
            hl_labels.append(f'<span class="hl-label" style="{pos};top:{row * 1.35:.2f}rem">{esc(content)}</span>')
        labels = hl_lines
        label_row = (f'<div class="hl-row" style="--rows:{len(rows_end)}" aria-hidden="true">{"".join(hl_labels)}</div>'
                     if hl_labels else "")
        return f"""<figure class="ruler">
<svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)}" preserveAspectRatio="none">
<line x1="{pad}" x2="{width - pad}" y1="96" y2="96" class="base"/>
{''.join(ticks)}
<circle cx="{x(end):.1f}" cy="96" r="5" class="today"/>
{''.join(labels)}
</svg>
{label_row}
<figcaption><span>{start}</span><span class="cap-mid">{esc(label)}</span><span class="cap-end">{end}, {esc(T[lang]["ruler_today"])}</span></figcaption>
</figure>"""

    def source_name(self, sid, lang: str, default=...):
        """A source's name in the page's language (the register holds English names)."""
        if lang == "fr" and sid in SOURCE_NAMES_FR:
            return SOURCE_NAMES_FR[sid]
        return self.source_names.get(sid, sid if default is ... else default)

    def sources_list(self, d: dict, lang: str, extra: list[str] | None = None) -> str:
        t = T[lang]
        items = []
        official = (d.get("meta") or {}).get("official_page")
        if official:
            items.append(f'<li>{esc(t["official"])}: <a href="{esc(official)}">{esc(official)}</a></li>')
        by_source: dict[str, list] = {}
        for s in d.get("sources") or []:
            by_source.setdefault(s["source_id"], []).append(s)
        for sid, files in by_source.items():
            name = self.source_name(sid, lang)
            newest = max(files, key=lambda s: str(s["retrieved"]))
            web = newest["url"] if str(newest["url"]).startswith("https://") else self.source_urls.get(sid)
            label = f'<a href="{esc(web)}">{esc(name)}</a>' if web else esc(name)
            count = f'{t["files_n"].format(n=len(files))}, ' if len(files) > 1 else ""
            items.append(f'<li>{label} <span class="quiet">({esc(count)}{esc(t["retrieved"].format(date=fmt_date(newest["retrieved"], lang)))})</span></li>')
        items += extra or []
        return f'<h2>{esc(t["sources_heading"])}</h2><ul class="plain">{"".join(items)}</ul>'

    def dl(self, rows: list[tuple[str, str]]) -> str:
        return "<dl class=\"facts\">" + "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in rows if v) + "</dl>"

    # -- record pages -------------------------------------------------------
    def record_page(self, canonical: str, lang: str) -> None:
        d, fallback = self.pick(canonical, lang)
        t = T[lang]
        m = d.get("meta") or {}
        other = T[lang]["other_lang_code"]
        alt = self.doc_url(canonical, other)
        section = self.section_of(d["type"])
        content_lang = d["lang"]
        body = [f'<h1 lang="{content_lang}">{esc(d["title"])}</h1>']
        if fallback:
            body.append(f'<p class="note">{esc(t["fallback"])}</p>')
        if m.get("long_title") and m["long_title"] != d["title"]:
            body.append(f'<p class="long-title" lang="{content_lang}">{esc(m["long_title"])}</p>')

        facts = []
        if d["type"] == "act":
            facts += [(t["chapter"], esc(canonical.rsplit("/", 1)[-1])),
                      (t["citation"], esc(m.get("official_number"))),
                      (t["enacted"], esc(fmt_date(m.get("enacted_on"), lang))),
                      (t["current_to"], esc(fmt_date(m.get("current_to"), lang)))]
        elif d["type"] == "regulation":
            acts = " ".join(f'<a href="{self.doc_url(a["canonical"], lang)}">{esc(self.pick(a["canonical"], lang)[0]["title"])}</a>'
                            for a in d.get("enabling") or [] if a["canonical"] in self.groups)
            facts += [(t["number"], esc(m.get("number"))), (t["made_under"], acts),
                      (t["registered"], esc(fmt_date(m.get("registered_on"), lang))),
                      (t["current_to"], esc(fmt_date(m.get("current_to"), lang)))]
        else:
            first = (d.get("versions") or [{}])[0]
            facts += [(t["citation"], esc(self.citation(m, lang))),
                      (t["in_force_from"], esc(fmt_date(first.get("from"), lang)))]
            if not first.get("from") and (y := self.canonical_year(canonical)):
                facts.append((t["year_fact"], esc(y)))
            basis = t["year_basis"].get(d["type"]) if d["type"] in CURATED_TYPES and not first.get("from") else m.get("valid_from_basis")
            facts.append((t["date_basis"], esc(basis)))
        cats = self.category_links(canonical, lang)
        if cats:
            facts.insert(0, (t["category_fact"], cats))
        facts.append((t["jurisdiction"], esc(t["jurisdictions"].get(d.get("jurisdiction"), d.get("jurisdiction") or ""))))
        vs = d.get("versions") or []
        if len(vs) > 1 and vs[-1].get("from"):
            facts.append((t["current_version"], esc(t["current_version_val"].format(n=vs[-1]["n"], total=len(vs), date=fmt_date(vs[-1]["from"], lang)))))
        if m.get("section_count"):
            facts.append((t["length"], esc(t["sections_n"].format(n=num(m["section_count"], lang)))))
        if d["type"] == "act":
            regs_n = sum(1 for r in d.get("regulations") or [] if r["canonical"] in self.groups)
            if regs_n:
                facts.append((t["regs_count"], f'<a href="#regulations">{esc(num(regs_n, lang))}</a>'))
        if summary := (m.get("summary") or {}).get(lang):
            body.append(f'<p class="lede record-summary">{esc(summary)}</p>')
            checked = m.get("summary_checked_on")
            note = t["summary_note_checked"].format(date=fmt_date(checked, lang)) if checked else t["summary_note"]
            body.append(f'<p class="quiet">{esc(note)}</p>')
        body.append(f'<h2 class="glance-h">{esc(t["glance"])}</h2>')
        body.append(self.dl([(k, v) for k, v in facts if v]))
        if img := self.image_for(canonical, lang):
            body.append(self.figure(img, lang))

        text_url = self.doc_url(canonical, lang, TEXT[lang])
        has_text = self.text and bool(d.get("versions")) and any(v.get("file") for v in d["versions"])
        if has_text:
            n = m.get("section_count")
            more = f' <span class="quiet">({esc(t["sections_n"].format(n=num(n, lang)))})</span>' if n else ""
            body.append(f'<p class="read"><a class="read-link" href="{text_url}">{esc(t["read_text"])}</a>{more}</p>')
        cited = m.get("cited_source")
        if cited:
            label = t["cited_source_hist"] if d["type"] in CURATED_TYPES else t["cited_source"]
            name = self.source_name(cited.get("source_id"), lang, None)
            body.append(f'<p>{esc(label)} <a href="{esc(cited["url"])}">{esc(name or cited["url"])}</a></p>')
        body.append(self.later_html(m, lang))
        body.append(self.related_html(canonical, lang))
        cite = t["cite_format_page"].format(title=d["title"], url=self.absolute(self.doc_url(canonical, lang)),
                                            built=fmt_date(self.today.isoformat(), lang), accessed=t["cite_accessed"])
        body.append(f'<details class="cite"><summary>{esc(t["cite_this"])}</summary><p>{esc(cite)}</p>'
                    f'<p class="quiet"><a href="{self.url(lang, "cite")}">{esc(t["cite_title"])}</a></p></details>')
        if has_text:
            body.append(self.profile_html(canonical, d, lang, text_url))

        versions = d.get("versions") or []
        if versions:
            def frac(d):
                y, mo, dd = (int(p) for p in str(d)[:10].split("-"))
                return y + (date(y, mo, dd).timetuple().tm_yday - 1) / 366
            marks = [(frac(v["from"]), 1) for v in versions if v.get("from")]
            years = Counter(int(str(v["from"])[:4]) for v in versions if v.get("from"))
            first_year = min(years) if years else self.today.year
            start = max(min(first_year - 2, self.today.year - 10), RULER_START) if d["type"] != "constitutional_provision" else RULER_START
            body.append(f'<h2>{esc(t["versions_heading"])}</h2><p>{esc(t["versions_intro"])}</p>')
            body.append(self.ruler(marks, lang, t["versions_ruler"].format(first=start), start=start))
            pairs = self.comparable(d)
            rows = []
            for v in versions:
                frm = fmt_date(v.get("from"), lang)
                if v.get("precision") == "on_or_before":
                    frm = f'{t["on_or_before"]} {frm}'
                link = (f'<td><a href="{self.doc_url(canonical, lang, CHANGES[lang] + "/" + str(v["n"]))}">{esc(t["compare_link"].format(n=pairs[v["n"]][0]["n"]))}</a></td>'
                        if v["n"] in pairs else "<td></td>") if pairs else ""
                rows.append(f'<tr><td>{v["n"]}</td><td>{esc(frm)}</td><td>{esc(fmt_date(v.get("to"), lang) or t["now"])}</td>{link}</tr>')
            body.append(f'<div class="table-wrap"><table><caption class="sr">{esc(t["versions_heading"])}</caption><thead><tr><th scope="col">{esc(t["version"])}</th>'
                        f'<th scope="col">{esc(t["from"])}</th><th scope="col">{esc(t["until"])}</th>'
                        + (f'<th scope="col">{esc(t["col_changes"])}</th>' if pairs else "") + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
            enacted = m.get("enacted_on")
            if d["type"] == "act" and str(versions[0].get("from")) > "2003-01-01" and (not enacted or enacted < str(versions[0]["from"])):
                body.append(f'<p class="quiet">{esc(t["history_note"])}</p>')

        if d["type"] == "act":
            regs = [r for r in d.get("regulations") or [] if r["canonical"] in self.groups]
            body.append(f'<h2 id="regulations">{esc(t["regs_heading"])}</h2>')
            if regs:
                body.append('<ul class="plain">' + "".join(
                    f'<li><a href="{self.doc_url(r["canonical"], lang)}">{esc(self.pick(r["canonical"], lang)[0]["title"])}</a></li>'
                    for r in regs) + "</ul>")
            else:
                body.append(f"<p>{esc(t['regs_none'])}</p>")
            own = m.get("enacted_by") or {}
            cites = sorted({(c["year"], c["chapter"]) for c in m.get("amending_citations") or []}
                           - {(own.get("year"), own.get("chapter"))})
            body.append(f'<h2>{esc(t["changed_heading"])}</h2>')
            if cites:
                body.append(f"<p>{esc(t['changed_intro'])}</p><ul class=\"cites\">" +
                            "".join(f"<li>{esc(t['sc'].format(y=y, c=c))}</li>" for y, c in cites) + "</ul>")
            else:
                body.append(f"<p>{esc(t['changed_none'])}</p>")
            bills = self.bills.get((canonical, d["lang"])) if self.with_legisinfo else None
            if bills:
                rows = "".join(f'<tr><td>{esc(b["bill"])}</td><td>{esc(b["session"])}</td><td>{esc(t["link_words"].get(b["link"], b["link"]))}</td>'
                               f'<td>{esc(b["citation"])}</td><td>{esc(fmt_date(b.get("assent"), lang))}</td></tr>' for b in bills)
                body.append(f'<h2>{esc(t["bills_heading"])}</h2><div class="table-wrap" data-source="legisinfo"><table><thead><tr><th scope="col">{esc(t["bill"])}</th>'
                            f'<th scope="col">{esc(t["session"])}</th><th scope="col">{esc(t["link"])}</th><th scope="col">{esc(t["citation"])}</th>'
                            f'<th scope="col">{esc(t["assent"])}</th></tr></thead><tbody>{rows}</tbody></table></div>')
        if m.get("notes") and d["type"] not in ("act", "regulation"):
            notes = m["notes"] if isinstance(m["notes"], dict) else {"en": m["notes"]}
            note_lang = lang if notes.get(lang) else "en"
            attr = f' lang="{note_lang}"' if note_lang != lang else ""
            body.append(f'<h2>{esc(t["notes"])}</h2><p{attr}>{esc(notes[note_lang])}</p>')
        body.append(self.sources_list(d, lang, self.provenance(canonical, d, lang)))
        body.append(self.report_line(lang, self.doc_url(canonical, lang), f"{canonical} ({d['lang']})", d["title"]))

        crumbs = [(t["nav"][section], self.url(lang, section))]
        self.write(self.doc_url(canonical, lang), self.page(lang, d["title"], "".join(body), alt=alt, section=section, crumbs=crumbs))
        if has_text:
            self.text_page(canonical, d, lang, fallback, crumbs + [(d["title"], self.doc_url(canonical, lang))])
        for new_n in sorted(self.comparable(d)):
            self.changes_page(canonical, d, lang, fallback, new_n, crumbs + [(d["title"], self.doc_url(canonical, lang))])

    @staticmethod
    def citation(m: dict, lang: str) -> str | None:
        """A record's citation; an entry may give one per language ({"en": "2016 CHRT 2", "fr": "2016 TCDP 2"})."""
        c = m.get("citation")
        return c.get(lang) or c.get("en") if isinstance(c, dict) else c

    def later_html(self, m: dict, lang: str) -> str:
        """What happened to a law or decision afterwards (repeal, replacement, apology, redress), each with its source."""
        t = T[lang]
        items = []
        for e in sorted(m.get("later") or [], key=lambda e: e["year"]):
            text = esc(e[lang])
            if e.get("record") in self.groups:
                d, fallback = self.pick(e["record"], lang)
                text += (f' <a href="{self.doc_url(e["record"], lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>'
                         f'{esc(t["later_record"].format(title=d["title"]))}</a>')
            src = f' <a class="quiet" href="{esc(e["evidence"])}">{esc(t["later_source"])}</a>' if e.get("evidence") else ""
            items.append(f'<li><span class="later-year">{esc(e["year"])}</span> {text}{src}</li>')
        if not items:
            return ""
        return f'<h2 id="later">{esc(t["later_heading"])}</h2><ol class="later">{"".join(items)}</ol>'

    def related_html(self, canonical: str, lang: str) -> str:
        t = T[lang]
        rel = sorted(self.related.get(canonical) or (), key=lambda c: (self.record_year(self.pick(c, lang)[0]) or 9999, c))
        if not rel:
            return ""
        items = []
        for c in rel:
            d, fallback = self.pick(c, lang)
            y = self.record_year(d)
            items.append(f'<li><a href="{self.doc_url(c, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
                         + (f' <span class="quiet">({esc(t["kind_names"].get(d["type"], d["type"]))}{", " + esc(y) if y else ""})</span>' if d["type"] else "") + "</li>")
        return f'<h2 id="related">{esc(t["related_heading"])}</h2><ul class="related">{"".join(items)}</ul>'

    def comparable(self, d: dict) -> dict[int, tuple[dict, dict]]:
        """{version number: (previous version, this version)} for consecutive versions that both have a Justice Canada file."""
        if not self.text:
            return {}
        vs = d.get("versions") or []
        ok = lambda v: v.get("file") and not v["file"].startswith("bronze/legislation-gov-uk/") and v["file"].endswith(".xml")
        return {b["n"]: (a, b) for a, b in zip(vs, vs[1:]) if ok(a) and ok(b) and a["file"] != b["file"]}

    def changes_page(self, canonical: str, d: dict, lang: str, fallback: bool, new_n: int, crumbs) -> None:
        t = T[lang]
        pairs = self.comparable(d)
        old_v, new_v = pairs[new_n]
        try:
            changes = cmp.compare((self.data_root / old_v["file"]).read_bytes(), (self.data_root / new_v["file"]).read_bytes())
        except (OSError, ValueError, SyntaxError) as exc:
            self.problems.append(f"{canonical} {d['lang']} changes {new_n}: {exc}")
            return
        when = lambda v: (f'{t["on_or_before"]} ' if v.get("precision") == "on_or_before" else "") + fmt_date(v.get("from"), lang)
        kinds = Counter(c["kind"] for c in changes)
        nums = sorted(pairs)
        i = nums.index(new_n)
        nav = []
        if i > 0:
            nav.append(f'<a href="{self.doc_url(canonical, lang, CHANGES[lang] + "/" + str(nums[i - 1]))}">{esc(t["prev_change"].format(n=nums[i - 1]))}</a>')
        if i < len(nums) - 1:
            nav.append(f'<a href="{self.doc_url(canonical, lang, CHANGES[lang] + "/" + str(nums[i + 1]))}">{esc(t["next_change"].format(n=nums[i + 1]))}</a>')
        nav.append(f'<a href="{self.doc_url(canonical, lang)}">{esc(t["all_versions"])}</a>')
        items = []
        for c in changes:
            head = esc(cmp.display_key(c["key"], t["section_word"]))
            title = f' <span class="chg-title">{esc(c["title"])}</span>' if c["title"] else ""
            diff = cmp.word_diff(c["old"], c["new"], t["sr_removed"], t["sr_added"])
            items.append(f'<section class="chg chg-{c["kind"]}" id="{cmp.anchor(c["key"])}"><h2>{head}{title}</h2>'
                         f'<p class="chg-kind">{esc(t["kind"][c["kind"]])}</p><p class="chg-text" lang="{d["lang"]}">{diff}</p></section>')
        title = t["changes_title"].format(title=d["title"], n=new_n)
        body = (f'<h1>{esc(title)}</h1>'
                + (f'<p class="note">{esc(t["fallback"])}</p>' if fallback else "")
                + f'<p class="lede">{esc(t["changes_intro"].format(old=old_v["n"], new=new_n, old_from=when(old_v), new_from=when(new_v)))}</p>'
                + f'<nav class="chg-nav" aria-label="{esc(t["versions_heading"])}">{" ".join(nav)}</nav>'
                + (f'<p class="counts">{esc(t["changes_summary"].format(changed=kinds["changed"], added=kinds["added"], removed=kinds["removed"]))}</p>'
                   + "".join(items) if changes else f'<p>{esc(t["changes_none"])}</p>')
                + self.report_line(lang, self.doc_url(canonical, lang, CHANGES[lang] + "/" + str(new_n)), f"{canonical} ({d['lang']})", d["title"]))
        other = t["other_lang_code"]
        alt_d = (self.groups.get(canonical) or {}).get(other)
        alt = (self.doc_url(canonical, other, CHANGES[other] + "/" + str(new_n)) if alt_d and new_n in self.comparable(alt_d)
               else self.doc_url(canonical, other))
        self.write(self.doc_url(canonical, lang, CHANGES[lang] + "/" + str(new_n)),
                   self.page(lang, title, body, alt=alt, section=self.section_of(d["type"]), crumbs=crumbs))

    def law_facts(self, canonical: str, d: dict) -> dict:
        """From the current Justice Canada file: table of contents, purpose section and section labels (cached)."""
        key = (canonical, d["lang"])
        if key in self._facts:
            return self._facts[key]
        facts = {"toc": [], "purpose": None, "labels": set(), "anchors": {}}
        current = next((v for v in reversed(d.get("versions") or []) if v.get("file")), None)
        if current and current["file"].endswith(".xml") and not current["file"].startswith("bronze/legislation-gov-uk/"):
            try:
                content = (self.data_root / current["file"]).read_bytes()
                r = JusticeRenderer()
                r.render(content)
                facts["toc"] = r.toc
                facts["purpose"] = cmp.purpose(content)
                facts["labels"] = {k for k, _, _ in cmp.sections(content)}
            except (OSError, ValueError, SyntaxError):
                pass
        self._facts[key] = facts
        return facts

    def cite(self, labels: list[str], text_url: str, lang: str) -> str:
        word = T[lang]["cite_word"]
        return ", ".join(f'<a href="{text_url}#{anchor(l)}">{esc(word)}\u00a0{esc(l)}</a>' for l in labels)

    def profile_html(self, canonical: str, d: dict, lang: str, text_url: str) -> str:
        t = T[lang]
        facts = self.law_facts(canonical, d)
        out = []
        if facts["purpose"]:
            label, text = facts["purpose"]
            out.append(f'<h2>{esc(t["purpose_heading"])}</h2><p class="quiet">{esc(t["purpose_intro"])} {self.cite([label], text_url, lang)}</p>'
                       f'<blockquote class="purpose" lang="{d["lang"]}"><p>{esc(text)}</p></blockquote>')
        parts = [(hid, text) for lvl, hid, text in facts["toc"] if lvl == 1 and text.upper().startswith(("PART ", "PARTIE "))]
        if len(parts) > 1:
            out.append(f'<h2>{esc(t["parts_heading"])}</h2><ol class="parts" lang="{d["lang"]}">'
                       + "".join(f'<li><a href="{text_url}#{hid}">{esc(text)}</a></li>' for hid, text in parts) + "</ol>")
        prof = self.profiles.get(canonical)
        if prof:
            secs = []
            for sec in prof["sections"]:
                items = []
                for item in sec.get("items", []):
                    missing = [c for c in item["cite"] if c not in facts["labels"]]
                    if missing:
                        self.problems.append(f"{canonical} {d['lang']}: profile cites missing section(s) {', '.join(missing)}")
                    items.append(f'<li>{esc(item[lang])} <span class="cites">({self.cite(item["cite"], text_url, lang)})</span></li>')
                content = f'<ul class="profile-points">{"".join(items)}</ul>' if items else f'<p class="quiet">{esc(sec["empty"][lang])}</p>'
                secs.append(f'<section class="profile-sec"><h3>{esc(sec["heading"][lang])}</h3>{content}</section>')
            out.append(f'<h2 id="profile">{esc(t["profile_heading"])}</h2><p>{esc(t["profile_intro"])}</p>{"".join(secs)}')
        return "".join(out)

    def provenance(self, canonical: str, d: dict, lang: str) -> list[str]:
        t = T[lang]
        items = []
        current = next((v for v in reversed(d.get("versions") or []) if v.get("file")), None)
        if current:
            sha = current["file"].rsplit("/", 1)[-1].split(".")[0]
            if len(sha) == 64:
                items.append(f'<li>{esc(t["prov_file"])} <code title="SHA-256 {sha}">{sha[:12]}…</code></li>')
        vs = d.get("versions") or []
        if vs:
            items.append(f'<li>{esc(t["prov_versions"].format(n=num(len(vs), lang)))}</li>')
        prof = self.profiles.get(canonical)
        if prof:
            items.append(f'<li>{esc(t["prov_profile"].format(date=fmt_date(prof["written"], lang), n=prof["based_on_version"]))}</li>')
        return items

    def text_page(self, canonical: str, d: dict, lang: str, fallback: bool, crumbs) -> None:
        t = T[lang]
        m = d.get("meta") or {}
        current = next((v for v in reversed(d["versions"]) if v.get("file")), None)
        path = self.data_root / current["file"]
        try:
            content = path.read_bytes()
            if current["file"].startswith("bronze/legislation-gov-uk/"):
                r = ClmlRenderer()
                law = r.render(content, m.get("element_id"))
            else:
                r = JusticeRenderer()
                law = r.render(content)
        except (OSError, ValueError, SyntaxError) as exc:   # SyntaxError covers XML ParseError
            self.problems.append(f"{canonical} {d['lang']}: {exc}")
            return
        official = m.get("official_page") or (d.get("sources") or [{}])[0].get("url")
        notice = (t["text_unofficial"].format(date=fmt_date(m.get("current_to"), lang)) if m.get("current_to")
                  else t["text_unofficial_nodate"])
        toc = ""
        if len(r.toc) > 2:
            items = "".join(f'<li class="toc{lvl}"><a href="#{hid}">{esc(text)}</a></li>' for lvl, hid, text in r.toc)
            toc = f'<details class="toc"><summary>{esc(t["contents"])}</summary><ol>{items}</ol></details>'
        body = (f'<h1 lang="{d["lang"]}">{esc(d["title"])}</h1>'
                + (f'<p class="note">{esc(t["fallback"])}</p>' if fallback else "")
                + f'<p class="notice">{esc(notice)} <a href="{esc(official)}">{esc(official)}</a></p>'
                + toc + f'<article class="law" lang="{d["lang"]}">{law}</article>'
                + self.report_line(lang, self.doc_url(canonical, lang, TEXT[lang]), f"{canonical} ({d['lang']})", d["title"]))
        other = t["other_lang_code"]
        self.write(self.doc_url(canonical, lang, TEXT[lang]),
                   self.page(lang, f'{d["title"]}: {t["text_heading"]}', body,
                             alt=self.doc_url(canonical, other, TEXT[other]), section=self.section_of(d["type"]), crumbs=crumbs))

    # -- lists --------------------------------------------------------------
    def enacted_year(self, d: dict) -> int | None:
        m = d.get("meta") or {}
        if m.get("enacted_on"):
            return int(m["enacted_on"][:4])
        match = re.search(r"(18|19|20)\d{2}", m.get("official_number") or "")
        return int(match.group(0)) if match else None

    def filter_box(self, lang: str, total: int, label: str = "filter") -> str:
        t = T[lang]
        return (f'<div class="filter" hidden><label for="filter">{esc(t[label])}</label>'
                f'<input id="filter" type="search" autocomplete="off" data-count-template="{esc(t["filter_count"])}" '
                f'data-lang="{lang}"><p id="filter-count" class="quiet" aria-live="polite">'
                f'{esc(t["filter_count"].format(n=num(total, lang)))}</p></div>')

    def categories_pages(self, lang: str) -> None:
        t = T[lang]
        other = t["other_lang_code"]
        members = self.category_members()
        def kind(c):
            return next(iter(self.groups[c].values()))["type"]
        listing = self.category_grid(lang) or f'<p>{esc(t["categories_none"])}</p>'
        body = (f'<h1>{esc(t["categories_title"])}</h1><p class="lede">{esc(t["categories_intro"])}</p>'
                f'{listing}<p class="quiet">{esc(t["categories_note"])}</p>')
        self.write(self.url(lang, "categories"), self.page(lang, t["categories_title"], body,
                                                           alt=self.url(other, "categories"), section="categories"))
        for code, laws in members.items():
            if not laws or code not in self.taxonomy:
                continue
            name = self.taxonomy[code][lang]
            def table(rows, heads, caption):
                return (f'<div class="table-wrap"><table data-filterable><caption class="sr">{esc(caption)}</caption><thead><tr>'
                        + "".join(f'<th scope="col">{esc(h)}</th>' for h in heads) + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
            def row(c, extra):
                d, fallback = self.pick(c, lang)
                title = f'<a href="{self.doc_url(c, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
                search = sort_key(f'{d["title"]} {c.rsplit("/", 1)[-1]}')
                return f'<tr data-search="{esc(search)}"><td>{title}</td>' + "".join(f"<td>{x}</td>" for x in extra) + "</tr>"
            acts = sorted((c for c in laws if kind(c) == "act"), key=lambda c: (self.enacted_year(self.pick(c, lang)[0]) or 9999, sort_key(self.pick(c, lang)[0]["title"])))
            regs = sorted((c for c in laws if kind(c) == "regulation"), key=lambda c: sort_key(self.pick(c, lang)[0]["title"]))
            others = sorted((c for c in laws if kind(c) in CURATED_TYPES), key=lambda c: (self.canonical_year(c) or 9999, sort_key(self.pick(c, lang)[0]["title"])))
            body = [f'<h1 class="cat-title {self.cat_class(code)}">{esc(name)}</h1>', self.filter_box(lang, len(acts) + len(regs) + len(others))]
            if acts:
                body.append(table([row(c, [esc(c.rsplit("/", 1)[-1]), esc(self.enacted_year(self.pick(c, lang)[0]) or "")]) for c in acts],
                                  [t["col_title"], t["col_chapter"], t["col_enacted"]], name))
            if regs:
                body.append(f'<h2>{esc(t["categories_regs"])}</h2>')
                body.append(table([row(c, [esc((self.pick(c, lang)[0].get("meta") or {}).get("number"))]) for c in regs],
                                  [t["col_title"], t["col_number"]], t["categories_regs"]))
            if others:
                body.append(f'<h2>{esc(t["categories_others"])}</h2>')
                body.append(table([row(c, [esc(t["types"].get(kind(c), kind(c))), esc(self.canonical_year(c) or "")]) for c in others],
                                  [t["col_title"], t["col_type"], t["col_year"]], t["categories_others"]))
                approved = all((self.pick(c, lang)[0].get("meta") or {}).get("categories_approved_on") for c in others)
                body.append(f'<p class="quiet">{esc(t["categories_others_approved" if approved else "categories_others_note"])}</p>')
            body.append(f'<p class="quiet">{esc(t["categories_note"])}</p>')
            crumbs = [(t["nav"]["categories"], self.url(lang, "categories"))]
            self.write(self.url(lang, "categories", code.lower()),
                       self.page(lang, name, "".join(body), alt=self.url(other, "categories", code.lower()),
                                 section="categories", crumbs=crumbs, scripts=len(acts) + len(regs) > 20))

    def list_page(self, lang: str, section: str, types: tuple[str, ...]) -> None:
        t = T[lang]
        canon = [c for c, g in self.groups.items() if next(iter(g.values()))["type"] in types]
        rows = []
        for c in sorted(canon, key=lambda c: sort_key(self.pick(c, lang)[0]["title"])):
            d, fallback = self.pick(c, lang)
            m = d.get("meta") or {}
            title_cell = f'<a href="{self.doc_url(c, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
            codes = [x for x in self.cats.get(c) or [] if x in self.taxonomy]
            if section == "acts":
                chips = "".join(f'<li><a class="cat-chip {self.cat_class(x)}" href="{self.url(lang, "categories", x.lower())}">{esc(self.taxonomy[x][lang])}</a></li>'
                                for x in codes)
                cells = [title_cell, f'<ul class="cat-list">{chips}</ul>' if chips else "",
                         esc(c.rsplit("/", 1)[-1]), esc(self.enacted_year(d) or ""), esc(len(d.get("versions") or []))]
            elif section == "regulations":
                act = next(iter(d.get("enabling") or []), None)
                act_cell = (f'<a href="{self.doc_url(act["canonical"], lang)}">{esc(act["canonical"].rsplit("/", 1)[-1])}</a>'
                            if act and act["canonical"] in self.groups else "")
                cells = [title_cell, esc(m.get("number")), act_cell]
            elif section == "historical":
                chips = "".join(f'<li><a class="cat-chip {self.cat_class(x)}" href="{self.url(lang, "categories", x.lower())}">{esc(self.taxonomy[x][lang])}</a></li>'
                                for x in codes)
                cells = [title_cell, esc(self.canonical_year(c) or ""), esc(self.citation(m, lang)), f'<ul class="cat-list">{chips}</ul>' if chips else ""]
            else:
                first = (d.get("versions") or [{}])[0]
                cells = [title_cell, esc(t["types"].get(d["type"], d["type"])),
                         esc(fmt_date(first.get("from"), lang) or self.canonical_year(c) or "")]
            cat_names = " ".join(self.taxonomy[x][lang] for x in codes) if section in ("acts", "historical") else ""
            search = sort_key(f'{d["title"]} {c.rsplit("/", 1)[-1]} {m.get("number") or ""} {cat_names}')
            rows.append(f'<tr data-search="{esc(search)}"><td>' + "</td><td>".join(cells) + "</td></tr>")
        if section == "historical":     # in order of year, the way history reads
            rows.sort(key=lambda r: re.search(r"<td>(\d{4})</td>", r).group(1) if re.search(r"<td>(\d{4})</td>", r) else "9999")
        heads = {"acts": [t["col_title"], t["categories_title"], t["col_chapter"], t["col_enacted"], t["col_versions"]],
                 "historical": [t["col_title"], t["col_year"], t["citation"], t["categories_title"]],
                 "regulations": [t["col_title"], t["col_number"], t["col_act"]],
                 "constitution": [t["col_title"], t["col_type"], t["in_force_from"]]}[section]
        title = {"acts": t["acts_title"], "regulations": t["regs_title"], "constitution": t["constitution_title"], "historical": t["historical_title"]}[section]
        intro = {"acts": t["acts_intro"], "regulations": t["regs_intro"], "constitution": t["constitution_intro"], "historical": t["historical_intro"]}[section]
        body = (f"<h1>{esc(title)}</h1><p class=\"lede\">{esc(intro)}</p>"
                + (f'<p>{esc(t["historical_note"])}</p>' if section == "historical" else "")
                + (self.filter_box(lang, len(rows), "filter_acts" if section == "acts" else "filter") if len(rows) > 20 else "")
                + f'<div class="table-wrap"><table class="list" data-filterable><caption class="sr">{esc(title)}</caption><thead><tr>'
                + "".join(f'<th scope="col">{esc(h)}</th>' for h in heads) + f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        other = t["other_lang_code"]
        self.write(self.url(lang, section), self.page(lang, title, body, alt=self.url(other, section), section=section,
                                                     scripts=len(rows) > 20))

    # -- other pages --------------------------------------------------------
    def counts(self) -> dict:
        types = Counter(next(iter(g.values()))["type"] for g in self.groups.values())
        versions = sum(len(d.get("versions") or []) for g in self.groups.values() for d in g.values())
        return {"acts": types.get("act", 0), "regs": types.get("regulation", 0), "versions": versions}

    def home(self, lang: str) -> None:
        t = T[lang]
        c = self.counts()
        years = Counter()
        for g in self.groups.values():
            d = next(iter(g.values()))
            y = self.enacted_year(d) if d["type"] in ("act", "regulation") else (
                int(str(d["versions"][0]["from"])[:4]) if d.get("versions") and d["versions"][0].get("from") else None)
            if y:
                years[y] += 1
        highlights = []
        names = {"en": ("BNA Act", "Charter", "s. 15 in force", "Accessible Canada Act"),
                 "fr": ("AANB", "Charte", "art. 15 en vigueur", "Loi canadienne sur l'accessibilité")}[lang]
        for canonical, label in zip(("CA/constitution/1867", "CA/constitution/1982", "CA/constitution/1982/charter/s15", "CA/act/A-0.6"), names):
            if canonical in self.groups:
                d = next(iter(self.groups[canonical].values()))
                y = self.enacted_year(d) if d["type"] == "act" else (int(str(d["versions"][0]["from"])[:4]) if d.get("versions") else None)
                if y:
                    highlights.append((y, label))
        ruler = self.ruler(sorted(years.items()), lang, t["ruler_label"].format(today=self.today.year), highlights=highlights)
        body = (f'<div class="hero"><h1>{esc(t["site"])}</h1><p class="hero-q">{esc(t["hero_q"])}</p><p class="lede">{esc(t["hero_intro"])}</p>'
                f'<p class="ctas"><a class="cta" href="{self.url(lang, "explore")}">{esc(t["cta_explore"])}</a>'
                f'<a class="cta cta-quiet" href="{self.url(lang, "timeline")}">{esc(t["cta_timeline"])}</a></p>{ruler}</div>'
                + self.home_sections(lang, c))
        other = t["other_lang_code"]
        self.write(self.url(lang), self.page(lang, t["site"], body, alt=self.url(other), home=True))

    # -- home page sections and section landing pages -------------------------
    def topical(self) -> int:
        """Acts and regulations classified under at least one topic."""
        laws = set().union(*self.category_members().values()) if self.category_members() else set()
        return sum(1 for c in laws if next(iter(self.groups[c].values()))["type"] in ("act", "regulation"))

    def card_list(self, cards: list[tuple[str, str, str, str]], cls: str = "cards") -> str:
        """(href, title, description, note) as a list of linked cards; the title is the link."""
        return (f'<ul class="{cls}">' + "".join(f'<li><a href="{h}">{esc(n)}</a><p>{esc(d)}</p>' + (f'<p class="card-note">{esc(x)}</p>' if x else "") + "</li>"
                                                for h, n, d, x in cards) + "</ul>")

    def home_sections(self, lang: str, c: dict) -> str:
        t = T[lang]
        out = [f'<section class="home-sec unfinished"><h2>{esc(t["unfinished_h"])}</h2>' + "".join(f"<p>{esc(p)}</p>" for p in t["unfinished"]) + "</section>"]
        paths = [(self.url(lang, key), name, desc, "") for key, name, desc in t["paths"] if self.nav_available(key)]
        out.append(f'<section class="home-sec"><h2>{esc(t["paths_h"])}</h2>{self.card_list(paths, "cards paths")}</section>')
        grid = self.category_grid(lang)
        if grid:
            out.append(f'<section class="home-sec"><h2>{esc(t["topics_h"])}</h2><p>{esc(t["topics_intro"])}</p>{grid}'
                       f'<p><a href="{self.url(lang, "categories")}">{esc(t["topics_all"])}</a></p></section>')
        entries, _ = self.history_entries()
        decades = sorted({e["year"] // 10 * 10 for e in entries})
        periods = []
        for first, last, desc in t["periods"]:
            stop = last or self.today.year
            n = sum(1 for e in entries if first <= e["year"] <= stop)
            label = f"{first}–{last}" if last else f"{first}–{t['period_today']}"
            count = t["period_n_one"] if n == 1 else (t["period_n"].format(n=num(n, lang)) if n else t["period_none"])
            dec = next((d for d in decades if first // 10 * 10 <= d <= stop), None)
            link = f'<a href="{self.url(lang, "timeline")}#d{dec}">{esc(count)}</a>' if n and dec is not None else esc(count)
            periods.append(f'<li><span class="p-years">{esc(label)}</span><p>{esc(desc)}</p><p class="card-note">{link}</p></li>')
        out.append(f'<section class="home-sec"><h2>{esc(t["periods_h"])}</h2><p>{esc(t["periods_intro"])}</p><ol class="periods">{"".join(periods)}</ol>'
                   f'<p><a href="{self.url(lang, "timeline")}">{esc(t["timeline_all"])}</a></p></section>')
        qs = "".join(f'<li><h3>{esc(q)}</h3><p>{esc(d)}</p></li>' for q, d in t["gap_qs"])
        out.append(f'<section class="home-sec"><h2>{esc(t["gap_h"])}</h2><p>{esc(t["gap_intro"])}</p><ol class="gap-qs">{qs}</ol>'
                   f'<p><a href="{self.url(lang, "implementation")}">{esc(t["gap_more"])}</a></p></section>')
        if self.coverage:
            cities = [r["municipality"] for r in self.coverage["rows"] if r["level"] == "municipal"]
            cities_s = ", ".join(cities[:-1]) + f" {t['and']} " + cities[-1] if len(cities) > 1 else "".join(cities)
            text = t["canada_text"].format(linked=num(len(self.coverage.get("linked", [])), lang), cities=cities_s)
            out.append(f'<section class="home-sec"><h2>{esc(t["canada_h"])}</h2><p>{esc(text)}</p>'
                       f'<p><a href="{self.url(lang, "jurisdictions")}">{esc(t["canada_map"])}</a></p></section>')
        out.append(self.latest(lang, entries))
        checked = fmt_date("2026-12-22", lang)
        transp = t["transp"]
        items = [transp[0].format(acts=num(c["acts"], lang), regs=num(c["regs"], lang), versions=num(c["versions"], lang), topical=num(self.topical(), lang)),
                 transp[1], transp[2], transp[3], transp[4].format(built=fmt_date(self.today.isoformat(), lang), checked=checked)]
        links = [(self.url(lang, k), t["nav"][k]) for k in ("sources", "coverage", "methods") if self.nav_available(k)]
        out.append(f'<section class="home-sec transp"><h2>{esc(t["transp_h"])}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"
                   f'<p class="inline-links">' + " ".join(f'<a href="{h}">{esc(n)}</a>' for h, n in links) + "</p></section>")
        links = [(self.url(lang, k), t["nav"][k]) for k in ("report", "methods", "sources") if self.nav_available(k)]
        out.append(f'<section class="home-sec"><h2>{esc(t["contribute_h"])}</h2><p>{esc(t["contribute"])}</p>'
                   f'<p class="inline-links">' + " ".join(f'<a href="{h}">{esc(n)}</a>' for h, n in links) + "</p></section>")
        return "".join(out)

    def latest(self, lang: str, entries: list[dict]) -> str:
        """Recent research and the newest versions of laws with a topic, newest first."""
        t = T[lang]
        today = self.today.isoformat()
        items = []
        for canonical, prof in self.profiles.items():
            if canonical in self.groups and self.text:
                d, fallback = self.pick(canonical, lang)
                title = f'<a href="{self.doc_url(canonical, lang)}#profile"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
                items.append((str(prof["written"]), esc(t["latest_profile"]).replace("{title}", title)))
        if self.coverage:
            items.append(("2026-12-22", f'<a href="{self.url(lang, "coverage")}">{esc(t["latest_coverage"])}</a>'))
        seen = set()
        for e in sorted((e for e in entries if e["kind"] == "amended" and e["date"] <= today), key=lambda e: e["date"], reverse=True):
            if e["canonical"] in seen:
                continue
            seen.add(e["canonical"])
            d, fallback = self.pick(e["canonical"], lang)
            title = f'<a href="{self.doc_url(e["canonical"], lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
            items.append((e["date"], esc(t["latest_version"]).replace("{title}", title)))
            if len(seen) == 5:
                break
        if not items:
            return ""
        items.sort(key=lambda x: x[0], reverse=True)
        lis = "".join(f'<li><time datetime="{esc(day[:10])}">{esc(fmt_date(day[:10], lang))}</time> {html}</li>' for day, html in items[:8])
        return f'<section class="home-sec"><h2>{esc(t["latest_h"])}</h2><ul class="latest">{lis}</ul><p class="quiet">{esc(t["latest_note"])}</p></section>'

    def explore_page(self, lang: str) -> None:
        t = T[lang]
        c = self.counts()
        entries, _ = self.history_entries()
        types = Counter(next(iter(g.values()))["type"] for g in self.groups.values())
        consti = sum(v for k, v in types.items() if k not in ("act", "regulation", "historical_policy"))
        n = {"records": len(self.groups), "categories": len(self.category_members()), "legislation": c["acts"] + c["regs"],
             "historical": types.get("historical_policy", 0), "constitution": consti, "timeline": len(entries)}
        cards = [(self.url(lang, k), t["nav"][k], t["explore_desc"][k], t["explore_n"][k].format(n=num(n[k], lang)) if n[k] else "")
                 for k in ("records", "categories", "legislation", "historical", "constitution", "timeline")]
        body = f'<h1>{esc(t["nav"]["explore"])}</h1><p class="lede">{esc(t["explore_intro"])}</p>{self.card_list(cards)}'
        other = t["other_lang_code"]
        self.write(self.url(lang, "explore"), self.page(lang, t["nav"]["explore"], body, alt=self.url(other, "explore"), section="explore"))

    def research_page(self, lang: str) -> None:
        t = T[lang]
        cards = [(self.url(lang, k), t["nav"][k], t["research_desc"][k], "") for k in ("sources", "coverage", "methods", "data", "cite", "feed") if self.nav_available(k)]
        body = f'<h1>{esc(t["research_title"])}</h1><p class="lede">{esc(t["research_intro"])}</p>{self.card_list(cards)}'
        other = t["other_lang_code"]
        self.write(self.url(lang, "research"), self.page(lang, t["research_title"], body, alt=self.url(other, "research"), section="research"))

    # which research-profile section answers which question (by its English heading)
    GAP_SECTIONS = [["Purpose and principles"], ["Obligations it creates", "Responsible institutions"],
                    ["Enforcement and remedies", "Reporting and review"], ["Implementation evidence, court decisions and criticism"]]

    def gaps_page(self, lang: str) -> None:
        t = T[lang]
        cards = [(self.url(lang, k), t["nav"][k], t["gaps_desc"][k], "") for k in ("implementation", "commitments", "change", "unresolved")]
        body = (f'<h1>{esc(t["gaps_title"])}</h1><p class="lede">{esc(t["gaps_landing_intro"])}</p>{self.card_list(cards)}'
                f'<h2>{esc(t["gaps_why_h"])}</h2><p>{esc(t["gaps_why"])}</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "gaps"), self.page(lang, t["gaps_title"], body, alt=self.url(other, "gaps"), section="gaps"))
        self.implementation_page(lang)
        self.commitments_page(lang)
        self.change_page(lang)
        self.unresolved_page(lang)

    def implementation_page(self, lang: str) -> None:
        t = T[lang]
        qs = "".join(f'<li><h3>{esc(q)}</h3><p>{esc(d)}</p></li>' for q, d in t["gap_qs"])
        body = [f'<h1>{esc(t["impl_title"])}</h1><p class="lede">{esc(t["gaps_intro"])}</p><ol class="gap-qs">{qs}</ol>',
                f'<h2>{esc(t["gaps_why_h"])}</h2><p>{esc(t["gaps_why"])}</p>']
        canonical = "CA/act/A-0.6"
        prof = self.profiles.get(canonical)
        if prof and canonical in self.groups and self.text:
            d, fallback = self.pick(canonical, lang)
            text_url = self.doc_url(canonical, lang, TEXT[lang])
            by_heading = {s["heading"]["en"]: s for s in prof["sections"]}
            parts = []
            for (q, _), headings in zip(t["gap_qs"], self.GAP_SECTIONS):
                items = [it for h in headings for it in (by_heading.get(h) or {}).get("items", [])]
                if items:
                    content = '<ul class="profile-points">' + "".join(
                        f'<li>{esc(it[lang])} <span class="cites">({self.cite(it["cite"], text_url, lang)})</span></li>' for it in items) + "</ul>"
                elif headings == self.GAP_SECTIONS[-1]:
                    content = f'<p class="quiet">{esc(t["gaps_outcomes_none"])}</p>'
                else:
                    content = f'<p class="quiet">{esc(t["gaps_not_yet"])}</p>'
                parts.append(f'<section class="profile-sec"><h3>{esc(q)}</h3>{content}</section>')
            link = f'<a href="{self.doc_url(canonical, lang)}#profile"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(t["gaps_example_link"])}</a>'
            body.append(f'<h2>{esc(t["gaps_example_h"])}</h2><p>{esc(t["gaps_example_intro"])}</p>{"".join(parts)}<p>{link}</p>')
        suggest = f' <a href="{self.url(lang, "report")}">{esc(t["gaps_suggest"])}</a>' if self.nav_available("report") else ""
        body.append(f'<p>{esc(t["gaps_others"])}{suggest}</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "implementation"), self.page(lang, t["impl_title"], "".join(body), alt=self.url(other, "implementation"), section="implementation"))

    # -- Explore: all records and legislation ------------------------------------
    def record_year(self, d: dict) -> int | None:
        if d["type"] in ("act", "regulation"):
            return self.enacted_year(d)
        first = next((v.get("from") for v in d.get("versions") or [] if v.get("from")), None)
        return int(str(first)[:4]) if first else self.canonical_year(d["canonical"])

    RECORDS_PER_PAGE = 500

    def records_page(self, lang: str) -> None:
        """Every record, alphabetically, split into pages of up to RECORDS_PER_PAGE. Without JavaScript each page lists
        its own rows; with it, the filter searches every page through a small index (data/records-<lang>.json)."""
        t = T[lang]
        other = t["other_lang_code"]
        items, index = [], []
        for c in sorted(self.groups, key=lambda c: sort_key(self.pick(c, lang)[0]["title"])):
            d, fallback = self.pick(c, lang)
            kind = t["kind_names"].get(d["type"], d["type"])
            codes = [x for x in self.cats.get(c) or [] if x in self.taxonomy]
            topics = ", ".join(self.taxonomy[x][lang] for x in codes)
            url = self.doc_url(c, lang)
            title = f'<a href="{url}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
            search = sort_key(f'{d["title"]} {c.rsplit("/", 1)[-1]} {kind} {topics}')
            year = self.record_year(d) or ""
            items.append((d["title"], f'<tr data-search="{esc(search)}"><td>{title}</td><td>{esc(kind)}</td><td>{esc(year)}</td><td>{esc(topics)}</td></tr>'))
            index.append([d["title"], url, kind, year, topics] + ([d["lang"]] if fallback else []))
        (self.out / "data").mkdir(parents=True, exist_ok=True)
        (self.out / "data" / f"records-{lang}.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        n = self.RECORDS_PER_PAGE
        chunks = [items[i:i + n] for i in range(0, len(items), n)] or [[]]
        def label(title, neighbour):
            """Enough leading words of a title to tell it from the neighbouring page's title at the same boundary."""
            words, other = title.split(), (neighbour or "").split()
            k = 2
            while k < min(len(words), 8) and words[:k] == other[:k]:
                k += 1
            return " ".join(words[:k]) + ("…" if len(words) > k else "")
        def page_url(lng, i):
            return self.url(lng, "records") + ("" if i == 0 else f"{i + 1}/")
        ranges = [(label(ch[0][0], chunks[i - 1][-1][0] if i else None),
                   label(ch[-1][0], chunks[i + 1][0][0] if i + 1 < len(chunks) else None)) if ch else ("", "")
                  for i, ch in enumerate(chunks)]
        heads = [t["col_title"], t["col_rkind"], t["col_year"], t["col_topics"]]
        for i, ch in enumerate(chunks):
            pager = ""
            if len(chunks) > 1:
                lis = "".join((f'<li><a href="{page_url(lang, j)}"' + (' aria-current="page"' if j == i else "")
                               + f'>{esc(a)} – {esc(b)}</a></li>') for j, (a, b) in enumerate(ranges))
                pager = f'<nav class="pager" aria-label="{esc(t["records_pages"])}"><ol>{lis}</ol></nav>'
            where = (f'<p class="quiet pager">{esc(t["records_page_of"].format(i=i + 1, n=len(chunks), total=num(len(items), lang)))}</p>'
                     if len(chunks) > 1 else "")
            box = (f'<div class="filter" hidden><label for="filter">{esc(t["records_filter_all"])}</label>'
                   f'<input id="filter" type="search" autocomplete="off" data-count-template="{esc(t["filter_count"])}" '
                   f'data-lang="{lang}" data-index="{self.base}data/records-{lang}.json" data-limit="300" '
                   f'data-more="{esc(t["records_more"])}"><p id="filter-count" class="quiet" aria-live="polite">'
                   f'{esc(t["filter_count"].format(n=num(len(ch), lang)))}</p></div>')
            body = (f'<h1>{esc(t["records_title"])}</h1><p class="lede">{esc(t["records_intro"])}</p>' + box + where + pager
                    + f'<div class="table-wrap"><table class="list" data-filterable><caption class="sr">{esc(t["records_title"])}</caption><thead><tr>'
                    + "".join(f'<th scope="col">{esc(h)}</th>' for h in heads) + f'</tr></thead><tbody>{"".join(r for _, r in ch)}</tbody></table></div>'
                    + pager)
            title = t["records_title"] if i == 0 else f'{t["records_title"]} ({i + 1}/{len(chunks)})'
            crumbs = [(t["records_title"], self.url(lang, "records"))] if i else None
            self.write(page_url(lang, i), self.page(lang, title, body, alt=page_url(other, min(i, len(chunks) - 1)), section="records",
                                                    scripts=True, crumbs=crumbs))

    def legislation_page(self, lang: str) -> None:
        t = T[lang]
        c = self.counts()
        cards = [(self.url(lang, "acts"), t["nav"]["acts"], t["legislation_desc"]["acts"], t["explore_n"]["records"].format(n=num(c["acts"], lang))),
                 (self.url(lang, "regulations"), t["nav"]["regulations"], t["legislation_desc"]["regulations"], t["explore_n"]["records"].format(n=num(c["regs"], lang)))]
        body = (f'<h1>{esc(t["legislation_title"])}</h1><p class="lede">{esc(t["legislation_intro"])}</p>{self.card_list(cards)}'
                f'<p>{esc(t["legislation_topical"].format(n=num(self.topical(), lang)))} <a href="{self.url(lang, "categories")}">{esc(t["nav"]["categories"])}</a></p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "legislation"), self.page(lang, t["legislation_title"], body, alt=self.url(other, "legislation"), section="legislation"))

    # -- Across Canada: federal, municipal, comparison ---------------------------
    FEDERAL_KEY = ["CA/constitution/1982/charter/s15", "CA/act/H-6", "CA/act/A-0.6", "CA/act/E-5.401", "CA/act/O-3.01", "CA/act/U-2.2"]

    def federal_page(self, lang: str) -> None:
        t = T[lang]
        c = self.counts()
        consti = sum(1 for g in self.groups.values() if next(iter(g.values()))["type"] not in ("act", "regulation"))
        items = [x.format(acts=num(c["acts"], lang), regs=num(c["regs"], lang), versions=num(c["versions"], lang), consti=num(consti, lang),
                          topical=num(self.topical(), lang)) for x in t["federal_items"]]
        keys = []
        for canon in self.FEDERAL_KEY:
            if canon in self.groups:
                d, fallback = self.pick(canon, lang)
                keys.append(f'<li><a href="{self.doc_url(canon, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a></li>')
        links = [(self.url(lang, k), t["nav"][k]) for k in ("legislation", "constitution", "categories")]
        body = (f'<h1>{esc(t["across_federal_title"])}</h1><p class="lede">{esc(t["federal_intro"])}</p>'
                f'<h2>{esc(t["federal_held"])}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"
                f'<p class="quiet">{esc(t["federal_source"])}</p>'
                + (f'<h2>{esc(t["federal_key"])}</h2><ul>{"".join(keys)}</ul>' if keys else "")
                + '<p class="inline-links">' + " ".join(f'<a href="{h}">{esc(n)}</a>' for h, n in links) + "</p>")
        other = t["other_lang_code"]
        self.write(self.url(lang, "federal"), self.page(lang, t["across_federal_title"], body, alt=self.url(other, "federal"), section="federal"))

    def municipal_page(self, lang: str) -> None:
        t = T[lang]
        J = self.coverage["jurisdictions"]
        cities = [r for r in self.coverage["rows"] if r["level"] == "municipal"]
        status = lambda kind, val: f'<span class="cov cov-{val}">{esc(t[kind][val])}</span>'
        if cities:
            rows = "".join(f'<tr><th scope="row">{esc(r["municipality"])}</th><td><a href="{self.url(lang, "jurisdictions", r["jurisdiction"].lower())}">{esc(J[r["jurisdiction"]]["name_" + lang])}</a></td>'
                           f'<td><a href="{esc(r["url"])}">{esc(r["name_" + lang])}</a></td><td>{status("cov_access", r["access"])}</td>'
                           f'<td>{status("cov_terms", r["terms"])}</td><td>{esc(t["j_models"][r["model"]])}</td></tr>' for r in cities)
            table = (f'<div class="table-wrap"><table class="coverage"><caption class="sr">{esc(t["municipal_title"])}</caption><thead><tr>'
                     f'<th scope="col">{esc(t["col_city"])}</th><th scope="col">{esc(t["col_jurisdiction"])}</th><th scope="col">{esc(t["col_source"])}</th>'
                     f'<th scope="col">{esc(t["col_access"])}</th><th scope="col">{esc(t["col_terms"])}</th><th scope="col">{esc(t["cmp_model"])}</th></tr></thead><tbody>{rows}</tbody></table></div>')
        else:
            table = f'<p>{esc(t["municipal_none"])}</p>'
        body = (f'<h1>{esc(t["municipal_title"])}</h1><p class="lede">{esc(t["municipal_intro"])}</p>{table}<p class="quiet">{esc(t["municipal_next"])}</p>'
                f'<p><a href="{self.url(lang, "coverage")}">{esc(t["nav"]["coverage"])}</a></p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "municipal"), self.page(lang, t["municipal_title"], body, alt=self.url(other, "municipal"), section="municipal"))

    def comparison_page(self, lang: str) -> None:
        t = T[lang]
        J, rows, linked = self.coverage["jurisdictions"], self.coverage["rows"], self.coverage.get("linked", [])
        legis = {r["jurisdiction"]: r for r in rows if r["level"] != "municipal"}
        status = lambda kind, val: f'<span class="cov cov-{val}">{esc(t[kind][val])}</span>'
        none = f'<span class="quiet">{esc(t["cmp_not_listed"])}</span>'

        def find(code, test):
            hits = [r for r in linked if r["jurisdiction"] == code and test(r)]
            return "<br>".join(f'<a href="{esc(r["url"])}"{"" if r.get("title_" + lang) else " lang=\"en\""}>{esc(r.get("title_" + lang) or r["title_en"])}</a>' for r in hits) or none
        is_hr = lambda r: r["kind"] == "act" and "human rights" in r["title_en"].lower()
        is_acc = lambda r: r["kind"] == "act" and "accessib" in r["title_en"].lower()
        is_agency = lambda r: r["kind"] != "act"

        def fed_law(canon):
            if canon not in self.groups:
                return none
            d, fallback = self.pick(canon, lang)
            return f'<a href="{self.doc_url(canon, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
        body_rows = [f'<tr><th scope="row"><a href="{self.url(lang, "federal")}">{esc(J["CA"]["name_" + lang])}</a></th><td>{fed_law("CA/act/H-6")}</td>'
                     f'<td>{fed_law("CA/act/A-0.6")}</td><td>{none}</td><td>{status("cov_access", "ok")}</td><td>{esc(t["j_models"]["A"])}</td></tr>']
        for code in [c for c in J if J[c]["level"] in ("provincial", "territorial")]:
            lr = legis.get(code) or {"access": "unavailable", "model": "D"}
            body_rows.append(f'<tr><th scope="row"><a href="{self.url(lang, "jurisdictions", code.lower())}">{esc(J[code]["name_" + lang])}</a></th>'
                             f'<td>{find(code, is_hr)}</td><td>{find(code, is_acc)}</td><td>{find(code, is_agency)}</td>'
                             f'<td>{status("cov_access", lr["access"])}</td><td>{esc(t["j_models"][lr["model"]])}</td></tr>')
        heads = [t["col_jurisdiction"], t["cmp_hr"], t["cmp_acc"], t["cmp_agency"], t["cmp_access"], t["cmp_model"]]
        body = (f'<h1>{esc(t["comparison_title"])}</h1><p class="lede">{esc(t["comparison_intro"])}</p>'
                f'<div class="table-wrap"><table class="coverage compare"><caption class="sr">{esc(t["comparison_title"])}</caption><thead><tr>'
                + "".join(f'<th scope="col">{esc(h)}</th>' for h in heads) + f'</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>'
                f'<p class="quiet">{esc(t["cmp_note"])}</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "comparison"), self.page(lang, t["comparison_title"], body, alt=self.url(other, "comparison"), section="comparison"))

    # -- Progress and gaps: commitments, change, unresolved ----------------------
    def commitments_page(self, lang: str) -> None:
        t = T[lang]
        laws = set().union(*self.category_members().values()) if self.category_members() else set()
        acts = sorted((c for c in laws if next(iter(self.groups[c].values()))["type"] == "act"), key=lambda c: sort_key(self.pick(c, lang)[0]["title"]))
        items, missing = [], 0
        if self.text:
            for c in acts:
                d, fallback = self.pick(c, lang)
                facts = self.law_facts(c, d)
                if not facts["purpose"]:
                    missing += 1
                    continue
                label, text = facts["purpose"]
                text_url = self.doc_url(c, lang, TEXT[lang])
                chips = " ".join(f'<a class="cat-chip {self.cat_class(x)}" href="{self.url(lang, "categories", x.lower())}">{esc(self.taxonomy[x][lang])}</a>'
                                 for x in self.cats.get(c) or [] if x in self.taxonomy)
                year = self.enacted_year(d)
                items.append(f'<li class="commitment" data-search="{esc(sort_key(d["title"] + " " + text))}"><h2 class="h3"><a href="{self.doc_url(c, lang)}"'
                             f'{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>{f" <span class=\"quiet\">{year}</span>" if year else ""}</h2>'
                             f'<p class="chips">{chips}</p><blockquote class="purpose" lang="{d["lang"]}"><p>{esc(text)}</p></blockquote>'
                             f'<p class="card-note"><a href="{text_url}#s-{esc(label)}">{esc(t["commit_cite"].format(label=label))}</a></p></li>')
        body = f'<h1>{esc(t["commit_title"])}</h1><p class="lede">{esc(t["commit_intro"])}</p>'
        if items:
            body += self.filter_box(lang, len(items)) + f'<ul class="commitments" data-filterable>{"".join(items)}</ul>'
            if missing:
                body += f'<p class="quiet">{esc(t["commit_missing"].format(n=num(missing, lang)))}</p>'
        else:
            body += f'<p class="quiet">{esc(t["commit_notext"])}</p>'
        other = t["other_lang_code"]
        self.write(self.url(lang, "commitments"), self.page(lang, t["commit_title"], body, alt=self.url(other, "commitments"), section="commitments", scripts=bool(items)))

    def change_page(self, lang: str) -> None:
        t = T[lang]
        entries, _ = self.history_entries()
        by: dict[int, Counter] = {}
        for e in entries:
            by.setdefault(e["year"] // 10 * 10, Counter())[{"act": "acts", "amended": "versions"}.get(e["kind"], "other")] += 1
        versions = [e["year"] for e in entries if e["kind"] == "amended"]
        first = min(versions) if versions else self.today.year
        suffix = "s" if lang == "en" else ""
        top = max((max(cn.values()) for cn in by.values()), default=1) or 1
        cell = lambda n: (f'<td class="num"><span class="mini-bar" style="width:{60 * n / top:.0f}px" aria-hidden="true"></span> {num(n, lang)}</td>' if n
                          else '<td class="num quiet">0</td>')
        rows = "".join(f'<tr><th scope="row"><a href="{self.url(lang, "timeline")}#d{dec}">{dec}{suffix}</a></th>{cell(cn["acts"])}{cell(cn["versions"])}{cell(cn["other"])}</tr>'
                       for dec, cn in sorted(by.items()))
        heads = [t["change_col_decade"], t["change_col_acts"], t["change_col_versions"], t["change_col_other"]]
        body = (f'<h1>{esc(t["change_title"])}</h1><p class="lede">{esc(t["change_intro"].format(first=first))}</p>'
                f'<div class="table-wrap"><table class="list change"><caption class="sr">{esc(t["change_title"])}</caption><thead><tr>'
                + "".join(f'<th scope="col">{esc(h)}</th>' for h in heads) + f'</tr></thead><tbody>{rows}</tbody></table></div>'
                f'{self.grounds_timeline(lang)}'
                f'<h2>{esc(t["change_figures"])}</h2>{self.category_decades(lang)}'
                f'<p><a href="{self.url(lang, "timeline")}">{esc(t["timeline_all"])}</a></p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "change"), self.page(lang, t["change_title"], body, alt=self.url(other, "change"), section="change"))

    GROUNDS_ACT = "CA/act/H-6"
    GROUNDS_SECTION = "3"

    @staticmethod
    def grounds_list(section_text: str, lang: str) -> list[str] | None:
        """The prohibited grounds named in subsection 3(1) of the Canadian Human Rights Act, as written."""
        text = re.sub(r"\s+", " ", section_text)
        head = r"prohibited grounds of discrimination are (.*?)\.(?: |$)" if lang == "en" else r"ceux qui sont fondés sur (.*?)\.(?: |$)"
        m = re.search(head, text)
        if not m:
            return None
        last = " and " if lang == "en" else " ou "
        body = m.group(1)
        if last in body:
            i = body.rfind(last)
            body = body[:i] + ", " + body[i + len(last):]
        return [g.strip() for g in body.split(", ") if g.strip()]

    def grounds_timeline(self, lang: str) -> str:
        """When each ground entered the list in s. 3(1), read from the stored versions' own text."""
        t = T[lang]
        if not self.text or self.GROUNDS_ACT not in self.groups:
            return ""
        d, fallback = self.pick(self.GROUNDS_ACT, lang)
        if fallback:
            return ""
        steps, prev, first_v = [], None, None
        for v in d.get("versions") or []:
            if not v.get("file") or not v["file"].endswith(".xml"):
                continue
            try:
                secs = {k: txt for k, _, txt in cmp.sections((self.data_root / v["file"]).read_bytes())}
            except (OSError, ValueError, SyntaxError) as exc:
                self.problems.append(f"grounds {d['lang']} v{v['n']}: {exc}")
                return ""
            grounds = self.grounds_list(secs.get(self.GROUNDS_SECTION, ""), lang)
            if grounds is None:
                self.problems.append(f"grounds {d['lang']} v{v['n']}: list of grounds not found in s. {self.GROUNDS_SECTION}")
                return ""
            if prev is None:
                first_v, prev = v, grounds
                continue
            added = [g for g in grounds if g not in prev]
            removed = [g for g in prev if g not in grounds]
            if added or removed:
                steps.append((v, added, removed))
            prev = grounds
        if first_v is None:
            return ""
        when = lambda v: (f'{t["on_or_before"]} ' if v.get("precision") == "on_or_before" else "") + fmt_date(v.get("from"), lang)
        act_url = self.doc_url(self.GROUNDS_ACT, lang)
        pairs = self.comparable(d)
        items = []
        for v, added, removed in steps:
            if len(added) == 1 and len(removed) == 1:
                what = t["grounds_reworded"].format(old=removed[0], new=added[0])
            else:
                parts = [t["grounds_added"].format(g=g) for g in added] + [t["grounds_removed"].format(g=g) for g in removed]
                what = " ".join(parts)
            link = (f' <a class="quiet" href="{self.doc_url(self.GROUNDS_ACT, lang, CHANGES[lang] + "/" + str(v["n"]))}">{esc(t["grounds_see_change"])}</a>'
                    if v["n"] in pairs else "")
            items.append(f'<li><span class="later-year">{esc(when(v))}</span> {esc(what)}{link}</li>')
        start = ", ".join(self.grounds_list(
            {k: txt for k, _, txt in cmp.sections((self.data_root / first_v["file"]).read_bytes())}.get(self.GROUNDS_SECTION, ""), lang) or [])
        return (f'<h2 id="grounds">{esc(t["grounds_heading"])}</h2>'
                f'<p>{esc(t["grounds_intro"].format(date=when(first_v)))}</p>'
                f'<p class="quiet">{esc(t["grounds_start"].format(grounds=start))}</p>'
                f'<ol class="later">{"".join(items)}</ol>'
                f'<p class="quiet">{esc(t["grounds_limit"])} <a href="{act_url}">{esc(t["grounds_act_link"].format(title=d["title"]))}</a></p>')

    def unresolved_page(self, lang: str) -> None:
        t = T[lang]
        out = [f'<h1>{esc(t["unres_title"])}</h1><p class="lede">{esc(t["unres_intro"])}</p>',
               f'<h2>{esc(t["unres_questions"])}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in t["unres_q_items"]) + "</ul>"]
        if self.coverage:
            J = self.coverage["jurisdictions"]
            name = lambda r: (r["municipality"] + f' ({J[r["jurisdiction"]]["name_" + lang]})') if r["level"] == "municipal" else J[r["jurisdiction"]]["name_" + lang]
            rows = self.coverage["rows"]
            blocked = [name(r) for r in rows if r["access"] == "blocked"]
            unavailable = [name(r) for r in rows if r["access"] == "unavailable"]
            items = []
            if blocked:
                items.append(t["unres_blocked"].format(names=", ".join(blocked)))
            if unavailable:
                items.append(t["unres_unavailable"].format(names=", ".join(unavailable)))
            items.append(t["unres_terms"].format(n=num(sum(r["terms"] != "read" for r in rows), lang), total=num(len(rows), lang)))
            out.append(f'<h2>{esc(t["unres_sources"])}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"
                       f'<p><a href="{self.url(lang, "coverage")}">{esc(t["nav"]["coverage"])}</a></p>')
        out.append(f'<h2>{esc(t["unres_missing"])}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in t["unres_missing_items"]) + "</ul>")
        empty = []
        for canon, prof in self.profiles.items():
            if canon not in self.groups:
                continue
            d, fallback = self.pick(canon, lang)
            law = f'<a href="{self.doc_url(canon, lang)}"{" lang=\"" + d["lang"] + "\"" if fallback else ""}>{esc(d["title"])}</a>'
            for sec in prof["sections"]:
                if not sec.get("items"):
                    empty.append(esc(t["unres_empty_item"]).replace("{law}", law).replace("{section}", esc(sec["heading"][lang])))
        if empty:
            out.append(f'<h2>{esc(t["unres_empty"])}</h2><ul>' + "".join(f"<li>{x}</li>" for x in empty) + "</ul>")
        suggest = f' <a href="{self.url(lang, "report")}">{esc(t["nav"]["report"])}</a>' if self.nav_available("report") else ""
        out.append(f'<p>{esc(t["contribute"])}{suggest}</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "unresolved"), self.page(lang, t["unres_title"], "".join(out), alt=self.url(other, "unresolved"), section="unresolved"))

    # -- Research: data; About: editorial principles ----------------------------
    def write_data(self) -> list[tuple[str, int]]:
        """The site's lists as plain files under data/; returns (name, size in bytes)."""
        import csv, io
        folder = self.out / "data"
        folder.mkdir(parents=True, exist_ok=True)
        files = {}
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["id", "kind", "title_en", "title_fr", "year", "versions", "topics", "page_en", "page_fr"])
        for c in sorted(self.groups):
            g = self.groups[c]
            d = next(iter(g.values()))
            w.writerow([c, d["type"], (g.get("en") or {}).get("title", ""), (g.get("fr") or {}).get("title", ""), self.record_year(d) or "",
                        len(d.get("versions") or []), ";".join(x for x in self.cats.get(c) or [] if x in self.taxonomy),
                        self.doc_url(c, "en"), self.doc_url(c, "fr")])
        files["records.csv"] = buf.getvalue()
        recs = []
        for c in sorted(self.groups):
            g = self.groups[c]
            d = next(iter(g.values()))
            m = d.get("meta") or {}
            r = {"id": c, "kind": d["type"], "title": {l: g[l]["title"] for l in LANGS if l in g}, "year": self.record_year(d),
                 "categories": [x for x in self.cats.get(c) or [] if x in self.taxonomy], "versions": len(d.get("versions") or []),
                 "page": {l: self.absolute(self.doc_url(c, l)) for l in LANGS}}
            for k in ("citation", "summary", "later", "summary_checked_on", "categories_approved_on"):
                if m.get(k):
                    r[k] = m[k]
            if m.get("cited_source"):
                r["cited_source"] = m["cited_source"].get("url")
            if self.related.get(c):
                r["related"] = sorted(self.related[c])
            recs.append(r)
        files["records.json"] = json.dumps({"built": self.today.isoformat(), "licence": "Project data: CC BY 4.0. Each law keeps its source's terms (TERMS.md).",
                                            "records": recs}, ensure_ascii=False, indent=1) + "\n"
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["code", "name_en", "name_fr", "records"])
        members = self.category_members()
        for code, names in self.taxonomy.items():
            w.writerow([code, names["en"], names["fr"], len(members.get(code) or [])])
        files["topics.csv"] = buf.getvalue()
        if self.coverage:
            from . import coverage as cov
            for name, src in (("coverage.csv", cov.REGISTER), ("linked-records.csv", cov.EXTERNAL), ("canada-map.json", cov.MAP)):
                if src.exists():
                    files[name] = src.read_text(encoding="utf-8")
        out = []
        for name, content in files.items():
            (folder / name).write_text(content, encoding="utf-8")
            out.append((name, len(content.encode("utf-8"))))
        return out

    def data_page(self, lang: str, files: list[tuple[str, int]]) -> None:
        t = T[lang]
        size = lambda n: f"{num(max(1, round(n / 1024)), lang)} {'KB' if lang == 'en' else 'ko'}"
        rows = "".join(f'<tr><th scope="row"><a href="{self.base}data/{name}" download>{esc(name)}</a></th><td>{esc(t["data_files"].get(name, ""))}</td>'
                       f'<td class="num">{esc(size(n))}</td></tr>' for name, n in files)
        body = (f'<h1>{esc(t["data_title"])}</h1><p class="lede">{esc(t["data_intro"])}</p>'
                f'<div class="table-wrap"><table class="list"><caption class="sr">{esc(t["data_title"])}</caption><thead><tr><th scope="col">{esc(t["data_col_file"])}</th>'
                f'<th scope="col">{esc(t["data_col_what"])}</th><th scope="col">{esc(t["data_col_size"])}</th></tr></thead><tbody>{rows}</tbody></table></div>'
                f'<p class="quiet">{esc(t["data_note"])}</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "data"), self.page(lang, t["data_title"], body, alt=self.url(other, "data"), section="data"))

    def cite_page(self, lang: str) -> None:
        t = T[lang]
        other = t["other_lang_code"]
        built = fmt_date(self.today.isoformat(), lang)
        home = self.absolute(self.url(lang))
        sample = next((c for c in ("CA/act/H-6", "CA/act/A-0.6") if c in self.groups), next(iter(self.groups), None))
        page_ex = ""
        if sample:
            d, _ = self.pick(sample, lang)
            page_ex = t["cite_format_page"].format(title=d["title"], url=self.absolute(self.doc_url(sample, lang)), built=built, accessed=t["cite_accessed"])
        data_ex = t["cite_format_data"].format(file="records.csv", url=self.absolute(self.base + "data/records.csv"), built=built)
        body = (f'<h1>{esc(t["cite_title"])}</h1><p class="lede">{esc(t["cite_intro"])}</p>'
                f'<h2>{esc(t["cite_site_h"])}</h2><p class="cite-example">{esc(t["cite_format_site"].format(url=home, accessed=t["cite_accessed"]))}</p>'
                f'<h2>{esc(t["cite_page_h"])}</h2>' + (f'<p class="cite-example">{esc(page_ex)}</p>' if page_ex else "") + f'<p>{esc(t["cite_page_p"])}</p>'
                f'<h2>{esc(t["cite_law_h"])}</h2><p>{esc(t["cite_law_p"])}</p>'
                f'<h2>{esc(t["cite_data_h"])}</h2><p class="cite-example">{esc(data_ex)}</p><p>{esc(t["cite_data_p"])} '
                f'<a href="{self.url(lang, "data")}">{esc(t["nav"]["data"])}</a></p>'
                f'<p class="quiet">{esc(t["cite_changes"])}</p>')
        self.write(self.url(lang, "cite"), self.page(lang, t["cite_title"], body, alt=self.url(other, "cite"), section="cite"))

    FEED_SIZE = 60

    def feed_items(self, lang: str, entries: list[dict]) -> list[dict]:
        """Newest first: curated records (dated when first read), research profiles, and new versions of laws with a topic."""
        t = T[lang]
        today = self.today.isoformat()
        items = []
        for c, g in self.groups.items():
            d, _ = self.pick(c, lang)
            m = d.get("meta") or {}
            if d["type"] in CURATED_TYPES and m.get("evidence"):
                day = min(str(e.get("read_on") or today) for e in m["evidence"])
                items.append({"date": day, "url": self.doc_url(c, lang), "title": t["feed_new_record"].format(title=d["title"]),
                              "summary": (m.get("summary") or {}).get(lang) or "", "key": f"record:{c}"})
        for c, prof in self.profiles.items():
            if c in self.groups and self.text:
                d, _ = self.pick(c, lang)
                items.append({"date": str(prof["written"]), "url": self.doc_url(c, lang) + "#profile",
                              "title": t["feed_profile"].format(title=d["title"]), "summary": "", "key": f"profile:{c}"})
        for e in entries:
            if e["kind"] == "amended" and e["date"] <= today:
                d, _ = self.pick(e["canonical"], lang)
                items.append({"date": e["date"], "url": self.doc_url(e["canonical"], lang),
                              "title": t["feed_version"].format(title=d["title"]), "summary": "", "key": f"version:{e['canonical']}:{e['n']}"})
        items.sort(key=lambda x: (x["date"], x["key"]), reverse=True)
        return items[:self.FEED_SIZE]

    def feed(self, lang: str, entries: list[dict]) -> None:
        t = T[lang]
        other = t["other_lang_code"]
        items = self.feed_items(lang, entries)
        lis = "".join(f'<li><time datetime="{esc(i["date"][:10])}">{esc(fmt_date(i["date"][:10], lang))}</time> '
                      f'<a href="{i["url"]}">{esc(i["title"])}</a>' + (f'<br><span class="quiet">{esc(i["summary"])}</span>' if i["summary"] else "") + "</li>"
                      for i in items)
        body = (f'<h1>{esc(t["feed_title"])}</h1><p class="lede">{esc(t["feed_intro"])}</p>'
                f'<p><a href="{self.base}{lang}/feed.xml">{esc(t["feed_link"])}</a></p><ul class="latest">{lis}</ul>')
        self.write(self.url(lang, "feed"), self.page(lang, t["feed_title"], body, alt=self.url(other, "feed"), section="feed"))
        x = lambda v: html.escape(str(v), quote=True)
        self_url = self.absolute(f"{self.base}{lang}/feed.xml")
        updated = (items[0]["date"][:10] if items else self.today.isoformat()) + "T00:00:00Z"
        atom = [f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{lang}">',
                f'<title>{x(t["site"])}: {x(t["feed_title"])}</title>', f'<id>{x(self_url)}</id>',
                f'<link rel="self" href="{x(self_url)}"/>', f'<link href="{x(self.absolute(self.url(lang, "feed")))}"/>',
                f'<updated>{updated}</updated>', f'<author><name>{x(t["site"])}</name></author>']
        for i in items:
            link = self.absolute(i["url"])
            atom.append(f'<entry><title>{x(i["title"])}</title><link href="{x(link)}"/><id>{x(self_url)}#{x(i["key"])}</id>'
                        f'<updated>{i["date"][:10]}T00:00:00Z</updated>' + (f'<summary>{x(i["summary"])}</summary>' if i["summary"] else "") + '</entry>')
        atom.append("</feed>\n")
        (self.out / lang).mkdir(parents=True, exist_ok=True)
        (self.out / lang / "feed.xml").write_text("\n".join(atom), encoding="utf-8")

    def principles_page(self, lang: str) -> None:
        t = T[lang]
        items = "".join(f'<li><h2 class="h3">{esc(h)}</h2><p>{esc(p)}</p></li>' for h, p in t["principles"])
        body = f'<h1>{esc(t["principles_title"])}</h1><p class="lede">{esc(t["principles_intro"])}</p><ol class="gap-qs principles">{items}</ol>'
        other = t["other_lang_code"]
        self.write(self.url(lang, "principles"), self.page(lang, t["principles_title"], body, alt=self.url(other, "principles"), section="principles"))

    def category_decades(self, lang: str) -> str:
        """Acts per category and decade, as a table whose cells hold a dot in the category's colour."""
        t = T[lang]
        counts: dict[str, Counter] = {}
        for canonical, codes in self.cats.items():
            d = next(iter(self.groups[canonical].values()))
            if d["type"] != "act" or not (y := self.enacted_year(d)):
                continue
            for c in codes:
                counts.setdefault(c, Counter())[y // 10 * 10] += 1
        if not counts:
            return ""
        decades = list(range(min(min(c) for c in counts.values()), self.today.year // 10 * 10 + 10, 10))
        top = max(n for c in counts.values() for n in c.values())
        suffix = "s" if lang == "en" else ""
        head = "".join(f'<th scope="col">{dec}{suffix}</th>' for dec in decades)
        rows = []
        for code, names in self.taxonomy.items():
            if code not in counts:
                continue
            cells = []
            for dec in decades:
                n = counts[code].get(dec, 0)
                if n:
                    size = 6 + 22 * (n / top) ** 0.5
                    cells.append(f'<td><span class="dot" style="width:{size:.0f}px;height:{size:.0f}px" aria-hidden="true"></span>{n}</td>')
                else:
                    cells.append('<td><span class="sr">0</span></td>')
            rows.append(f'<tr class="{self.cat_class(code)}"><th scope="row"><a class="cat-chip" href="{self.url(lang, "categories", code.lower())}">'
                        f'{esc(names[lang])}</a></th>{"".join(cells)}</tr>')
        return (f'<h2 id="categories">{esc(t["cat_timeline_title"])}</h2><p>{esc(t["cat_timeline_intro"])}</p>'
                f'<div class="table-wrap"><table class="cat-decades"><caption class="sr">{esc(t["cat_timeline_title"])}</caption>'
                f'<thead><tr><th scope="col">{esc(t["category"])}</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')

    # -- images and the history of rights ------------------------------------
    def image_for(self, canonical: str, lang: str) -> dict | None:
        mine = [i for i in self.images if i["canonical"] == canonical]
        return next((i for i in mine if i.get("lang") == lang), None) or next((i for i in mine if not i.get("lang")), None)

    def figure(self, img: dict, lang: str) -> str:
        t = T[lang]
        w, h = jpeg_size(self.images_dir / img["file"])
        lic = img["licence"]
        lic_html = (esc(t["public_domain"]) if lic.lower() == "public domain"
                    else f'<a href="{esc(img["licence_url"])}">{esc(lic)}</a>' if img.get("licence_url") else esc(lic))
        return (f'<figure class="law-image"><img src="{self.base}assets/history/{esc(img["file"])}" alt="{esc(img["alt"][lang])}" '
                f'width="{w}" height="{h}" loading="lazy" decoding="async">'
                f'<figcaption><span class="cap">{esc(img["caption"][lang])}.</span> {esc(t["img_source"])} {esc(img["author"][lang])}, {lic_html}, '
                f'{esc(t["img_via"])} <a href="{esc(img["source_url"])}">Wikimedia Commons</a>.</figcaption></figure>')

    def history_entries(self) -> tuple[list[dict], int]:
        """Everything with a date, in order: Acts with categories, later versions of those Acts, and the constitutional
        and court records. Returns (entries, Acts with categories but no year)."""
        entries, missing = [], 0
        for canonical, g in self.groups.items():
            d = next(iter(g.values()))
            kind = {"act": "act", "constitutional_provision": "constitution", "constitutional_amendment": "constitution",
                    "court_decision": "decision", "tribunal_decision": "decision", "international_convention": "convention",
                    "historical_policy": "historical"}.get(d["type"])
            if not kind:
                continue
            codes = [c for c in self.cats.get(canonical) or [] if c in self.taxonomy]
            if kind == "act":
                if not codes:
                    continue
                y = self.enacted_year(d)
                if not y:
                    missing += 1
                    continue
                day = (d.get("meta") or {}).get("enacted_on")
                entries.append({"canonical": canonical, "kind": "act", "date": day or str(y), "year": y, "codes": codes})
                versions = d.get("versions") or []
                for v in versions[1:]:
                    if v.get("from"):
                        entries.append({"canonical": canonical, "kind": "amended", "date": str(v["from"])[:10],
                                        "year": int(str(v["from"])[:4]), "codes": codes, "n": v["n"]})
            else:
                first = next((v.get("from") for v in d.get("versions") or [] if v.get("from")), None)
                m = re.search(r"/(1[89]\d\d|20\d\d)(/|$)", canonical)
                if not first and not m:
                    continue
                date_s = str(first)[:10] if first else m.group(1)
                entries.append({"canonical": canonical, "kind": kind, "date": date_s, "year": int(date_s[:4]), "codes": codes})
        entries.sort(key=lambda e: (e["date"].ljust(10, "0"), e["kind"] != "act", e["canonical"]))
        return entries, missing

    def history(self, lang: str) -> str:
        t = T[lang]
        entries, missing = self.history_entries()
        if not entries:
            return ""
        suffix = "s" if lang == "en" else ""
        decades = sorted({e["year"] // 10 * 10 for e in entries})
        kinds_present = [k for k in ("historical", "act", "amended", "constitution", "decision", "convention") if any(e["kind"] == k for e in entries)]
        opts = lambda pairs: "".join(f'<option value="{esc(v)}">{esc(x)}</option>' for v, x in pairs)
        filters = (f'<form class="history-filters" hidden aria-label="{esc(t["f_label"])}">'
                   f'<label>{esc(t["f_decade"])}<select name="decade"><option value="">{esc(t["f_all_decades"])}</option>'
                   + opts((str(dec), f"{dec}{suffix}") for dec in decades) + '</select></label>'
                   f'<label>{esc(t["f_category"])}<select name="category"><option value="">{esc(t["f_all_categories"])}</option>'
                   + opts((c, n[lang]) for c, n in self.taxonomy.items() if any(c in e["codes"] for e in entries)) + '</select></label>'
                   f'<label>{esc(t["f_kind"])}<select name="kind"><option value="">{esc(t["f_all_kinds"])}</option>'
                   + opts((k, t["f_kinds"][k]) for k in kinds_present) + '</select></label>'
                   f'<label>{esc(t["f_search"])}<input type="search" name="q" autocomplete="off"></label>'
                   f'<label class="check"><input type="checkbox" name="compact"> {esc(t["f_compact"])}</label>'
                   f'<button type="button">{esc(t["f_reset"])}</button>'
                   f'<p id="history-count" class="quiet" aria-live="polite" data-template="{esc(t["history_count"])}" data-template-one="{esc(t["history_count_one"])}">'
                   f'{esc(t["history_count"].format(n=num(len(entries), lang)))}</p></form>')
        # decade strip: one bar per decade, stacked by each entry's first category; a link to the decade without the script
        per = {dec: Counter((e["codes"][0] if e["codes"] else "") for e in entries if e["year"] // 10 * 10 == dec) for dec in decades}
        top = max(sum(c.values()) for c in per.values())
        order = [c for c in self.taxonomy if any(c in p for p in per.values())] + ([""] if any("" in p for p in per.values()) else [])
        bars = []
        for dec in range(decades[0], decades[-1] + 10, 10):
            if dec not in per:   # an empty decade still takes its place, so gaps in the record show
                bars.append(f'<li class="none"><span class="bar-n" aria-hidden="true">0</span><span class="track"></span>'
                            f'<span class="bar-dec">{dec}</span></li>')
                continue
            n = sum(per[dec].values())
            segs = "".join(f'<span class="seg {self.cat_class(c) if c else "seg-none"}" data-cat="{c}" style="flex-grow:{per[dec].get(c, 0)}"></span>'
                           for c in order)
            label = (t["strip_bar_one"] if n == 1 else t["strip_bar"]).format(dec=f"{dec}{suffix}", n=num(n, lang))
            bars.append(f'<li><a href="#d{dec}" data-decade="{dec}" data-dec-label="{dec}{suffix}" aria-label="{esc(label)}">'
                        f'<span class="bar-n" aria-hidden="true">{esc(num(n, lang))}</span>'
                        f'<span class="track"><span class="dbar" style="height:{max(4, round(100 * n / top))}%">{segs}</span></span>'
                        f'<span class="bar-dec" aria-hidden="true">{dec}</span></a></li>')
        strip = (f'<nav class="decade-strip" aria-label="{esc(t["strip_label"])}" data-label="{esc(t["strip_bar"])}" data-label-one="{esc(t["strip_bar_one"])}">'
                 f'<p class="strip-hint quiet" hidden>{esc(t["strip_hint"])}</p>'
                 f'<ol>{"".join(bars)}</ol></nav>')
        groups = []
        for dec in decades:
            items = []
            for e in (x for x in entries if x["year"] // 10 * 10 == dec):
                d, fallback = self.pick(e["canonical"], lang)
                m = d.get("meta") or {}
                when = fmt_date(e["date"], lang) if len(e["date"]) == 10 else e["date"]
                link = self.doc_url(e["canonical"], lang)
                hl = f' lang="{d["lang"]}"' if fallback else ""
                cls = self.cat_class(e["codes"][0]) if e["codes"] else ""
                parts = [f'<p class="ev-date">{esc(when)}</p>', f'<h3><a href="{link}"{hl}>{esc(d["title"])}</a></h3>',
                         f'<p class="ev-kind">{esc(t["ev_kinds"][e["kind"]])}</p>']
                if e["kind"] == "amended":
                    text = esc(t["ev_new_version"].format(n=e["n"]))
                    if e["n"] in self.comparable(d):
                        text += f' <a href="{self.doc_url(e["canonical"], lang, CHANGES[lang] + "/" + str(e["n"]))}">{esc(t["ev_see_changes"])}</a>'
                    parts.append(f"<p>{text}</p>")
                else:
                    long = m.get("long_title") or self.citation(m, lang)
                    if long and long != d["title"] and long not in d["title"]:
                        parts.append(f'<p class="ev-long" lang="{d["lang"]}">{esc(long)}</p>')
                    if summary := (m.get("summary") or {}).get(lang):
                        parts.append(f'<p class="ev-summary">{esc(summary)}</p>')
                    if e["codes"]:
                        parts.append('<ul class="cat-list">' + "".join(
                            f'<li><a class="cat-chip {self.cat_class(c)}" href="{self.url(lang, "categories", c.lower())}">{esc(self.taxonomy[c][lang])}</a></li>'
                            for c in e["codes"]) + "</ul>")
                    if img := self.image_for(e["canonical"], lang):
                        parts.append(self.figure(img, lang))
                items.append(f'<li class="ev {cls}" data-decade="{dec}" data-cats="{" ".join(e["codes"])}" data-kind="{e["kind"]}">'
                             + "".join(parts) + "</li>")
            groups.append(f'<li class="decade" id="d{dec}"><h2>{dec}{suffix}</h2><ol>{"".join(items)}</ol></li>')
        notes = [t["history_nocat"]] + ([t["history_missing"].format(n=num(missing, lang))] if missing else [])
        return (f'<p class="lede">{esc(t["history_intro"])}</p>'
                f'<p>{esc(t["history_scope"])} <a href="{self.url(lang, "methods")}">{esc(t["methods_title"])}</a>.</p>'
                + "".join(f'<p class="quiet">{esc(n)}</p>' for n in notes)
                + strip + filters + f'<p class="history-empty" hidden>{esc(t["history_empty"])}</p>'
                + f'<ol class="history">{"".join(groups)}</ol>')

    def timeline(self, lang: str) -> None:
        t = T[lang]
        decades, missing = Counter(), 0
        for g in self.groups.values():
            d = next(iter(g.values()))
            if d["type"] != "act":
                continue
            if y := self.enacted_year(d):
                decades[y // 10 * 10] += 1
            else:
                missing += 1
        if not decades:
            return
        first, last = min(decades), self.today.year // 10 * 10
        all_decades = list(range(first, last + 10, 10))
        top = max(decades.values())
        w, h, bar = 1000, 260, 1000 / len(all_decades)
        bars, labels = [], []
        for i, dec in enumerate(all_decades):
            n = decades.get(dec, 0)
            bh = 200 * n / top
            bars.append(f'<rect x="{i * bar + 2:.1f}" y="{220 - bh:.1f}" width="{bar - 4:.1f}" height="{bh:.1f}" class="bar"/>')
            if i % 2 == 0:
                labels.append(f'<text x="{i * bar + bar / 2:.1f}" y="240" text-anchor="middle" class="axis">{dec}</text>')
        rows = "".join(f'<tr><th scope="row">{dec}{"s" if lang == "en" else ""}</th><td>{decades.get(dec, 0)}</td></tr>' for dec in all_decades)
        history = self.history(lang)
        body = f"""<h1>{esc(t["timeline_title"])}</h1>
{history}
<h2 id="figures">{esc(t["figures_title"])}</h2>
<p>{esc(t["timeline_intro"])}</p>
{f'<p>{esc(t["timeline_missing"].format(n=num(missing, lang)))}</p>' if missing else ""}
<figure class="chart"><svg viewBox="0 0 {w} {h}" aria-hidden="true" focusable="false">{"".join(bars)}<line x1="0" x2="{w}" y1="220" y2="220" class="base"/>{"".join(labels)}</svg>
<figcaption><a href="#decades">{esc(t["chart_table"])}</a></figcaption></figure>
<div class="table-wrap"><table id="decades" class="narrow"><caption>{esc(t["figures_caption"])}</caption><thead><tr><th scope="col">{esc(t["decade"])}</th><th scope="col">{esc(t["acts_count"])}</th></tr></thead><tbody>{rows}</tbody></table></div>
{self.category_decades(lang)}"""
        other = t["other_lang_code"]
        self.write(self.url(lang, "timeline"), self.page(lang, t["timeline_title"], body, alt=self.url(other, "timeline"), section="timeline",
                                                         scripts="history.js" if history else False))

    def sources_page(self, lang: str) -> None:
        t = T[lang]
        used = {s["source_id"] for g in self.groups.values() for d in g.values() for s in d.get("sources") or []}
        used |= {"justice-laws"}
        rows = "".join(f'<tr><th scope="row" lang="en"><a href="{esc(s["url"])}">{esc(s["name"])}</a></th><td lang="en">{esc(s["institution"])}</td>'
                       f'<td lang="en">{esc(s["licence"])}</td></tr>' for s in self.sources if s["id"] in used and s.get("url"))
        body = (f'<h1>{esc(t["sources_title"])}</h1><p class="lede">{esc(t["sources_intro"])}</p>'
                f'<div class="table-wrap"><table><caption class="sr">{esc(t["sources_title"])}</caption><thead><tr><th scope="col">{esc(t["col_title"])}</th>'
                f'<th scope="col">{esc(t["institution"])}</th><th scope="col">{esc(t["licence"])}</th></tr></thead><tbody>{rows}</tbody></table></div>'
                f'<p>{esc(t["not_shown"])}</p>' + self.image_credits(lang) + self.map_credit(lang))
        other = t["other_lang_code"]
        self.write(self.url(lang, "sources"), self.page(lang, t["sources_title"], body, alt=self.url(other, "sources"), section="sources"))

    def map_credit(self, lang: str) -> str:
        m = (self.coverage or {}).get("map")
        if not m:
            return ""
        t = T[lang]
        return (f'<h2 id="map">{esc(t["map_sources_h"])}</h2><p>{esc(t["map_sources"])} '
                f'<a href="{esc(m["source_url"])}" lang="en">{esc(m["source"])}</a>.</p>')

    def image_credits(self, lang: str) -> str:
        if not self.images:
            return ""
        t = T[lang]
        rows = []
        for img in self.images:
            if img.get("lang") and img["lang"] != lang:
                continue
            d, _ = self.pick(img["canonical"], lang) if img["canonical"] in self.groups else ({"title": ""}, False)
            lic = esc(t["public_domain"]) if img["licence"].lower() == "public domain" else (
                f'<a href="{esc(img["licence_url"])}">{esc(img["licence"])}</a>' if img.get("licence_url") else esc(img["licence"]))
            law = f'<a href="{self.doc_url(img["canonical"], lang)}">{esc(d["title"])}</a>' if img["canonical"] in self.groups else ""
            rows.append(f'<tr><th scope="row"><a href="{esc(img["source_url"])}">{esc(img["caption"][lang])}</a></th><td>{law}</td>'
                        f'<td>{esc(img["author"][lang])}</td><td>{lic}</td></tr>')
        return (f'<h2 id="images">{esc(t["images_title"])}</h2><p>{esc(t["images_intro"])}</p>'
                f'<div class="table-wrap"><table><caption class="sr">{esc(t["images_title"])}</caption><thead><tr>'
                f'<th scope="col">{esc(t["col_image"])}</th><th scope="col">{esc(t["col_law"])}</th><th scope="col">{esc(t["col_author"])}</th>'
                f'<th scope="col">{esc(t["licence"])}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')

    def methods(self, lang: str) -> None:
        t = T[lang]
        c = self.counts()
        missing = sum(1 for g in self.groups.values() for x in [next(iter(g.values()))] if x["type"] == "act" and not self.enacted_year(x))
        in_scope = sum(1 for k, v in self.cats.items() if v and next(iter(self.groups[k].values()))["type"] == "act")
        prose = METHODS[lang].format(built=fmt_date(self.today.isoformat(), lang), acts=num(c["acts"], lang), regs=num(c["regs"], lang),
                                     versions=num(c["versions"], lang), missing=num(missing, lang), in_scope=num(in_scope, lang),
                                     categories=self.url(lang, "categories"), timeline=self.url(lang, "timeline"),
                                     sources=self.url(lang, "sources"),
                                     sources_images=self.url(lang, "sources") + ("#images" if self.images else ""),
                                     errors=t["methods_errors"].format(report=self.url(lang, "report")) if self.issues_repo else "")
        body = f'<h1>{esc(t["methods_title"])}</h1><div class="prose">{prose}</div>'
        other = t["other_lang_code"]
        self.write(self.url(lang, "methods"), self.page(lang, t["methods_title"], body, alt=self.url(other, "methods"), section="methods"))

    def coverage_page(self, lang: str) -> None:
        t = T[lang]
        cov, c = self.coverage, self.counts()
        J = cov["jurisdictions"]
        name = lambda code: J[code]["name_" + lang]
        status = lambda kind, v: f'<span class="cov cov-{v}">{esc(t[kind][v])}</span>'
        laws = [r for r in cov["rows"] if r["level"] != "municipal"]
        cities = [r for r in cov["rows"] if r["level"] == "municipal"]
        src = lambda r: f'<a href="{esc(r["url"])}">{esc(r["name_" + lang])}</a>' + (f' <span class="quiet">({esc(t["cov_pilot"])})</span>' if r["pilot"] == "yes" and r["level"] != "municipal" else "")
        fed = (f'<tr><th scope="row">{esc(t["cov_federal_row"])}</th><td><a href="https://laws-lois.justice.gc.ca/">{esc(t["cov_federal_src"])}</a></td>'
               f'<td>{status("cov_access", "ok")}</td><td>{status("cov_terms", "read")}</td>'
               f'<td>{status("cov_collected", "yes")} <span class="quiet">{esc(t["cov_federal_val"].format(acts=num(c["acts"], lang), regs=num(c["regs"], lang), versions=num(c["versions"], lang)))}</span></td></tr>')
        rows = "".join(f'<tr><th scope="row"><a href="{self.url(lang, "jurisdictions", r["jurisdiction"].lower())}">{esc(name(r["jurisdiction"]))}</a></th><td>{src(r)}</td><td>{status("cov_access", r["access"])}</td>'
                       f'<td>{status("cov_terms", r["terms"])}</td><td>{status("cov_collected", r["collected"])}</td></tr>' for r in laws)
        head = (f'<thead><tr><th scope="col">{{first}}</th><th scope="col">{esc(t["col_source"])}</th><th scope="col">{esc(t["col_access"])}</th>'
                f'<th scope="col">{esc(t["col_terms"])}</th><th scope="col">{esc(t["col_collected"])}</th></tr></thead>')
        city_rows = "".join(f'<tr><th scope="row">{esc(r["municipality"])} <span class="quiet">({esc(name(r["jurisdiction"]))})</span></th><td>{src(r)}</td>'
                            f'<td>{status("cov_access", r["access"])}</td><td>{status("cov_terms", r["terms"])}</td><td>{status("cov_collected", r["collected"])}</td></tr>'
                            for r in cities)
        codes = [code for code in J if J[code]["level"] in ("provincial", "territorial")]
        jmap = self.jurisdiction_map(lang, codes, {r["jurisdiction"]: r for r in laws}, cov.get("linked", []), J, start="access")
        cell = lambda v: f'<td>{status("cov_collected", v)}</td>' if v in ("yes", "partial", "no") else '<td class="quiet">—</td>'
        kinds = "".join(f'<tr><th scope="row">{esc(k[0])}</th>{cell(k[1])}{cell(k[2])}{cell(k[3])}</tr>' for k in t["cov_kinds"])
        collected = 1 + sum(1 for code in J if J[code]["level"] in ("provincial", "territorial") and any(r["jurisdiction"] == code and r["collected"] != "no" for r in laws))
        total = sum(1 for code in J if J[code]["level"] in ("federal", "provincial", "territorial"))
        summary = t["cov_summary"].format(collected=num(collected, lang), total=num(total, lang), registered=num(len(laws), lang),
                                          readable=num(sum(r["access"] == "ok" for r in laws), lang), terms=num(sum(r["terms"] == "read" for r in laws), lang),
                                          cities=num(len(cities), lang))
        body = (f'<h1>{esc(t["cov_title"])}</h1><p class="lede">{esc(t["cov_intro"])}</p><p class="cov-summary">{esc(summary)}</p>'
                f'<h2>{esc(t["cov_juris_h"])}</h2><p>{esc(t["cov_juris_intro"])}</p>' + jmap +
                f'<div class="table-wrap"><table class="coverage"><caption class="sr">{esc(t["cov_juris_h"])}</caption>{head.format(first=esc(t["col_jurisdiction"]))}<tbody>{fed}{rows}</tbody></table></div>'
                f'<p class="quiet">{esc(t["cov_checked"].format(date=fmt_date("2026-12-22", lang)))}</p>'
                f'<h2>{esc(t["cov_cities_h"])}</h2><p>{esc(t["cov_cities_intro"])}</p>'
                f'<div class="table-wrap"><table class="coverage"><caption class="sr">{esc(t["cov_cities_h"])}</caption>{head.format(first=esc(t["col_city"]))}<tbody>{city_rows}</tbody></table></div>'
                f'<h2>{esc(t["cov_kinds_h"])}</h2><p>{esc(t["cov_kinds_intro"])}</p>'
                f'<div class="table-wrap"><table class="coverage"><caption class="sr">{esc(t["cov_kinds_h"])}</caption><thead><tr><th scope="col">{esc(t["col_kind"])}</th>'
                f'<th scope="col">{esc(t["col_federal"])}</th><th scope="col">{esc(t["col_prov"])}</th><th scope="col">{esc(t["col_muni"])}</th></tr></thead><tbody>{kinds}</tbody></table></div>'
                f'<p class="quiet">{esc(t["cov_kinds_note"])}</p>'
                f'<p>{esc(t["cov_methods"])} <a href="{self.url(lang, "methods")}">{esc(t["methods_title"])}</a>.</p>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "coverage"), self.page(lang, t["cov_title"], body, alt=self.url(other, "coverage"), section="coverage", scripts="jmap.js"))

    def linked_title(self, r: dict, lang: str) -> str:
        title = r["title_" + lang] or r["title_en"]
        hl = ' lang="en"' if lang == "fr" and not r["title_fr"] else ""
        return f'<a href="{esc(r["url"])}"{hl}>{esc(title)}</a>'

    # (column, row) on an 8 x 3 grid, roughly west to east and north to south
    MAP_GRID = {"YT": (1, 0), "NT": (2, 0), "NU": (3, 0), "NL": (7, 0),
                "BC": (0, 1), "AB": (1, 1), "SK": (2, 1), "MB": (3, 1), "ON": (4, 1), "QC": (5, 1), "PE": (7, 1),
                "NB": (6, 2), "NS": (7, 2)}

    # real map: small provinces get a labelled box offshore, joined to the province by a line (SVG units of research/maps/canada.json)
    MAP_CALLOUTS = {"PE": (770, 500), "NS": (772, 600), "NB": (640, 640)}
    MAP_LABELS = {"NU": (335, 300)}

    def jurisdiction_map(self, lang: str, codes: list[str], legis: dict, linked: list[dict], J: dict, start: str = "listed") -> str:
        """A tile map: one square per province and territory, each a link to its page. Without the script it shows how many
        laws and agencies are listed; the script lets the reader recolour it by another status and shows details."""
        t = T[lang]
        size, gap = 84, 8
        shapes = (self.coverage.get("map") or {}).get("provinces") or {}
        real = all(code in shapes for code in codes)
        tiles = []
        for code in codes:
            if not real and code not in self.MAP_GRID:
                continue
            col, row = self.MAP_GRID.get(code, (0, 0))
            x, y = col * (size + gap), row * (size + gap)
            lr = legis.get(code) or {"access": "unavailable", "terms": "not_read", "pilot": "no"}
            n = sum(1 for r in linked if r["jurisdiction"] == code)
            st = {"listed": "strong" if n else "none",
                  "access": {"ok": "strong", "unavailable": "mid", "blocked": "warn"}[lr["access"]],
                  "terms": "strong" if lr["terms"] == "read" else "none",
                  "pilot": "strong" if lr["pilot"] == "yes" else "none"}
            val = {"listed": num(n, lang) if n else "—", "access": t["map_short"]["access"][lr["access"]],
                   "terms": t["map_short"]["terms"][lr["terms"]], "pilot": t["map_short"]["pilot"][lr["pilot"]]}
            name = J[code]["name_" + lang]
            label = t["map_summary"].format(name=name, n=num(n, lang), access=t["cov_access"][lr["access"]], terms=t["cov_terms"][lr["terms"]])
            if lr["pilot"] == "yes":
                label += " " + t["map_pilot"]
            data = " ".join(f'data-st-{k}="{v}" data-val-{k}="{esc(val[k])}"' for k, v in st.items())
            head = (f'<a class="tile st-{st[start]}" href="{self.url(lang, "jurisdictions", code.lower())}" aria-label="{esc(label)}" '
                    f'data-name="{esc(name)}" data-summary="{esc(label)}" {data}>')
            if real:
                shp = shapes[code]
                cx, cy = shp["centroid"]
                body = f'<path d="{shp["d"]}"/>'
                if code in self.MAP_CALLOUTS:
                    bx, by = self.MAP_CALLOUTS[code]
                    body += (f'<line class="leader" x1="{cx}" y1="{cy}" x2="{bx}" y2="{by}"/>'
                             f'<rect class="callout" x="{bx - 21}" y="{by - 13}" width="42" height="26" rx="3"/>'
                             f'<text class="t-code t-small" x="{bx}" y="{by + 5}" text-anchor="middle">{code}</text>')
                else:
                    lx, ly = self.MAP_LABELS.get(code, (cx, cy))
                    body += f'<text class="t-code t-map" x="{lx}" y="{ly}" text-anchor="middle">{code}</text>'
                tiles.append(head + body + "</a>")
            else:
                tiles.append(head + f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="4"/>'
                             f'<text class="t-code" x="{x + 10}" y="{y + 30}">{code}</text>'
                             f'<text class="t-val" x="{x + 10}" y="{y + 66}">{esc(val[start])}</text></a>')
        if real:
            w, h = self.coverage["map"]["width"], self.coverage["map"]["height"]
        else:
            w, h = 8 * (size + gap) - gap, 3 * (size + gap) - gap
        modes = "".join(f'<label><input type="radio" name="jmap-mode" value="{k}"{" checked" if k == start else ""}> {esc(lbl)}</label>'
                        for k, lbl in t["map_modes"].items())
        legends = "".join(f'<ul class="jmap-legend" data-mode="{k}"{"" if k == start else " hidden"}>'
                          + "".join(f'<li><span class="sw st-{cls}" aria-hidden="true"></span>{esc(lbl)}</li>' for cls, lbl in items) + "</ul>"
                          for k, items in t["map_legend"].items())
        c = self.counts()
        credit = f'<p class="quiet map-credit">{esc(t["map_credit"])}</p>' if real else ""
        return (f'<section class="jmap{" jmap-real" if real else ""}" data-start="{start}" aria-labelledby="jmap-h"><h2 id="jmap-h">{esc(t["map_label"])}</h2><p>{esc(t["map_intro"])}</p>'
                f'<fieldset class="jmap-modes" hidden><legend>{esc(t["map_show"])}</legend>{modes}</fieldset>'
                f'<div class="jmap-wrap"><svg viewBox="0 0 {w} {h}" class="jmap-svg" role="group" aria-label="{esc(t["map_label"])}">{"".join(tiles)}</svg>'
                f'<div class="jmap-detail" aria-hidden="true" hidden></div></div>{legends}'
                f'<p class="quiet">{esc(t["map_federal"].format(acts=num(c["acts"], lang), regs=num(c["regs"], lang)))}</p>{credit}</section>')

    def jurisdictions(self, lang: str) -> None:
        t = T[lang]
        cov = self.coverage
        J, rows, linked = cov["jurisdictions"], cov["rows"], cov.get("linked", [])
        status = lambda kind, v: f'<span class="cov cov-{v}">{esc(t[kind][v])}</span>'
        other = t["other_lang_code"]
        codes = [c for c in J if J[c]["level"] in ("provincial", "territorial")]
        legis = {r["jurisdiction"]: r for r in rows if r["level"] != "municipal"}
        c = self.counts()
        # index
        fed = (f'<tr><th scope="row"><a href="{self.url(lang, "federal")}">{esc(J["CA"]["name_" + lang])}</a></th><td>{esc(t["j_federal_desc"])}</td>'
               f'<td>{esc(t["j_models"]["A"])}</td><td>{status("cov_collected", "yes")} <span class="quiet">{esc(t["cov_federal_val"].format(acts=num(c["acts"], lang), regs=num(c["regs"], lang), versions=num(c["versions"], lang)))}</span></td></tr>')
        trs = []
        for code in codes:
            n = sum(1 for r in linked if r["jurisdiction"] == code)
            lr = legis.get(code)
            trs.append(f'<tr><th scope="row"><a href="{self.url(lang, "jurisdictions", code.lower())}">{esc(J[code]["name_" + lang])}</a></th>'
                       f'<td>{esc(num(n, lang)) if n else "<span class=quiet>" + esc(t["j_none"]) + "</span>"}</td>'
                       f'<td>{esc(t["j_models"][lr["model"]]) if lr else ""}</td><td>{status("cov_collected", lr["collected"] if lr else "no")}</td></tr>')
        models = "".join(f'<dt>{k}. {esc(t["j_models"][k])}</dt><dd>{esc(t["j_models_desc"][k])}</dd>' for k in "ABCDE")
        jmap = self.jurisdiction_map(lang, codes, legis, linked, J)
        body = (f'<h1>{esc(t["j_title"])}</h1><p class="lede">{esc(t["j_intro"])}</p>' + jmap +
                f'<div class="table-wrap"><table class="coverage"><caption class="sr">{esc(t["j_title"])}</caption><thead><tr><th scope="col">{esc(t["j_col_name"])}</th>'
                f'<th scope="col">{esc(t["j_col_listed"])}</th><th scope="col">{esc(t["j_col_model"])}</th><th scope="col">{esc(t["col_collected"])}</th></tr></thead>'
                f'<tbody>{fed}{"".join(trs)}</tbody></table></div>'
                f'<h2>{esc(t["j_models_h"])}</h2><p>{esc(t["j_models_intro"])}</p><dl class="models">{models}</dl>'
                f'<p>{esc(t["j_see_coverage"])} <a href="{self.url(lang, "coverage")}">{esc(t["cov_title"])}</a>.</p>')
        self.write(self.url(lang, "jurisdictions"), self.page(lang, t["j_title"], body, alt=self.url(other, "jurisdictions"), section="jurisdictions", scripts="jmap.js"))
        # one page per province and territory
        for code in codes:
            name = J[code]["name_" + lang]
            parts = [f'<h1>{esc(name)}</h1><p class="lede">{esc(t["j_lede"].format(name=name))}</p>']
            lr = legis.get(code)
            if lr:
                parts.append(f'<h2>{esc(t["j_legis_h"])}</h2>' + self.dl([
                    (t["col_source"], f'<a href="{esc(lr["url"])}">{esc(lr["name_" + lang])}</a>'),
                    (t["col_access"], status("cov_access", lr["access"])), (t["col_terms"], status("cov_terms", lr["terms"])),
                    (t["j_col_model"], esc(t["j_models"][lr["model"]])), (t["col_collected"], status("cov_collected", lr["collected"]))]))
            acts = [r for r in linked if r["jurisdiction"] == code and r["kind"] in ("act", "regulation")]
            agencies = [r for r in linked if r["jurisdiction"] == code and r["kind"] in ("commission", "tribunal")]
            cities = [r for r in rows if r["jurisdiction"] == code and r["level"] == "municipal"]
            if acts:
                trs = "".join(f'<tr><th scope="row">{self.linked_title(r, lang)}</th><td class="nowrap">{esc(r["citation_" + lang] or r["citation_en"])}</td>'
                              f'<td>{esc(fmt_date(r["current_to"], lang)) if r["current_to"] else "—"}</td><td>{esc(fmt_date(r["checked"], lang))}</td></tr>' for r in acts)
                parts.append(f'<h2>{esc(t["j_linked_h"])}</h2><p>{esc(t["j_linked_intro"])}</p>'
                             f'<div class="table-wrap"><table><caption class="sr">{esc(t["j_linked_h"])}</caption><thead><tr><th scope="col">{esc(t["j_col_law"])}</th>'
                             f'<th scope="col">{esc(t["j_col_citation"])}</th><th scope="col">{esc(t["j_col_current"])}</th><th scope="col">{esc(t["j_col_checked"])}</th></tr></thead>'
                             f'<tbody>{trs}</tbody></table></div>')
            if agencies:
                parts.append(f'<h2>{esc(t["j_agencies_h"])}</h2><p>{esc(t["j_agencies_intro"])}</p><ul class="plain">'
                             + "".join(f'<li>{self.linked_title(r, lang)} <span class="quiet">({esc(t["j_kinds"][r["kind"]])})</span></li>' for r in agencies) + "</ul>")
            if cities:
                parts.append(f'<h2>{esc(t["j_cities_h"])}</h2><ul class="plain">'
                             + "".join(f'<li>{esc(r["municipality"])}: <a href="{esc(r["url"])}">{esc(r["name_" + lang])}</a> '
                                       f'<span class="quiet">({esc(t["col_access"])}: {esc(t["cov_access"][r["access"]])}; {esc(t["col_terms"])}: {esc(t["cov_terms"][r["terms"]])})</span></li>'
                                       for r in cities) + "</ul>")
            if not (acts or agencies or cities):
                parts.append(f'<p>{esc(t["j_not_started"].format(name=name))}</p>')
            parts.append(f'<h2>{esc(t["j_gaps_h"])}</h2><ul>' + "".join(f"<li>{esc(g)}</li>" for g in t["j_gaps"]) + "</ul>")
            parts.append(f'<p>{esc(t["j_see_coverage"])} <a href="{self.url(lang, "coverage")}">{esc(t["cov_title"])}</a>.</p>')
            crumbs = [(t["j_title"], self.url(lang, "jurisdictions"))]
            self.write(self.url(lang, "jurisdictions", code.lower()),
                       self.page(lang, name, "".join(parts), alt=self.url(other, "jurisdictions", code.lower()), section="jurisdictions", crumbs=crumbs))

    def about(self, lang: str) -> None:
        t = T[lang]
        body = (f'<h1>{esc(t["about_title"])}</h1><p class="lede">{esc(t["about_methods"])} <a href="{self.url(lang, "methods")}">{esc(t["methods_title"])}</a></p>'
                f'<div class="prose">{ABOUT[lang].replace("{sources}", self.url(lang, "sources"))}</div>')
        other = t["other_lang_code"]
        self.write(self.url(lang, "about"), self.page(lang, t["about_title"], body, alt=self.url(other, "about"), section="about"))

    def report(self, lang: str) -> None:
        if not self.issues_repo:
            return
        t = T[lang]
        body = f'<h1>{esc(t["report_title"])}</h1><div class="prose">{REPORT[lang].replace("{form}", esc(self.report_form()))}</div>'
        other = t["other_lang_code"]
        self.write(self.url(lang, "report"), self.page(lang, t["report_title"], body, alt=self.url(other, "report"), section="report"))

    def sitemap(self) -> None:
        if not (self.indexable and self.site_url):
            return
        urls = []
        for p in sorted(self.out.rglob("index.html")):
            rel = p.parent.relative_to(self.out).as_posix()
            urls.append(self.site_url + ("" if rel == "." else rel + "/"))
        body = "".join(f"<url><loc>{esc(u)}</loc></url>" for u in urls)
        (self.out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                              f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n', encoding="utf-8")

    def root(self) -> None:
        en, fr = T["en"], T["fr"]
        robots = "" if self.indexable else '<meta name="robots" content="noindex, nofollow">'
        html_ = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{robots}
<title>{esc(en["site"])}</title><link rel="icon" href="{self.base}assets/favicon.ico" sizes="16x16 32x32 48x48"><link rel="icon" href="{self.base}assets/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{self.base}assets/apple-touch-icon.png"><link rel="stylesheet" href="{self.base}assets/site.css"></head>
<body class="door"><main id="main">
<h1>{esc(en["site"])}</h1>
<div class="door-choices">
<p><a href="{self.url("en")}" lang="en" hreflang="en">English</a><br><span lang="en">{esc(en["tagline"])}</span></p>
<p><a href="{self.url("fr")}" lang="fr" hreflang="fr">Français</a><br><span lang="fr">{esc(fr["tagline"])}</span></p>
</div></main></body></html>
"""
        (self.out / "index.html").write_text(html_, encoding="utf-8")
        nf = (f'<h1>{esc(en["not_found"])}</h1><p>{esc(en["not_found_body"])} <a href="{self.url("en")}">English</a></p>'
              f'<h2 lang="fr">{esc(fr["not_found"])}</h2><p lang="fr">{esc(fr["not_found_body"])} <a href="{self.url("fr")}">Français</a></p>')
        (self.out / "404.html").write_text(self.page("en", en["not_found"], nf, alt=self.url("fr")), encoding="utf-8")
        robots = "User-agent: *\n" + ("Allow: /\n" if self.indexable else "Disallow: /\n")
        if self.indexable and self.site_url:
            robots += f"Sitemap: {self.site_url}sitemap.xml\n"
        (self.out / "robots.txt").write_text(robots, encoding="utf-8")

    def assets(self) -> None:
        a = self.out / "assets"
        a.mkdir(parents=True, exist_ok=True)
        here = Path(__file__).parent / "assets"
        for f in here.iterdir():
            shutil.copy(f, a / f.name)
        if self.images:
            (a / "history").mkdir(exist_ok=True)
            for img in self.images:
                shutil.copy(self.images_dir / img["file"], a / "history" / img["file"])

    # -- everything ---------------------------------------------------------
    def build(self) -> dict:
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        self.assets()
        self.root()
        data_files = self.write_data()
        for lang in LANGS:
            self.home(lang)
            self.explore_page(lang)
            self.records_page(lang)
            self.legislation_page(lang)
            self.federal_page(lang)
            self.research_page(lang)
            self.data_page(lang, data_files)
            self.cite_page(lang)
            self.feed(lang, self.history_entries()[0])
            self.principles_page(lang)
            self.gaps_page(lang)
            self.categories_pages(lang)
            self.list_page(lang, "acts", ("act",))
            self.list_page(lang, "regulations", ("regulation",))
            self.list_page(lang, "historical", ("historical_policy",))
            self.list_page(lang, "constitution", ("constitutional_provision", "constitutional_amendment", "court_decision",
                                                  "tribunal_decision", "international_convention"))
            self.timeline(lang)
            self.sources_page(lang)
            self.methods(lang)
            if self.coverage:
                self.coverage_page(lang)
                self.jurisdictions(lang)
                self.municipal_page(lang)
                self.comparison_page(lang)
            self.about(lang)
            self.report(lang)
            for canonical in self.groups:
                self.record_page(canonical, lang)
        self.sitemap()
        manifest = {"built": self.today.isoformat(), "base": self.base, "site_url": self.site_url, "issues_repo": self.issues_repo, "pages": self.written, "records": len(self.groups),
                    "with_legisinfo": self.with_legisinfo, "indexable": self.indexable, "problems": self.problems}
        (self.out / "build.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest
