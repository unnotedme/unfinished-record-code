"""Publish a built site to GitHub Pages (docs/plans/github-pages.md).

    PYTHONPATH=apps/web python3 -m ssfa_site.deploy --repo OWNER/SITE-REPO            # dry run: checks only
    PYTHONPATH=apps/web python3 -m ssfa_site.deploy --repo OWNER/SITE-REPO --push     # publishes

The site goes to its own public repository, on a branch that holds only the latest build (one
commit, replaced each time), so the code repository stays private and its history stays small.
Before anything leaves this computer the build must pass every check: no LEGISinfo content, the
base path the repository's address needs, every link and heading check, and GitHub's 1 GB limit.
Anything published on GitHub Pages is public on the internet.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .check import check

CODE_REPO = "unnotedme/unfinished-record-code"   # renamed from unnotedme/still-so-far-away on 2026-12-23
OLD_CODE_REPOS = {"unnotedme/still-so-far-away"}  # GitHub forwards the old name to the code repository
SIZE_LIMIT = 1_000_000_000          # GitHub Pages: published sites may be no larger than 1 GB
SIZE_MARGIN = 0.95


def expected_base(repo: str, custom_domain: bool) -> str:
    owner, name = repo.split("/", 1)
    if custom_domain or name.lower() == f"{owner.lower()}.github.io":
        return "/"
    return f"/{name}/"


def preflight(site: Path, repo: str, *, custom_domain: bool = False) -> tuple[list[str], dict]:
    problems: list[str] = []
    if repo.lower() == CODE_REPO or repo.lower() in OLD_CODE_REPOS:
        problems.append("refusing to publish into the code repository; use a separate site repository")
    try:
        manifest = json.loads((site / "build.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return problems + [f"{site} has no build.json; run make site first"], {}
    if manifest.get("with_legisinfo"):
        problems.append("this build contains LEGISinfo content, which needs Parliament's permission to publish")
    base = expected_base(repo, custom_domain)
    if manifest.get("base") != base:
        problems.append(f"built for base {manifest.get('base')!r}, but {repo} is served at {base!r}: "
                        f"rebuild with make site BASE={base}")
    if manifest.get("issues_repo") and manifest["issues_repo"].lower() != repo.lower():
        problems.append(f"error reports go to {manifest['issues_repo']}, not to {repo}: rebuild with --issues-repo {repo}")
    if manifest.get("indexable") and not manifest.get("site_url"):
        problems.append("a listed site needs --site-url for its sitemap")
    if manifest.get("problems"):
        problems.append(f"the build reported {len(manifest['problems'])} problems")
    size = sum(f.stat().st_size for f in site.rglob("*") if f.is_file())
    manifest["size_bytes"] = size
    if size > SIZE_LIMIT * SIZE_MARGIN:
        problems.append(f"site is {size / 1e6:.0f} MB, too close to GitHub Pages' 1 GB limit")
    problems += [f"check: {p}" for p in check(site, base)[:20]]
    return problems, manifest


def run(cmd: list[str], cwd: Path | None = None) -> str:
    proc = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {proc.stderr.strip()[-400:]}")
    return proc.stdout.strip()


def publish(site: Path, repo: str, branch: str, manifest: dict) -> None:
    info = json.loads(run(["gh", "repo", "view", repo, "--json", "visibility,nameWithOwner"]))
    if info["visibility"] != "PUBLIC":
        raise RuntimeError(f"{repo} is {info['visibility'].lower()}; the site repository is expected to be public")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "site"
        shutil.copytree(site, work)
        (work / ".nojekyll").write_text("")          # serve files as they are, no Jekyll processing
        # the issue form and a README for the site repository (its only branch is its default branch)
        shutil.copytree(Path(__file__).parent / "repo", work, dirs_exist_ok=True)
        run(["git", "init", "-q", "-b", branch], work)
        run(["git", "add", "-A"], work)
        run(["git", "-c", "user.name=Canada's Unfinished Record site build", "-c", "user.email=noreply@users.noreply.github.com",
             "commit", "-q", "-m", f"Site build {manifest.get('built')} ({manifest.get('pages')} pages)"], work)
        run(["gh", "auth", "setup-git"])
        run(["git", "push", "-q", "--force", f"https://github.com/{repo}.git", f"HEAD:{branch}"], work)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ssfa_site.deploy")
    p.add_argument("--site", default=".data/site")
    p.add_argument("--repo", required=True, help="the public site repository, OWNER/NAME")
    p.add_argument("--branch", default="gh-pages")
    p.add_argument("--custom-domain", action="store_true", help="the site is served at the root of its own domain")
    p.add_argument("--push", action="store_true", help="publish; without it, only the checks run")
    args = p.parse_args(argv)
    site = Path(args.site)
    problems, manifest = preflight(site, args.repo, custom_domain=args.custom_domain)
    owner, name = args.repo.split("/", 1)
    url = f"https://{owner}.github.io/" + ("" if expected_base(args.repo, args.custom_domain) == "/" else f"{name}/")
    print(json.dumps({"site": str(site), "repo": args.repo, "branch": args.branch, "url": url,
                      "pages": manifest.get("pages"), "size_mb": round(manifest.get("size_bytes", 0) / 1e6),
                      "indexable": manifest.get("indexable"), "problems": problems}, indent=2))
    if problems:
        print("Not published.", file=sys.stderr)
        return 1
    if not args.push:
        print("Checks passed. Dry run: nothing was published. Add --push to publish (the site becomes public).")
        return 0
    publish(site, args.repo, args.branch, manifest)
    print(f"Published to {args.repo}@{args.branch}. GitHub Pages serves it at {url} once Pages is enabled for that branch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
