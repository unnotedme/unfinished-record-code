# ADR-006: Human-reviewed AI classifications

- Status: Superseded by ADR-019 (AI may do research on the website, sourced and correctable)
- Date: 2026-12-22

## Context

Classification errors about rights history can cause real harm and mislead researchers.

## Decision

AI predictions are stored separately (ai schema) with model version and evidence. Only a human reviewer can set human_verified or published, enforced by a CHECK constraint requiring verified_by and verified_at.

## Consequences

Throughput is bounded by review capacity. That is acceptable: the KPI is verified quality, not volume.
