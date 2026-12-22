# ADR-017: A static, bilingual website built from the database

- Status: Accepted
- Date: 2026-12-22

## Context

The roadmap's public platform (phase 4) names FastAPI, search, a timeline and document pages. The collection now holds about 900 federal Acts with their versions, regulations, and the Constitution Acts as enacted. People need to read it without a terminal.

## Decision

- **Static first:** the first public platform is a static site generated from Postgres and the stored originals (`apps/web/ssfa_site`). It has no server to secure or keep running, can be hosted anywhere, and can be rebuilt after every load. A FastAPI service for search and data downloads can come later without changing the page addresses.
- **Bilingual:** every page exists in English (`/en/…`) and French (`/fr/…`), each linked to the other (ADR-008). Section names are translated; record slugs are the chapter or regulation number.
- **Law text from the stored files:** text pages render the version in force today, from the file that version was read from. Each says it is unofficial and links to the official version. Editorial material (recent-amendment lists, not-in-force schedules) is left out, as in the text hash.
- **What is published follows TERMS.md:**
  - LEGISinfo content only in a private preview build, which carries a banner and fails the public check.
  - Whether and when a person checked a record, but not who, and no notes, inclusion tests or interpretations, until the governance group decides.
- **Honest numbers:** counts state what they leave out (for example Acts whose files give no year).
- **Not indexed until release:** builds are `noindex` and disallowed in robots.txt unless `--indexable` is passed. The terms were reviewed on 2026-12-22 and the public site is built with `--indexable`.
- **Checked on every build:** links, anchors, one `h1`, `lang`, titles, chart alternatives, and the LEGISinfo marker.

## Consequences

- The site can be previewed and shared privately now, and published once hosting and the terms are settled.
- A full build of about 3,600 pages takes seconds; with all regulations' text it will be a few hundred megabytes.
- Search across texts needs the later API, or a static search index.
