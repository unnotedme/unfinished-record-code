# ADR-008: English/French bilingual architecture

- Status: Accepted
- Date: 2026-12-22

## Context

Federal law is enacted in both official languages; both versions are equally authoritative.

## Decision

Each language version is its own document row, linked by language_group_id. They are never merged because their text is similar. Taxonomy and vocabularies carry labels in both languages.

## Consequences

Search and analytics must decide explicitly whether to count a bilingual pair once or twice.
