# ADR-019: AI may do research on the website, labelled and sourced

- Status: Accepted
- Date: 2026-12-22
- Supersedes: ADR-006 (human-reviewed AI classifications)

## Context

ADR-006 kept every AI output out of public view until a person had approved it. That protected readers, but it also meant AI could only make suggestions for a person to sort through, as with the categories (ADR-018). The project lead wants AI to do research within the website: summarize laws, explain how they changed, connect related records and answer visitors' questions.

The risk ADR-006 addressed is still real: a wrong statement about rights history can mislead researchers and cause harm. This decision moves the safeguard from "a person approves each item first" to "every AI statement is labelled, sourced and correctable".

## Decision

AI may research and publish on the website without a person approving each item first, under these rules:

1. **Labelled.** Every piece of AI-written content says so where it appears, with the model and the date it was written. It is never shown in a way that looks like the law itself or like a person's work.
2. **Grounded in the archive.** Each statement links to the exact record it relies on: the document, the version and, where possible, the section. A statement with no source in the archive is not published. AI does not draw on outside material it cannot cite.
3. **Law, interpretation and history kept apart.** AI content says which it is reporting: what the legislation says, what a court decided, or what happened afterward. A missing record is reported as missing, never as evidence that something did or did not happen.
4. **Never "verified".** Only a named person can mark a record verified or published in the database. That constraint stays in force: AI content is a separate kind of content, not a status of a record.
5. **Source terms still apply.** AI may not republish material whose terms forbid it, such as LEGISinfo content, even in a summary or answer.
6. **Indigenous data.** Content about Indigenous peoples follows the CARE principles: it is reviewed by a person before it is published, until the project has an agreed process with the communities concerned.
7. **Correctable.** Every AI-written page or answer carries the "Report an error" link. A reported error is corrected or the content is withdrawn, and the change is logged.
8. **Disclosed.** The About page explains what AI does on the site, what it does not do and how to report a problem, before any AI research is published.

## Consequences

- AI can produce research at a scale review alone could not reach. Readers carry more of the judgement, so labels and sources must be obvious, not fine print.
- AI-written content needs its own place in the data model: text, sources, model, date and corrections, apart from the legal records. The database's rule that only a person can verify a record does not change.
- An interactive assistant that answers visitors' questions needs a server and a paid AI service. The current site is static on GitHub Pages, so it can host AI research prepared ahead of time, not live answers. Live answers would need their own decision on hosting, cost, privacy and abuse.
- The categories process (ADR-018) is unaffected: categories stay approved by the project lead.
