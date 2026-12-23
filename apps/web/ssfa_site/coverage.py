"""Research coverage: which provincial, territorial and municipal sources are registered, what was checked,
and what has been collected (research/source-register/coverage.csv, research/taxonomy/jurisdictions.csv)."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "research" / "source-register" / "coverage.csv"
JURISDICTIONS = ROOT / "research" / "taxonomy" / "jurisdictions.csv"
ALLOWED = {"level": {"provincial", "territorial", "municipal"}, "pilot": {"yes", "no"},
           "access": {"ok", "blocked", "unavailable"}, "terms": {"read", "not_read"}, "collected": {"yes", "partial", "no"}}


def load(register: Path = REGISTER, jurisdictions: Path = JURISDICTIONS) -> dict:
    if not register.exists():
        return {}
    names = {r["code"]: r for r in csv.DictReader(jurisdictions.open(encoding="utf-8"))}
    rows = list(csv.DictReader(register.open(encoding="utf-8")))
    for r in rows:
        for key, ok in ALLOWED.items():
            if r[key] not in ok:
                raise ValueError(f"coverage.csv {r['id']}: {key} must be one of {sorted(ok)}, not {r[key]!r}")
        if r["jurisdiction"] not in names:
            raise ValueError(f"coverage.csv {r['id']}: unknown jurisdiction {r['jurisdiction']}")
        if not r["url"].startswith("https://"):
            raise ValueError(f"coverage.csv {r['id']}: url must be https")
    return {"rows": rows, "jurisdictions": names}
