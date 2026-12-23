# ADR-004: Bitemporal legal versioning

- Status: Accepted
- Date: 2026-12-22

## Context

We must answer both 'what did the law say on date X?' and 'what did the project believe about it on date Y?'. Royal Assent and coming into force are often different events, and individual sections can commence separately.

## Decision

legal.legal_versions carries valid time (valid_from, valid_to: legal effect) and transaction time (recorded_at, superseded_at: our knowledge). Corrections supersede rows; they never update them. An exclusion constraint forbids overlapping valid ranges among current rows for one instrument. Section-level commencement is stored in legal.provision_commencements. Historical dates carry a precision (day, month, year).

## Consequences

Queries need an as-of pattern. Storage grows with corrections, which is the point: the correction history is itself research data.
