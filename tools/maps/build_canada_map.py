"""Build research/maps/canada.json, the province and territory outlines used by the website's jurisdiction map.

Source: Natural Earth 1:50m Admin 1 (states and provinces), version 5.1.1, public domain
(https://www.naturalearthdata.com/about/terms-of-use/). Standard library only:

    python3 -I tools/maps/build_canada_map.py <folder holding ne_50m_admin_1_states_provinces.shp/.dbf>

Steps: read the shapefile, keep Canada's 13 provinces and territories, project with Statistics Canada's
Lambert conformal conic (EPSG:3347 parameters, on a sphere: fine at this scale), simplify each outline
(Douglas-Peucker), drop islands too small to see, and write SVG path data.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "research" / "maps" / "canada.json"
WIDTH = 800                     # SVG units across
TOLERANCE_M = 4500              # simplification tolerance, metres (about two thirds of an SVG unit)
MIN_ISLAND_KM2 = 900            # smaller islands are not drawn (they would be under a pixel or two)
# EPSG:3347 (Statistics Canada Lambert): standard parallels 49 and 77 N, origin 63.390675 N, 91.866667 W
LAT1, LAT2, LAT0, LON0 = 49.0, 77.0, 63.390675, -91.866667
R = 6371000.0


def read_dbf(path: Path) -> list[dict]:
    b = path.read_bytes()
    n, header_len, record_len = struct.unpack("<IHH", b[4:12])
    fields, pos = [], 32
    while b[pos] != 0x0D:
        name = b[pos:pos + 11].split(b"\0")[0].decode("ascii")
        fields.append((name.lower(), b[pos + 16]))
        pos += 32
    rows = []
    for i in range(n):
        rec = b[header_len + i * record_len: header_len + (i + 1) * record_len]
        off, row = 1, {}
        for name, length in fields:
            row[name] = rec[off:off + length].decode("utf-8", "replace").strip("\x00 ")
            off += length
        rows.append(row)
    return rows


def read_shp(path: Path) -> list[list[list[tuple[float, float]]]]:
    b = path.read_bytes()
    pos, shapes = 100, []
    while pos < len(b):
        _, words = struct.unpack(">ii", b[pos:pos + 8])
        content = b[pos + 8: pos + 8 + words * 2]
        pos += 8 + words * 2
        kind = struct.unpack("<i", content[:4])[0]
        if kind not in (5, 15, 25):
            shapes.append([])
            continue
        nparts, npoints = struct.unpack("<ii", content[36:44])
        parts = list(struct.unpack(f"<{nparts}i", content[44:44 + 4 * nparts])) + [npoints]
        base = 44 + 4 * nparts
        pts = [struct.unpack("<dd", content[base + 16 * k: base + 16 * k + 16]) for k in range(npoints)]
        shapes.append([pts[parts[k]:parts[k + 1]] for k in range(nparts)])
    return shapes


def lcc():
    f1, f2, f0 = (math.radians(x) for x in (LAT1, LAT2, LAT0))
    n = math.log(math.cos(f1) / math.cos(f2)) / math.log(math.tan(math.pi / 4 + f2 / 2) / math.tan(math.pi / 4 + f1 / 2))
    F = math.cos(f1) * math.tan(math.pi / 4 + f1 / 2) ** n / n
    rho0 = R * F / math.tan(math.pi / 4 + f0 / 2) ** n

    def project(lon: float, lat: float) -> tuple[float, float]:
        rho = R * F / math.tan(math.pi / 4 + math.radians(lat) / 2) ** n
        theta = n * math.radians(lon - LON0)
        return rho * math.sin(theta), rho0 - rho * math.cos(theta)
    return project


def area(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2


def centroid(ring):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        c = x1 * y2 - x2 * y1
        a += c; cx += (x1 + x2) * c; cy += (y1 + y2) * c
    return (cx / (3 * a), cy / (3 * a)) if a else ring[0]


def simplify(pts, tol):
    """Douglas-Peucker, iterative."""
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy) or 1e-9
        best, idx = 0.0, None
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm if (dx or dy) else math.hypot(x - x1, y - y1)
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def main(folder: str) -> None:
    folder = Path(folder)
    rows = read_dbf(folder / "ne_50m_admin_1_states_provinces.dbf")
    shapes = read_shp(folder / "ne_50m_admin_1_states_provinces.shp")
    project = lcc()
    provinces = {}
    for row, rings in zip(rows, shapes):
        if row.get("adm0_a3") != "CAN":
            continue
        code = row["iso_3166_2"].split("-")[-1]
        out = []
        for ring in rings:
            p = [project(lon, lat) for lon, lat in ring]
            if area(p) / 1e6 < MIN_ISLAND_KM2:
                continue
            s = simplify(p, TOLERANCE_M)
            if len(s) >= 4:
                out.append(s)
        provinces[code] = {"name": row.get("name", ""), "rings": out}
    if len(provinces) != 13:
        raise SystemExit(f"expected 13 provinces and territories, found {sorted(provinces)}")
    xs = [x for p in provinces.values() for r in p["rings"] for x, _ in r]
    ys = [y for p in provinces.values() for r in p["rings"] for _, y in r]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    k = WIDTH / (maxx - minx)
    height = round((maxy - miny) * k)
    to_svg = lambda x, y: (round((x - minx) * k, 1), round((maxy - y) * k, 1))
    result = {"source": "Natural Earth 1:50m Admin 1 – States, Provinces, version 5.1.1",
              "source_url": "https://www.naturalearthdata.com/downloads/50m-cultural-vectors/50m-admin-1-states-provinces/",
              "licence": "Public domain (https://www.naturalearthdata.com/about/terms-of-use/)",
              "projection": "Lambert conformal conic, EPSG:3347 parameters", "tolerance_m": TOLERANCE_M, "min_island_km2": MIN_ISLAND_KM2,
              "width": WIDTH, "height": height, "provinces": {}}
    total_pts = 0
    for code, p in sorted(provinces.items()):
        d = []
        for ring in p["rings"]:
            pts = [to_svg(x, y) for x, y in ring]
            total_pts += len(pts)
            d.append("M" + "L".join(f"{x:g},{y:g}" for x, y in pts) + "Z")
        big = max(p["rings"], key=area)
        cx, cy = to_svg(*centroid(big))
        result["provinces"][code] = {"d": "".join(d), "centroid": [cx, cy]}
    OUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.name}: {len(provinces)} shapes, {total_pts} points, {OUT.stat().st_size // 1024} KB, {WIDTH}x{height}")


if __name__ == "__main__":
    main(sys.argv[1])
