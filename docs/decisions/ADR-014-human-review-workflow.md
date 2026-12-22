# ADR-014: Human review workflow

- Status: Superseded by ADR-018
- Date: 2026-12-22

## Context

ADR-006 says only a person may verify, but until now nothing let a person do so: every record stayed `extracted`. The methodology (§2–§4) defines what a review must record: the five inclusion tests, taxonomy domains, and impact on two dimensions, with conflicting interpretations kept side by side.

## Decision

- **One database function records a whole review**: `research.record_review`, migration 0006. It writes the inclusion assessment, domains, an optional impact interpretation, a note, the review row and the new status in one transaction. Callers cannot skip a step.
- **The rules live in the database, not the tool.**
  - The reviewer must be registered and active in `research.reviewers`. Nobody registers themselves: someone adds them by name (`--added-by`).
  - `verified` needs all five inclusion tests passed, at least one taxonomy domain, and at least one source the reviewer checked the record against.
  - `rejected` and `needs_correction` need notes saying why.
  - Every test needs an explicit yes or no; nothing defaults.
- **Status follows the latest review.** A later `needs_correction` or `rejected` clears `verified_by`/`verified_at`. Every review row is kept, so earlier verifications are not lost. A changed inclusion assessment is copied to `audit.correction_history`; `audit.status_changes` names the reviewer.
- **Interpretations accumulate.** Each review may add one; none is overwritten.
- **Each language is reviewed on its own** (ADR-008). The reviewer names the languages they actually checked. A review item closes only when every language of its record has a decision.
- **Queues come from `research.review_items`.** The first queue, `seed-backlog`, is the research backlog's 20 subjects. A person-written mapping (`research/backlog/backlog_documents.csv`) says which record stands for which subject and why. It is shown to the reviewer, who checks it. Subjects with no record yet wait as `needs_source` and open on a later `review seed` once their record exists.
- **The tool never pre-fills an answer.** `review show` prints the record, its sources, versions, bill events and links, and earlier reviews; every judgement comes from the reviewer's own command-line answers.

## Not yet decided

- **CARE review.** `research.reviewers.care_reviewer` records who is recognised for reviewing records about Indigenous peoples, but does not yet gate anything. Who may grant it, and which records require it, is for the governance group with Indigenous partners to decide, not for code.
- **Two-person verification before publishing.** Nothing publishes yet; when it does, a second reviewer could be required.
- **A web review screen.** The command line comes first; the database rules apply to any future interface.

## Consequences

Verified counts will grow slowly and stay honest: a verification always carries a named person, their five answers, their sources and a timestamp.
