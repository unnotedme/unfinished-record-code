"""Draw favicon.ico (16, 32 and 48 pixels) from the site's favicon.svg, with the standard library only.

    python3 tools/make_ico.py

Older browsers read only .ico files. The SVG is the source: this understands just what it uses,
<rect> (with rx) and <circle>, filled with plain colours, inside <g fill> groups.
"""
from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "apps" / "web" / "ssfa_site" / "assets"
NS = "{http://www.w3.org/2000/svg}"


def colour(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def shapes(svg: Path):
    root = ET.parse(svg).getroot()
    size = float(root.get("viewBox").split()[2])
    out = []
    def walk(el, fill):
        fill = el.get("fill", fill)
        tag = el.tag.replace(NS, "")
        if tag == "rect":
            f = lambda k, d=0.0: float(el.get(k, d))
            out.append(("rect", f("x"), f("y"), f("width"), f("height"), f("rx"), colour(fill)))
        elif tag == "circle":
            out.append(("circle", float(el.get("cx")), float(el.get("cy")), float(el.get("r")), colour(fill)))
        for child in el:
            walk(child, fill)
    walk(root, "#000")
    return size, out


def inside(shape, x: float, y: float) -> bool:
    if shape[0] == "circle":
        _, cx, cy, r, _ = shape
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
    _, rx0, ry0, w, h, rad, _ = shape
    if not (rx0 <= x <= rx0 + w and ry0 <= y <= ry0 + h):
        return False
    rad = min(rad, w / 2, h / 2)
    nx = min(max(x, rx0 + rad), rx0 + w - rad)
    ny = min(max(y, ry0 + rad), ry0 + h - rad)
    return (x - nx) ** 2 + (y - ny) ** 2 <= rad * rad


def raster(size: float, shp, n: int, ss: int = 8) -> bytes:
    rows = []
    for j in range(n):
        row = bytearray([0])
        for i in range(n):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sj in range(ss):
                for si in range(ss):
                    x = (i + (si + .5) / ss) * size / n
                    y = (j + (sj + .5) / ss) * size / n
                    top = None
                    for s in shp:
                        if inside(s, x, y):
                            top = s[-1]
                    if top:
                        acc[0] += top[0]; acc[1] += top[1]; acc[2] += top[2]; acc[3] += 1
            k = acc[3]
            row += bytes(round(acc[c] / k) if k else 0 for c in range(3)) + bytes([round(255 * k / ss / ss)])
        rows.append(bytes(row))
    return b"".join(rows)


def png(size, shp, n: int) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raster(size, shp, n), 9)) + chunk(b"IEND", b""))


def ico(size, shp, sizes=(16, 32, 48)) -> bytes:
    images = [png(size, shp, n) for n in sizes]
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for n, data in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return head + entries + b"".join(images)


if __name__ == "__main__":
    size, shp = shapes(ASSETS / "favicon.svg")
    (ASSETS / "favicon.ico").write_bytes(ico(size, shp))
    print("favicon.ico", (ASSETS / "favicon.ico").stat().st_size, "bytes")
