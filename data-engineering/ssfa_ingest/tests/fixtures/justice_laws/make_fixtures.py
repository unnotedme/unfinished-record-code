"""Trim real Justice Laws XML into small test fixtures.

Usage: python3 -I make_fixtures.py SRC_DIR OUT_DIR
SRC_DIR holds lookup.xml, H-6.en.xml and H-6.fr.xml downloaded from
github.com/justicecanada/laws-lois-xml (Open Government Licence – Canada).
Keeps the root, <Identification> and the first three <Section>s, byte-for-byte
from the source otherwise (including the UTF-8 BOM).
"""
import re
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])


def trim_statute(data: bytes) -> bytes:
    text = data.decode("utf-8")
    body_start = text.index("<Body")
    body_open_end = text.index(">", body_start) + 1
    ends = [m.end() for m in re.finditer(r"</Section>", text[body_open_end:])]
    cut = body_open_end + ends[2]
    return (text[:cut] + "</Body></Statute>").encode("utf-8")


def trim_lookup(data: bytes, chapters: set[str]) -> bytes:
    text = data.decode("utf-8")
    statutes = re.findall(r"<Statute id=.*?</Statute>", text, re.S)
    keep = [s for s in statutes if re.search(r"<ChapterNumber>(.*?)</ChapterNumber>", s).group(1) in chapters]
    return ('<?xml version="1.0" encoding="utf-8"?>\n<Database>\n<Statutes>\n'
            + "\n".join(keep) + "\n</Statutes>\n<Regulations></Regulations>\n</Database>\n").encode("utf-8")


out.mkdir(parents=True, exist_ok=True)
(out / "H-6.en.xml").write_bytes(trim_statute((src / "H-6.en.xml").read_bytes()))
(out / "H-6.fr.xml").write_bytes(trim_statute((src / "H-6.fr.xml").read_bytes()))
(out / "lookup.xml").write_bytes(trim_lookup((src / "lookup.xml").read_bytes(), {"H-6", "A-0.6"}))
print("ok")
