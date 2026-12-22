"""Categories approved by the project lead (research/categories/acts.csv).

Suggestions were written with AI help; only rows with a decision are published. In the sheet:
  decision = yes   the suggested categories are right
  decision = no    the Act is not in scope (no category)
  your_categories  filled in: these categories instead (codes like DEI-03 or just 03, separated by ; or ,)
  both empty       not decided yet: the Act shows no category
  regulations_follow = no   the Act's regulations do not take its categories (for broad Acts
                             whose regulations cover many unrelated subjects); yes or empty: they do
Regulations take the approved categories of the Act they are made under.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHEET = ROOT / "research" / "categories" / "acts.csv"
TAXONOMY = ROOT / "research" / "taxonomy" / "taxonomy.csv"


class SheetError(ValueError):
    pass


def taxonomy(path: Path = TAXONOMY) -> dict[str, dict[str, str]]:
    with open(path, encoding="utf-8") as fh:
        return {r["code"]: {"en": r["name_en"], "fr": r["name_fr"]} for r in csv.DictReader(fh) if not r.get("parent_code")}


def _codes(text: str, known: set[str], where: str) -> list[str]:
    out = []
    for part in re.split(r"[;,]", text or ""):
        part = part.strip()
        if not part or part.lower() == "not in scope":
            continue
        m = re.match(r"(?i)^(?:DEI-)?0?(\d{1,2})\b", part)
        code = f"DEI-{int(m.group(1)):02d}" if m else None
        if code not in known:
            raise SheetError(f"{where}: unknown category {part!r}")
        if code not in out:
            out.append(code)
    return out


def suggested_codes(text: str, known: set[str], where: str) -> list[str]:
    """The codes in the sheet's "suggested" column (names may contain commas)."""
    codes = list(dict.fromkeys(re.findall(r"DEI-\d{2}", text or "")))
    bad = [c for c in codes if c not in known]
    if bad:
        raise SheetError(f"{where}: unknown category {bad[0]!r}")
    return codes


def approved(path: Path = SHEET, known: set[str] | None = None) -> dict[str, list[str]]:
    """canonical id -> approved category codes, for every Act with a decision ([] = not in scope)."""
    return read_sheet(path, known)[0]


def read_sheet(path: Path = SHEET, known: set[str] | None = None) -> tuple[dict[str, list[str]], set[str]]:
    """(approved categories by Act, Acts whose regulations do not take their categories)."""
    known = known or set(taxonomy())
    if not path.exists():
        return {}, set()
    out: dict[str, list[str]] = {}
    no_follow: set[str] = set()
    with open(path, encoding="utf-8-sig") as fh:
        for n, r in enumerate(csv.DictReader(fh), start=2):
            where = f"{path.name} row {n} ({r['chapter']})"
            decision = (r.get("decision") or "").strip().lower()
            mine = (r.get("your_categories") or "").strip()
            if mine:
                out[f"CA/act/{r['chapter']}"] = _codes(mine, known, where)
            elif decision in ("yes", "y", "oui", "o"):
                out[f"CA/act/{r['chapter']}"] = suggested_codes(r["suggested"], known, where)
            elif decision in ("no", "n", "non"):
                out[f"CA/act/{r['chapter']}"] = []
            elif decision:
                raise SheetError(f"{where}: decision should be yes or no, not {r['decision']!r}")
            follow = (r.get("regulations_follow") or "").strip().lower()
            if follow in ("no", "n", "non"):
                no_follow.add(f"CA/act/{r['chapter']}")
            elif follow not in ("", "yes", "y", "oui", "o"):
                raise SheetError(f"{where}: regulations_follow should be yes or no, not {r['regulations_follow']!r}")
    return out, no_follow
