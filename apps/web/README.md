# Website

A static, bilingual website built from the database: every Act and regulation with its versions, the text in force today, the regulations made under each Act, the Constitution Acts and Charter section 15 as enacted, a timeline, and what has been checked by a person ([ADR-017](../../docs/decisions/ADR-017-static-website.md)).

```bash
make site                       # builds .data/site and checks it
python3 -m http.server 8090 --bind 127.0.0.1 --directory .data/site
```

- **Both languages:** every page exists in English (`/en/`) and French (`/fr/`). A record that exists in one language only is shown with a note.
- **No server code:** pages are plain HTML and work without JavaScript; one small script adds filtering to the long lists. Any static host can serve the folder.
- **Accessibility:** WCAG 2.2 AA is the target (ADR-010). Every chart has a table with the same figures. The text follows browser size and colour settings, including dark mode.
- **What is left out:** LEGISinfo content (`--with-legisinfo` makes a private preview only, which the checker refuses as public) and reviewers' names, notes and interpretations (TERMS.md).
- **Hidden from search engines until release:** builds are `noindex` unless `--indexable` is given, which should wait for a reviewed public release.
- **Served under a sub-path:** use `--base /path/` (for example a GitHub Pages project site).

The checker (`python3 -m ssfa_site.check`) verifies internal links and anchors, one `h1`, `lang` and `<title>` on every page, text alternatives for charts, and that no LEGISinfo content is present.

## Publishing

Publishing on GitHub Pages makes the site public. The steps, limits and the decisions that come first are in [docs/plans/github-pages.md](../../docs/plans/github-pages.md). The deploy command checks a build and does nothing more without `--push`:

```bash
make site BASE=/still-so-far-away-site/
PYTHONPATH=apps/web python3 -m ssfa_site.deploy --repo unnotedme/still-so-far-away-site
```
