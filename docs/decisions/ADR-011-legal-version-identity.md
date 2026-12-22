# ADR-011: A legal version is a distinct text

- Status: Accepted
- Date: 2026-12-22

## Context

Justice Canada's consolidated XML gives each file two candidate start dates. `lims:pit-date` (point in time) sometimes changes when the text does not, and has moved backwards between commits: the Canadian Human Rights Act file said 2023-06-22 in August 2023 and 2021-08-31 in February 2024, with identical words. `lims:lastAmendedDate` followed the text in every file checked. Files also change for editorial reasons: the "Amendments not in force" and "Related provisions" annexes (`Schedule id="NifProvs"` and `id="RelatedProvs"`) are updated without the Act's text changing, and the amendment citations under each section (`HistoricalNote`) are punctuated differently in the repository and the point-in-time feed for the same text.

The point-in-time XML (one folder per version, named by its start date) was mostly regenerated in June 2026, and those files carry the current `lastAmendedDate`, not their own. Every version older than 2003 is dated 2002-12-31 in both feeds.

## Decision

- A legal version is identified by `text_checksum`: SHA-256 of the Act's words only (titles, preamble, body, schedules), ignoring attributes, whitespace, the recent-amendments list, the two editorial annexes and amendment citations. Files with the same text are one legal version, however their labels differ.
- A version's start comes from the source's most reliable field, recorded per record as `valid_from_basis`: the point-in-time folder name for the point-in-time feed (`pit-folder`), `lims:lastAmendedDate` for the repository (falling back to `lims:pit-date`).
- 2002-12-31 is stored with precision `on_or_before`: the version was in force by then and began earlier.
- A later file with a text already in force is a continuation, not a new version. A known text shown to have started earlier moves its start back, if no other version lies in between.
- Versions can arrive in any order. `legal.record_text_version()` fits each text into the instrument's timeline and renumbers versions in date order by superseding rows (ADR-004), never by editing them.
- The loader does not resolve clashes. Two texts with one start date (`text_conflict`), or one text with two start dates (`date_conflict`), leave the timeline unchanged and are logged in `audit.pipeline_events` for a person to review. This includes a genuine revert to an earlier text, which is rare and worth a human look.

- Transaction time is commit time: inside one load, a row recorded and then replaced is deleted rather than superseded, since nobody could have seen it. Rows from earlier loads are always superseded.

## Consequences

English and French timelines are built independently, and comparing them is a useful check. In the pilot they agree except on four dates where an amendment changed only the English text (cited "(E)", e.g. 2003, c. 22, s. 224(E) in the Canadian Human Rights Act on 2005-04-01). One-language versions are real and are kept. Changing what `text_checksum` covers changes the hash of every file, so later changes to this definition need a migration that re-keys existing versions. Otherwise they show up as text conflicts.
