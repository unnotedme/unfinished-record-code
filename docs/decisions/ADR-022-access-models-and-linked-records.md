# ADR-022: Access models and records listed by link

Status: Accepted, 2026-12-22. Builds on ADR-021.

## Context

Many provincial and municipal sources cannot be copied: some refuse automated reading, some publish no reuse licence, some restrict redistribution, and some records exist only in archives. Leaving those jurisdictions out would make the collection look as if nothing existed there.

## Decision

1. **Five access models.** Each registered source records how it is used (`model` in `research/source-register/coverage.csv`):
   - **A. Full text held:** text, versions and details stored and shown (the federal collection).
   - **B. Through an authorized interface:** the fields an official API allows, under its licence.
   - **C. Details only:** title, dates, identifiers and official link, from data the source provides.
   - **D. Link only:** title, citation and official link, recorded by hand; the text stays on the official site.
   - **E. Archive or on request:** a description, where the record is kept and how to request it.

   Every provincial and municipal source starts at D. A source moves up only after its terms have been read and allow it.
2. **A law can be listed without its text.** `research/external/records.csv` holds records listed by link: title, citation, official URL, the currency date the source states, and the date the link was checked. Titles and citations are facts, so listing them needs no permission. These records are shown on the jurisdiction pages as first-class entries, not placeholders.
3. **Separate statuses.** What a law's legal status is (as the source states it) and what this project may reproduce are separate fields, never one combined status.
4. **No verification status.** Records do not carry a "verified" flag: the project owner removed the review workflow on 2026-12-22 (see ADR-018). Each linked record carries the date its link and details were checked against the official page.
5. **Jurisdiction pages.** `/en/jurisdictions/` and a page per province and territory show what is held, where the official texts are, the human rights commission and tribunal, pilot city by-law sources, and what is missing.

## Consequences

- Visitors can find a provincial law here even though its text is elsewhere.
- Linked records need re-checking: links move and currency dates change.
- The BC CiviX Server API states that the King's Printer Licence and the Local Government Bylaw Licence apply to its content. Reading those licences is the next step towards model B for British Columbia.
