"""Compare two versions of a law, section by section.

Each version's Justice Canada XML is split into sections (and schedules that have no sections), keyed
by their label. Only the wording is compared: amendment history notes, footnotes and editorial material
are left out, as in the text hashes (ADR-011). Word-level differences are marked with <del> and <ins>,
each with a visually hidden word so that screen readers announce them.
"""
from __future__ import annotations

import difflib
import html
import re
import xml.etree.ElementTree as ET

from .text import EDITORIAL, EDITORIAL_SCHEDULE_IDS, _local

CONTEXT = 30   # unchanged words kept before and after a change
SKIP = {"HistoricalNote", "Footnote", "FootnoteRef"} | EDITORIAL


def _words(el, skip_top: set[str] = frozenset()) -> str:
    out: list[str] = []

    def walk(e, top: bool):
        tag = _local(e.tag)
        if tag in SKIP or (top and tag in skip_top):
            return
        if e.text:
            out.append(e.text)
        for ch in e:
            walk(ch, False)
            if ch.tail:
                out.append(ch.tail)

    for ch in el:
        walk(ch, True)
    return " ".join(" ".join(out).split())


def sections(content: bytes) -> list[tuple[str, str, str]]:
    """[(key, title, text)] in document order. Keys are unique: 'Section 5', 'Schedule I', ..."""
    root = ET.fromstring(content)
    found: list[tuple[str, str, str]] = []
    seen: dict[str, int] = {}

    def add(key: str, title: str, text: str):
        n = seen.get(key, 0) + 1
        seen[key] = n
        found.append((key if n == 1 else f"{key} ({n})", title, text))

    def walk(el, sched: str | None):
        tag = _local(el.tag)
        if tag in EDITORIAL or (tag == "Schedule" and el.get("id") in EDITORIAL_SCHEDULE_IDS):
            return
        if tag == "Schedule":
            head = el.find(".//{*}ScheduleFormHeading")
            label = " ".join(" ".join(head.find("Label").itertext()).split()) if head is not None and head.find("Label") is not None else ""
            sched = label or "Schedule"
            if not any(_local(x.tag) == "Section" for x in el.iter()):
                add(f"S:{sched}", sched, _words(el))
                return
        if tag == "Section":
            label = " ".join((el.findtext("Label") or "").split())
            note = el.find("MarginalNote")
            title = " ".join(" ".join(note.itertext()).split()) if note is not None else ""
            add((f"S:{sched}|" if sched else "") + label, title, _words(el, {"Label", "MarginalNote"}))
            return
        for ch in el:
            walk(ch, sched)

    for ch in root:
        walk(ch, None)
    return found


def word_diff(old: str, new: str, removed_word: str, added_word: str) -> str:
    a, b = old.split(), new.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            run = a[i1:i2]
            if len(run) > 2 * CONTEXT + 10:   # keep some context either side of each change
                head = [] if i1 == 0 else run[:CONTEXT]
                tail = [] if i2 == len(a) else run[-CONTEXT:]
                out.append(" ".join(x for x in (html.escape(" ".join(head)), "…", html.escape(" ".join(tail))) if x))
            else:
                out.append(html.escape(" ".join(run)))
            continue
        if i2 > i1:
            out.append(f'<del><span class="sr">{html.escape(removed_word)} </span>{html.escape(" ".join(a[i1:i2]))}</del>')
        if j2 > j1:
            out.append(f'<ins><span class="sr">{html.escape(added_word)} </span>{html.escape(" ".join(b[j1:j2]))}</ins>')
    return " ".join(out)


def compare(old: bytes, new: bytes) -> list[dict]:
    """Changes from old to new: [{'kind': added|removed|changed, 'key', 'title', 'old', 'new'}], in the new
    version's order, removed sections after the section that preceded them in the old version."""
    before, after = sections(old), sections(new)
    old_map = {k: (t, x) for k, t, x in before}
    new_keys = {k for k, _, _ in after}
    changes, placed = [], set()
    removed_after: dict[str | None, list[tuple[str, str, str]]] = {}
    prev = None
    for k, t, x in before:
        if k not in new_keys:
            removed_after.setdefault(prev, []).append((k, t, x))
        else:
            prev = k

    def flush(anchor):
        for k, t, x in removed_after.get(anchor, []):
            changes.append({"kind": "removed", "key": k, "title": t, "old": x, "new": ""})
        placed.add(anchor)

    flush(None)
    for k, t, x in after:
        if k not in old_map:
            changes.append({"kind": "added", "key": k, "title": t, "old": "", "new": x})
        elif old_map[k][1] != x:
            changes.append({"kind": "changed", "key": k, "title": t or old_map[k][0], "old": old_map[k][1], "new": x})
        flush(k)
    for anchor in removed_after:
        if anchor not in placed:
            flush(anchor)
    return changes


def display_key(key: str, section_word: str) -> str:
    """'S:SCHEDULE I|3' -> 'SCHEDULE I, 3'; '5' -> 'Section 5'; 'S:SCHEDULE II' -> 'SCHEDULE II'."""
    if key.startswith("S:"):
        sched, _, label = key[2:].partition("|")
        return f"{sched}, {label}" if label else sched
    return f"{section_word} {key}"


_ANCHOR = re.compile(r"[^0-9A-Za-z]+")


def anchor(key: str) -> str:
    return "c-" + _ANCHOR.sub("-", key).strip("-").lower()


PURPOSE_NOTES = {"purpose", "purposes", "purpose of act", "purpose of this act", "object", "objects", "object of act",
                 "objet", "objets", "objet de la loi", "objet de la présente loi", "mission"}


def purpose(content: bytes) -> tuple[str, str] | None:
    """(label, text) of the section whose marginal note says it states the law's purpose, if there is one."""
    for key, title, text in sections(content):
        if not key.startswith("S:") and title.strip().lower().rstrip(".") in PURPOSE_NOTES and text:
            return key, text
    return None
