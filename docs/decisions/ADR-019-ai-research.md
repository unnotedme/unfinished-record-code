# ADR-019: AI may do research on the website, sourced and correctable

- Status: Accepted
- Date: 2026-12-22
- Supersedes: ADR-006 (human-reviewed AI classifications)

## Context

ADR-006 kept every AI output out of public view until a person had approved it. That protected readers, but it also meant AI could only make suggestions for a person to sort through, as with the categories (ADR-018). The project lead wants AI to do research within the website: summarize laws, explain how they changed, connect related records and answer visitors' questions.

The risk ADR-006 addressed is still real: a wrong statement about rights history can mislead researchers and cause harm. This decision moves the safeguard from "a person approves each item first" to "every AI statement is sourced and correctable".

## Decision

AI may research and publish on the website without a person approving each item first, under these rules:

1. **Grounded in the archive.** Each statement links to the exact record it relies on: the document, the version and, where possible, the section. A statement with no source in the archive is not published. AI does not draw on outside material it cannot cite.
2. **Law, interpretation and history kept apart.** AI content says which it is reporting: what the legislation says, what a court decided, or what happened afterward. A missing record is reported as missing, never as evidence that something did or did not happen.
3. **Never "verified".** Only a named person can mark a record verified or published in the database. That constraint stays in force: AI content is a separate kind of content, not a status of a record.
4. **Source terms still apply.** AI may not republish material whose terms forbid it, such as LEGISinfo content, even in a summary or answer.
5. **Indigenous data.** Content about Indigenous peoples follows the CARE principles: it is reviewed by a person before it is published, until the project has an agreed process with the communities concerned.
6. **Correctable.** Every AI-written page or answer carries the "Report an error" link. A reported error is corrected or the content is withdrawn, and the change is logged.
7. **Disclosed.** The About page explains what AI does on the site, what it does not do and how to report a problem, before any AI research is published.

## Consequences

- AI can produce research at a scale review alone could not reach. Individual pieces are not marked as AI-written; readers rely on the sources linked from each statement and on the About page's explanation, so the source links must be obvious, not fine print.
- AI-written content needs its own place in the data model: text, sources, model, date and corrections (kept for the project's records even though they are not shown), apart from the legal records. The database's rule that only a person can verify a record does not change.
- An interactive assistant that answers visitors' questions needs a server and a paid AI service. The current site is static on GitHub Pages, so it can host AI research prepared ahead of time, not live answers. Live answers would need their own decision on hosting, cost, privacy and abuse.
- The categories process (ADR-018) is unaffected: categories stay approved by the project lead.
