"""Controlled vocabularies, loaded from research/taxonomy (the single source of truth)."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TAXONOMY_DIR = REPO_ROOT / "research" / "taxonomy"


@lru_cache(maxsize=1)
def vocabularies() -> dict[str, list[str]]:
    with open(TAXONOMY_DIR / "vocabularies.json", encoding="utf-8") as fh:
        return json.load(fh)


def _codes(filename: str) -> frozenset[str]:
    with open(TAXONOMY_DIR / filename, newline="", encoding="utf-8") as fh:
        return frozenset(row["code"] for row in csv.DictReader(fh))


@lru_cache(maxsize=1)
def jurisdiction_codes() -> frozenset[str]:
    return _codes("jurisdictions.csv")


@lru_cache(maxsize=1)
def taxonomy_codes() -> frozenset[str]:
    return _codes("taxonomy.csv")
