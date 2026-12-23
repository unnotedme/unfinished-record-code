# ADR-021: Provincial, territorial and municipal coverage

Status: Accepted, 2026-12-22

## Context

So far the collection holds federal law only. Rights protections in Canada also sit in thirteen provincial and territorial bodies of law, in their regulations, in municipal by-laws and policies, and in the decisions of human rights commissions, tribunals and courts. No single database covers all of these with terms that allow republication; CanLII is useful for finding material but restricts bulk collection.

## Decision

1. **Register sources one jurisdiction at a time.** `research/source-register/coverage.csv` lists the official legislation source for each province and territory, and the by-law source for each pilot city. For each it records whether the address answered automated reading when checked, whether its terms of use have been read, and what has been collected.
2. **Nothing is collected from a source until its terms have been read and allow it.** A source that turns automated reading away (for example with a 403) is never got around: it is read by a person, or by agreement with the publisher.
3. **Pilot first:** Nova Scotia with Halifax, Ontario with Toronto, British Columbia with Vancouver. These cover three different legislation portals and three ways of publishing by-laws. The other jurisdictions follow once a connector works for the pilot.
4. **Separate kinds of record**, even when they concern the same right: legislation (Act, regulation), by-law, municipal policy or plan, administrative decision (commission or tribunal), judicial decision. A city's equity policy is not a by-law, and a tribunal decision is not a law. Each record states its legal authority and status.
5. **Show the gaps.** The public Research coverage page (`/en/coverage/`, `/fr/couverture/`) is built from the register, so visitors see what is collected, what is only registered, and what could not be read.
6. **Requests to clerks and archives are sent by a person.** `research/source-register/clerk-request-template.md` is a starting text; the project never sends messages automatically.

## Consequences

- The coverage page will show "Not yet" for most of Canada until connectors are built. That is accurate and is the point.
- Each provincial connector needs its own terms check, format handling and version history, like the federal ones.
- The register's checks are dated; they need repeating before any collection starts.
