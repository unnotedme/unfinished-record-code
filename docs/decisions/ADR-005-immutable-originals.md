# ADR-005: Immutable original documents

- Status: Accepted
- Date: 2026-12-22

## Context

Sources change, move or disappear. AI summaries are not sources.

## Decision

Every fetched file is stored by content hash and never overwritten. Re-ingesting a changed source creates a new snapshot. S3 bucket versioning is enabled as a second guard.

## Consequences

Storage cost grows over time; deletion is only for legal or privacy reasons and is logged.
