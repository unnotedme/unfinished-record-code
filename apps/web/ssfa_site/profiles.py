"""Research profiles: summaries of what a law sets out, each point citing the sections it comes from
(research/profiles/<chapter>.json). Written with AI under ADR-019; the build refuses a point whose cited
section is not in the law's current text, so a profile cannot silently outlive the text it describes.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT / "research" / "profiles"


def load_profiles(path: Path = DIR) -> dict[str, dict]:
    out = {}
    if not path.exists():
        return out
    for f in sorted(path.glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        for key in ("canonical", "written", "based_on_version", "sections"):
            if key not in p:
                raise ValueError(f"{f.name}: missing {key}")
        for s in p["sections"]:
            for item in s.get("items", []):
                if not item.get("cite") or not item.get("en") or not item.get("fr"):
                    raise ValueError(f"{f.name}: every point needs en, fr and cite ({s['heading']['en']})")
        out[p["canonical"]] = p
    return out
