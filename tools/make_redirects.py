"""Build a small site that sends visitors from the old address to the new one.

    python3 tools/make_redirects.py [--site .data/site] [--out .data/redirect-site]

The site moved from https://unnotedme.github.io/ssfa/ to https://unnotedme.github.io/unfinished-record/
on 2026-12-23, when its repository was renamed. GitHub Pages cannot redirect between addresses,
so a repository under the old name (unnotedme/ssfa) can serve one tiny page for every page of the
built site, each pointing at the same page at the new address. The pages work without JavaScript
(a meta refresh and a plain link); a 404 page catches anything else and goes to the same path,
or to the home page.
"""
from __future__ import annotations

import argparse
import html
import shutil
from pathlib import Path

NEW = "https://unnotedme.github.io/unfinished-record/"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={url}">
<link rel="canonical" href="{url}">
<title>Canada's Unfinished Record has moved</title>
</head>
<body>
<p>Canada's Unfinished Record has moved. <a href="{url}">Go to this page at its new address</a>.</p>
<p lang="fr">Canada's Unfinished Record a déménagé. <a href="{url}">Consulter cette page à sa nouvelle adresse</a>.</p>
</body>
</html>
"""

NOT_FOUND = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Canada's Unfinished Record has moved</title>
<script>
  var rest = location.pathname.replace(/^\\/ssfa\\/?/, "");
  location.replace("{new}" + rest + location.search + location.hash);
</script>
</head>
<body>
<p>Canada's Unfinished Record has moved to <a href="{new}">{new}</a>.</p>
<p lang="fr">Canada's Unfinished Record a déménagé à <a href="{new}">{new}</a>.</p>
</body>
</html>
"""


def build(site: Path, out: Path) -> int:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    n = 0
    for page in site.rglob("index.html"):
        rel = page.parent.relative_to(site).as_posix()
        url = NEW + (rel + "/" if rel != "." else "")
        target = out / page.relative_to(site)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(PAGE.format(url=html.escape(url, quote=True)), encoding="utf-8")
        n += 1
    (out / "404.html").write_text(NOT_FOUND.format(new=NEW), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=".data/site")
    ap.add_argument("--out", default=".data/redirect-site")
    a = ap.parse_args()
    n = build(Path(a.site), Path(a.out))
    size = sum(f.stat().st_size for f in Path(a.out).rglob("*") if f.is_file())
    print(f"{n} redirect pages, {size / 1e6:.1f} MB, in {a.out}")
