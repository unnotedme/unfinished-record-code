import argparse
import json
import sys
from pathlib import Path

from . import categories as cats, coverage, data, history, profiles
from .build import Site


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ssfa_site", description="Build the static website from the database.")
    p.add_argument("--out", default=".data/site")
    p.add_argument("--data", default=".data", help="folder holding bronze/ (the stored originals)")
    p.add_argument("--base", default="/", help="path the site is served under, e.g. /still-so-far-away/")
    p.add_argument("--with-legisinfo", action="store_true",
                   help="include bills and Royal Assent dates (private preview only: needs Parliament's permission to publish)")
    p.add_argument("--indexable", action="store_true", help="allow search engines (only for a reviewed public release)")
    p.add_argument("--no-text", action="store_true", help="skip the law text pages (fast build)")
    p.add_argument("--site-url", help="the public address, for the sitemap and report links, e.g. https://owner.github.io/ssfa/")
    p.add_argument("--issues-repo", help="GitHub repository whose issue form receives error reports, e.g. owner/ssfa")
    p.add_argument("--psql", default=None)
    args = p.parse_args(argv)
    d = data.load(args.psql or data.default_psql(), include_legisinfo=args.with_legisinfo)
    sheet = cats.read_sheet()
    site = Site(d, data_root=Path(args.data), out=Path(args.out), base=args.base, with_legisinfo=args.with_legisinfo,
                indexable=args.indexable, text=not args.no_text, site_url=args.site_url, issues_repo=args.issues_repo,
                categories=sheet[0], no_inherit=sheet[1], taxonomy=cats.taxonomy(), images=history.load_images(), profiles=profiles.load_profiles(), coverage=coverage.load())
    manifest = site.build()
    print(json.dumps({k: v if k != "problems" else v[:10] for k, v in manifest.items()}, indent=2, ensure_ascii=False))
    return 1 if manifest["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
