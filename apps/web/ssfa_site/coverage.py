"""Research coverage: which provincial, territorial and municipal sources are registered, what was checked,
and what has been collected (research/source-register/coverage.csv, research/taxonomy/jurisdictions.csv)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "research" / "source-register" / "coverage.csv"
JURISDICTIONS = ROOT / "research" / "taxonomy" / "jurisdictions.csv"
EXTERNAL = ROOT / "research" / "external" / "records.csv"
MAP = ROOT / "research" / "maps" / "canada.json"
ALLOWED = {"level": {"provincial", "territorial", "municipal"}, "pilot": {"yes", "no"},
           "access": {"ok", "blocked", "unavailable"}, "terms": {"read", "not_read"}, "collected": {"yes", "partial", "no"},
           "model": {"A", "B", "C", "D", "E"}}
KINDS = {"act", "regulation", "bylaw", "policy", "commission", "tribunal"}


def load(register: Path = REGISTER, jurisdictions: Path = JURISDICTIONS, external: Path = EXTERNAL, map_file: Path = MAP) -> dict:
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
    linked = []
    if external.exists():
        for r in csv.DictReader(external.open(encoding="utf-8")):
            if r["kind"] not in KINDS:
                raise ValueError(f"records.csv {r['id']}: kind must be one of {sorted(KINDS)}")
            if r["jurisdiction"] not in names or not r["url"].startswith("https://") or not r["checked"]:
                raise ValueError(f"records.csv {r['id']}: needs a known jurisdiction, an https url and a checked date")
            linked.append(r)
    shapes = json.loads(map_file.read_text(encoding="utf-8")) if map_file.exists() else None
    return {"rows": rows, "jurisdictions": names, "linked": linked, "map": shapes}
