# Research profiles

One JSON file per law, named by chapter (`A-0.6.json`). Each profile summarizes what the law sets out, in English and French, under headings such as purpose, who is covered, obligations, institutions, enforcement and limits.

Rules (ADR-019):

- Every point has `en`, `fr` and `cite`: the section labels it summarizes. Points without a citation are refused.
- Points summarize the law's own text only. Evidence about how the law has worked (reports, audits, court decisions, criticism) goes in only once that evidence is in the collection, and is cited to it.
- A heading with no points needs an `empty` message saying the evidence is not in the collection yet, and that its absence says nothing either way.
- `based_on_version` names the version the profile was written from. The site build reports a problem if a cited section is missing from the current text, so a profile has to be reviewed when the law changes.

After editing, run `make site-public` and publish.
