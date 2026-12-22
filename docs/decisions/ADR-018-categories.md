# ADR-018: Categories approved by the project lead; per-record review removed

- Status: Accepted
- Date: 2026-12-22
- Supersedes: ADR-014 (human review workflow)

## Context

The project lead's aim for the website is to show which laws were published, when, and which category each falls under. The per-record review workflow (ADR-014: reviewer registry, queue, inclusion tests, review screen) and the automated consistency check were not serving that aim, and the "not yet checked" label on every page suggested the content was unfinished.

The 14 categories of the taxonomy had never been assigned to any law.

## Decision

- **Removed:** the "checked" labels and the checking page on the website; the `review` commands, the review screen and the automated check. Their database tables (`research.review_items`, `research.reviews` and related functions) are kept, unused, so nothing already recorded is lost. Dropping them would be a new migration.
- **Categories:** suggestions for all 898 Acts were written with AI help from each Act's title and purpose, in `research/categories/acts.csv`. The project lead approves (`yes`), rejects (`no`) or changes each one. Only decided rows are published, and the website says that categories were suggested with AI help and approved by the project lead (ADR-006: AI output is never presented as settled on its own).
- **Regulations** take the approved categories of the Act they are made under, unless the sheet says the Act's regulations should not follow (eight broad Acts by default). Pages mark inherited categories as such.

## Consequences

- A category appears on the website only after a person's decision, without a separate review system.
- Changing a category is an edit to the sheet and a rebuild.
- The pages no longer distinguish records a person has compared with their source; the "not the official version" notice and links to official versions remain.
