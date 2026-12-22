# ADR-002: PostgreSQL as primary database

- Status: Accepted
- Date: 2026-12-22

## Context

We need relational integrity, temporal ranges, full-text search in English and French, and later vector search.

## Decision

PostgreSQL 17 is the system of record. pgvector is enabled from day one but unused until semantic search (ML-04). btree_gist provides exclusion constraints for temporal ranges.

## Consequences

One database to operate. Neo4j, Elasticsearch and dedicated vector stores are postponed until a measured need exists.
