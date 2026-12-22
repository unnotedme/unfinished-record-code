# ADR-007: Hybrid semantic and keyword retrieval

- Status: Accepted
- Date: 2026-12-22

## Context

Legal language is precise (keyword search matters) but terminology changes across decades and languages (semantic search matters).

## Decision

Combine PostgreSQL full-text search, pgvector similarity and the legal relationship graph, then rerank.

## Consequences

Two indexes to maintain. Evaluated with Recall@k, nDCG@k and MRR, separately for EN/FR and historical/modern documents.
