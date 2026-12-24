# Plan: publishing the website on GitHub Pages

*Drafted and carried out 2026-12-22. **Published at https://unnotedme.github.io/unfinished-record/** from the public repository [unnotedme/unfinished-record](https://github.com/unnotedme/unfinished-record).*

## Decisions taken (2026-12-22)

- TERMS.md reviewed before release. Its corrections section now points to the website's error-report page instead of an email address the project does not have.
- Code repository: `unnotedme/unfinished-record-code` (private; renamed from `unnotedme/still-so-far-away` on 2026-12-23). The steps below keep the names used when they were carried out.
- Site repository: `unnotedme/unfinished-record`, served at `/unfinished-record/`. (Renamed from `unnotedme/ssfa` on 2026-12-23; GitHub forwards the old repository links, but the old Pages address `/ssfa/` no longer serves the site.)
- Listed by search engines from launch (`--indexable`, with a sitemap).
- Error reports: a "Report an error" page in both languages, a link on every law's page that opens a GitHub issue form with the page filled in, and the form itself (`apps/web/ssfa_site/repo/.github/ISSUE_TEMPLATE/report-error.yml`). Reporting needs a GitHub account, and reports are public.
- Reviewer annotations stay unpublished until the governance group decides.

## Publishing an update

```bash
make site-public          # build for https://unnotedme.github.io/unfinished-record/ and check
make deploy               # dry run: checks only
make deploy PUSH=1        # publish
```

The first deploy took 50 seconds to push and 58 seconds for Pages to build (3,644 pages, 192 MB).


## The one fact that shapes everything

**A GitHub Pages site is public on the internet,** even when the repository behind it is private. Only GitHub Enterprise Cloud can restrict who sees a Pages site ([GitHub Docs: changing the visibility of a Pages site](https://docs.github.com/en/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site)). Putting the site on Pages is therefore a public release. TERMS.md says the terms are reviewed by a lawyer before that happens.

A `noindex` build keeps search engines from listing the site. It does not hide it: anyone with the address can read it.

## How it will work

```
code repository (private)        your computer                     site repository (public)
unnotedme/still-so-far-away  →  make site BASE=/still-so-far-away-site/  →  unnotedme/still-so-far-away-site
                                 ssfa_site.deploy (checks, then pushes)        branch gh-pages: the built HTML only
                                                                               → https://unnotedme.github.io/still-so-far-away-site/
```

- **Built on this computer, not in GitHub Actions.** The site is generated from the local database and the stored originals (1.9 GB, including private LEGISinfo files), which must not go to GitHub.
- **A separate public repository holds only the built pages.** The code repository stays private, and its history does not fill up with generated HTML. That repository's `gh-pages` branch always holds one commit, the latest build, replaced on each deploy.
- **The deploy script refuses** a build that contains LEGISinfo content, that was built for a different address, that fails any site check (links, headings, languages, chart alternatives), or that is within 5% of GitHub's 1 GB limit. It never writes to the code repository. Without `--push` it only runs the checks.
- **Updates:** after each data load, run `make site BASE=/still-so-far-away-site/` and then the deploy command again.

## GitHub's limits and where we stand

Limits from [GitHub Docs: Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits), checked 2026-12-22.

| Limit | GitHub | This site |
| --- | --- | --- |
| Published site size | 1 GB | 192 MB now; about 440 MB once all regulations' texts are in |
| Source repository | 1 GB recommended | One commit of the build, about the site's size |
| Bandwidth | 100 GB a month (soft) | Fine for a research site; a 50 KB page served 2 million times a month |
| Deployment time | Times out after 10 minutes | **Unknown for about 35,000 files.** Test it on the first deploy. |
| Use | Not for commercial transactions or sensitive data | A non-commercial archive with no forms or accounts |

If deployments time out, the fallback is to leave out the regulation text pages (keeping their summary pages) or to use another static host (Cloudflare Pages, Netlify), with the same build.

## Steps

### Before the first deploy (decisions)

1. **Legal review of TERMS.md (decision).** Required by the terms themselves before any public release.
2. **Reviewer annotations (decision).** They are excluded from the site now; that stays until the governance group decides.
3. **Name and address (decision).** Is the site repository called `still-so-far-away-site`? Does the French site keep the English name? Is there a custom domain? With a custom domain the site is built with `BASE=/`.
4. **Search engines (decision).** Launch with `noindex` (soft launch, shareable by link), or build with `--indexable` for a full launch.
5. **Corrections contact (decision).** An address or form for reporting errors, as TERMS.md §5 promises. The site repository's issues could serve, since that repository is public.

### First deploy (about 15 minutes, needs the go-ahead)

6. Create the public site repository: `gh repo create unnotedme/still-so-far-away-site --public --description "Website build of Canada's Unfinished Record"`.
7. Build and check: `make site BASE=/still-so-far-away-site/`.
8. Dry run: `PYTHONPATH=apps/web python3 -m ssfa_site.deploy --repo unnotedme/still-so-far-away-site`.
9. Publish: the same command with `--push`.
10. Turn Pages on for the branch: `gh api -X POST repos/unnotedme/still-so-far-away-site/pages -f "source[branch]=gh-pages" -f "source[path]=/"`, then turn on HTTPS enforcement in the repository's Pages settings.
11. Check the live site: the home page in both languages, one Act, its text, the Charter page, and that every page is served over HTTPS.

### Afterwards

12. Rebuild and deploy after each data load (Acts history, regulations, curated records).
13. **To roll back:** rebuild an earlier state of the database, or keep the previous `.data/site` folder and deploy it.
14. **To take the site down:** disable Pages in the site repository's settings, or delete that repository. The code repository is unaffected.

## Not covered by GitHub Pages

- **Search across the texts** needs the later API, or a static search index (a possible next step).
- **The review screen stays on reviewers' own computers.** Recording reviews online needs accounts and a server, not static pages.

## Refreshing the data (added 2026-12-23)

`make refresh` fetches the current consolidated Acts and regulations, reloads the curated records, loads everything new and rebuilds and checks the public site (about an hour and a half). It does not publish: look at the build, then run `make deploy PUSH=1`. A weekly schedule can run it, but each publish still waits for the project lead.

## Old address (added 2026-12-23)

Renaming the site repository from `ssfa` to `unfinished-record` moved the site, and GitHub Pages does not redirect between addresses. `python3 tools/make_redirects.py` builds `.data/redirect-site`: one small page for every page of the built site, each pointing at the same page at the new address (a meta refresh and a plain link, so it works without JavaScript), plus a 404 page that sends anything else to the same path. Published as the gh-pages branch of a public repository named `unnotedme/ssfa`, it makes old links work again. Creating that repository and publishing it waits for the project lead.
