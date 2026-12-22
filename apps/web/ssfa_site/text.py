"""Turn stored law files into HTML.

Two formats: Justice Canada's XML (Acts and regulations) and legislation.gov.uk's CLML (the
Constitution Acts as enacted). Only words are carried over; every piece of text is escaped. Editorial
material that is not the law's own text (recent-amendment lists, not-in-force schedules) is left out,
as in the text hashes (ADR-011).
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

EDITORIAL = {"Identification", "RecentAmendments"}
EDITORIAL_SCHEDULE_IDS = {"NifProvs", "RelatedProvs"}
LEVELS = {"Subsection": 1, "Paragraph": 2, "Subparagraph": 3, "Clause": 4, "Subclause": 5, "Subsubclause": 6,
          "Item": 2, "FormulaParagraph": 2, "Provision": 1, "Definition": 1}


def _local(tag) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def esc(s) -> str:
    return html.escape(s or "", quote=True)


def anchor(label: str) -> str:
    return "s-" + re.sub(r"[^0-9A-Za-z.]+", "-", label).strip("-")


class JusticeRenderer:
    """Justice Canada XML (Statute or Regulation root) to HTML, with a table of contents."""

    def __init__(self):
        self.toc: list[tuple[int, str, str]] = []   # (level, id, text)
        self._ids: set[str] = set()

    def _unique(self, base: str) -> str:
        n, out = 1, base
        while out in self._ids:
            n += 1
            out = f"{base}-{n}"
        self._ids.add(out)
        return out

    # inline content: text with emphasis, defined terms, sub/sup; references become plain text
    def inline(self, el) -> str:
        out = [esc(el.text)]
        for ch in el:
            t = _local(ch.tag)
            if t in ("FootnoteRef",):
                out.append(f"<sup>{esc(''.join(ch.itertext()).strip())}</sup>")
            elif t == "Emphasis":
                tag = "strong" if ch.get("style") == "bold" else "em"
                out.append(f"<{tag}>{self.inline(ch)}</{tag}>")
            elif t in ("DefinedTermEn", "DefinedTermFr"):
                out.append(f"<dfn>{self.inline(ch)}</dfn>")
            elif t in ("Sub", "Sup"):
                out.append(f"<{t.lower()}>{self.inline(ch)}</{t.lower()}>")
            elif t in ("Leader", "LeaderRightJustified"):
                out.append(" … ")
            elif t == "FormBlank":
                out.append(" ______ ")
            elif t == "ImageGroup" or t == "Image":
                alt = ch.findtext(".//AlternateText") or ""
                out.append(f'<span class="img-note">[{esc(alt.strip()) or "image"}]</span>')
            elif t == "Footnote":
                pass
            else:
                out.append(self.inline(ch))
            out.append(esc(ch.tail))
        return "".join(out)

    def block(self, el, depth: int = 0) -> str:
        t = _local(el.tag)
        if t in EDITORIAL or (t == "Schedule" and el.get("id") in EDITORIAL_SCHEDULE_IDS):
            return ""
        if t in ("Text", "FormulaText", "OrderNumber", "RegulationMaker"):
            return f"<p>{self.inline(el)}</p>"
        if t == "Heading":
            text = " ".join(self.inline(x) for x in el if _local(x.tag) in ("Label", "TitleText"))
            level = min(int(el.get("level") or 1), 3)
            hid = self._unique("h-" + str(len(self.toc)))
            plain = " ".join(" ".join(x.itertext()) for x in el if _local(x.tag) in ("Label", "TitleText"))
            self.toc.append((level, hid, " ".join(plain.split())))
            return f'<h{level + 2} id="{hid}" class="law-heading">{text}</h{level + 2}>'
        if t in ("ScheduleFormHeading", "GroupHeading"):
            text = " ".join(self.inline(x) for x in el if _local(x.tag) in ("Label", "TitleText"))
            hid = self._unique("h-" + str(len(self.toc)))
            plain = " ".join(" ".join(x.itertext()) for x in el if _local(x.tag) in ("Label", "TitleText"))
            self.toc.append((1, hid, " ".join(plain.split())))
            return f'<h3 id="{hid}" class="law-heading">{text}</h3>'
        if t == "Section":
            label = (el.findtext("Label") or "").strip()
            sid = self._unique(anchor(label) if label else "s")
            note = el.find("MarginalNote")
            parts = [f'<section class="law-s" id="{sid}">']
            if note is not None:
                parts.append(f'<h4 class="mnote">{self.inline(note)}</h4>')
            parts.append(self._numbered(el, label, depth, skip={"Label", "MarginalNote"}))
            parts.append("</section>")
            return "".join(parts)
        if t in LEVELS:
            label = (el.findtext("Label") or "").strip()
            return f'<div class="lv lv{LEVELS[t]}">{self._numbered(el, label, depth, skip={"Label"})}</div>'
        if t == "MarginalNote":
            return f'<p class="mnote-sub">{self.inline(el)}</p>'
        if t == "HistoricalNote":
            items = "; ".join(" ".join("".join(x.itertext()).split()) for x in el.iter() if _local(x.tag) == "HistoricalNoteSubItem"
                              and not any(_local(c.tag) == "HistoricalNoteSubItem" for c in x))
            return f'<p class="hist">{esc(items)}</p>' if items else ""
        if t == "Footnote":
            return f'<p class="footnote">{self.inline(el)}</p>'
        if t == "TableGroup":
            return self.table(el)
        if t == "ImageGroup":
            alt = " ".join((el.findtext(".//AlternateText") or "").split())
            return f'<p class="img-note">[{esc(alt) or "image"}]</p>'
        if t == "Repealed":
            return f'<p class="repealed">{self.inline(el)}</p>'
        if t in ("Label",):
            return f'<p class="lbl-only">{self.inline(el)}</p>'
        if t in ("TitleText", "LongTitle"):
            return f"<p><strong>{self.inline(el)}</strong></p>"
        # containers: walk the children
        return "".join(self.block(ch, depth + 1) for ch in el)

    def _numbered(self, el, label: str, depth: int, skip: set) -> str:
        body = "".join(self.block(ch, depth + 1) for ch in el if _local(ch.tag) not in skip)
        if label:
            # put the label inside the first paragraph so it reads "1 This Act may be cited…"
            lbl = f'<span class="lbl">{esc(label)}</span> '
            if body.startswith("<p>"):
                return "<p>" + lbl + body[3:]
            return f'<p class="lbl-only">{esc(label)}</p>' + body
        return body

    def table(self, group) -> str:
        out = ['<div class="table-wrap" tabindex="0" role="region" aria-label="Table"><table class="law-table">']
        cap = group.find("Caption")
        if cap is not None:
            out.append(f"<caption>{self.inline(cap)}</caption>")
        for part in group.iter():
            pt = _local(part.tag)
            if pt in ("thead", "tbody"):
                out.append(f"<{pt}>")
                for row in part:
                    if _local(row.tag) != "row":
                        continue
                    cell = "th" if pt == "thead" else "td"
                    cells = []
                    for e in row:
                        inner = "".join(self.block(c) if _local(c.tag) not in ("Emphasis", "Sub", "Sup", "XRefExternal",
                                                                                  "XRefInternal", "DefinedTermEn", "DefinedTermFr")
                                        else self.inline(c) for c in e)
                        cells.append(f"<{cell}>{esc(e.text)}{inner}</{cell}>")
                    out.append("<tr>" + "".join(cells) + "</tr>")
                out.append(f"</{pt}>")
        out.append("</table></div>")
        return "".join(out)

    def render(self, content: bytes) -> str:
        root = ET.fromstring(content)
        return "".join(self.block(ch) for ch in root if _local(ch.tag) not in EDITORIAL)


class ClmlRenderer:
    """legislation.gov.uk CLML (namespaced) to HTML, for one element (by id) or the whole body."""

    def __init__(self):
        self.toc: list[tuple[int, str, str]] = []

    def inline(self, el) -> str:
        out = [esc(el.text)]
        for ch in el:
            t = _local(ch.tag)
            if t == "Emphasis":
                out.append(f"<em>{self.inline(ch)}</em>")
            elif t in ("Strong",):
                out.append(f"<strong>{self.inline(ch)}</strong>")
            elif t in ("FootnoteRef", "CommentaryRef"):
                pass
            else:
                out.append(self.inline(ch))
            out.append(esc(ch.tail))
        return "".join(out)

    def block(self, el) -> str:
        t = _local(el.tag)
        if t in ("Metadata", "Contents", "Commentaries", "Footnotes", "Resources"):
            return ""
        if t == "Text":
            return f"<p>{self.inline(el)}</p>"
        if t in ("Part", "Chapter", "Pblock", "Schedule"):
            num, title = el.find("{*}Number"), el.find("{*}Title")
            head = " ".join(x for x in (self.inline(num) if num is not None else "", self.inline(title) if title is not None else "") if x)
            hid = f"h-{len(self.toc)}"
            if head:
                plain = " ".join(" ".join("".join(x.itertext()).split()) for x in (num, title) if x is not None)
                self.toc.append((1 if t != "Pblock" else 2, hid, plain))
            h = 3 if t != "Pblock" else 4
            body = "".join(self.block(ch) for ch in el if _local(ch.tag) not in ("Number", "Title"))
            return (f'<h{h} id="{hid}" class="law-heading">{head}</h{h}>' if head else "") + body
        if t in ("P1group", "P2group"):
            title = el.find("{*}Title")
            body = "".join(self.block(ch) for ch in el if _local(ch.tag) != "Title")
            return (f'<h4 class="mnote">{self.inline(title)}</h4>' if title is not None else "") + body
        if re.fullmatch(r"P\d", t):
            level = int(t[1])
            num = el.find("{*}Pnumber")
            body = "".join(self.block(ch) for ch in el if _local(ch.tag) != "Pnumber")
            label = (num.text or "").strip() if num is not None else ""
            if level > 1 and label:
                label = f"({label})"
            lbl = f'<span class="lbl">{esc(label)}</span> ' if label else ""
            if body.startswith("<p>"):
                body = "<p>" + lbl + body[3:]
            elif lbl:
                body = f'<p class="lbl-only">{esc(label)}</p>' + body
            tag = "section" if level == 1 else "div"
            ident = f' id="{esc(el.get("id"))}"' if level == 1 and el.get("id") else ""
            return f'<{tag} class="lv lv{level - 1}{" law-s" if level == 1 else ""}"{ident}>{body}</{tag}>'
        if t == "Title":
            return f'<h4 class="mnote">{self.inline(el)}</h4>'
        return "".join(self.block(ch) for ch in el)

    def render(self, content: bytes, element_id: str | None = None) -> str:
        root = ET.fromstring(content)
        if element_id:
            el = next((e for e in root.iter() if e.get("id") == element_id), None)
            if el is None:
                raise ValueError(f"element {element_id} not in file")
            return self.block(el)
        body = root.find(".//{*}Body")
        return self.block(body if body is not None else root)
