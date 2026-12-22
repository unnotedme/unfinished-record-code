# ADR-016: Federal regulations and their enabling Acts

- Status: Accepted
- Date: 2026-12-22

## Context

Much of what laws such as the Accessible Canada Act and the Canada Disability Benefit Act do sits in regulations: who must report, what the benefit pays. Justice Canada publishes every consolidated regulation as XML, in English and French, in the same repository and under the same licence (OGL-Canada) as the Acts.

## Decision

- **Connector:** `justice-laws-regulations` reads `lookup/lookup.xml`, then fetches `eng/regulations/<number>.xml` and `fra/reglements/<numéro>.xml`, pinned to one commit and spaced as for the Acts.
- **One identifier per regulation:** both languages share one identifier, taken from the English number (`CA/regulation/SOR-2021-241`). The French file is paired with it through lookup.xml's other-language id (ADR-008).
- **Enabling Act from the regulation itself:** the Act a regulation is made under comes from its own `<EnablingAuthority>` link. lookup.xml's Act-to-regulation list is used only when the file names none, and the record says which basis it used.
- **Links in the database:** `legal.link_regulations_to_acts()` writes `regulates_under` links (regulation → Act, same language, dated by registration, with the regulation as evidence). It runs on every load and follows the newest file. Links with any other evidence document are left alone.
- **Versions:** a version starts at `lastAmendedDate`, else `pit-date`, else the registration date (ADR-011).
- **Review:** regulations load as `extracted`, like every machine-read record.

## Consequences

- Each Act's page can list the regulations made under it.
- An enabling Act that is repealed, or not loaded, is reported as unmatched rather than guessed.
- Past versions of regulations are not fetched yet; the point-in-time connector could be extended to them later.
