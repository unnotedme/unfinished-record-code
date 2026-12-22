"""Images for the history of rights, with their credits (research/history/images.json).

Every image is in the public domain or under an open licence, comes from Wikimedia Commons, and is
shown with its author, licence and a link to its page there. The copies are resized for the web.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT / "research" / "history"
REQUIRED = {"file", "canonical", "source_url", "licence", "author", "alt", "caption"}


def load_images(path: Path = DIR / "images.json") -> list[dict]:
    if not path.exists():
        return []
    images = json.loads(path.read_text(encoding="utf-8"))
    for img in images:
        missing = REQUIRED - img.keys()
        if missing or not (path.parent / "images" / img["file"]).exists():
            raise ValueError(f"{img.get('file')}: missing {sorted(missing) or 'image file'}")
    return images
