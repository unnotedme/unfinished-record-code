# ADR-001: Modular monorepo

- Status: Accepted
- Date: 2026-12-22

## Context

Canada's Unfinished Record spans research documents, pipelines, a warehouse, models, an API and a web app, maintained by a small team.

## Decision

Use one public repository with top-level areas (apps, data-engineering, ml, ai, warehouse, database, research, docs). Each area can be built and tested on its own.

## Consequences

Cross-cutting changes (a schema change plus its connector) land in one pull request. Areas must not import each other's internals; shared contracts live in the database schema and the record model.
