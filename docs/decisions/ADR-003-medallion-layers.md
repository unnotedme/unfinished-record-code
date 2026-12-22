# ADR-003: Bronze/Silver/Gold data architecture

- Status: Accepted
- Date: 2026-12-22

## Context

Original sources, extracted text and verified research have different trust levels and lifecycles.

## Decision

Bronze holds immutable originals in object storage, keyed by SHA-256. Silver holds extracted, normalized text and metadata. Gold holds research-ready, verified data in PostgreSQL.

## Consequences

Any Gold fact can be traced back through Silver to a Bronze checksum. Reprocessing Silver never touches Bronze.
