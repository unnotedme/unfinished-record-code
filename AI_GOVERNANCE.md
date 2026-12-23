# AI Governance

Status: draft v0.1. Applies to every model, prompt and AI-generated artifact in Canada's Unfinished Record.

## Non-negotiable rules

1. **AI never verifies.** No model output may move a document to `human_verified` or `published`. The database enforces this: those statuses require `verified_by` and `verified_at` (see `core.documents` in `database/migrations/0001_init.sql`).
2. **Every prediction is traceable.** Each row in `ai.predictions` references a `model_registry` entry (name, version, parameters) and, where possible, the text segments it relied on (`ai.prediction_evidence`).
3. **Confidence is not truth.** High confidence never substitutes for review. AI-generated claims are never published as verified historical fact.
4. **Cite or say you can't.** The research assistant answers only from retrieved evidence, cites document, section, date and jurisdiction, and says "I could not establish this from the available primary sources" when that is the case.
5. **Separate layers.** AI outputs live in the `ai` schema; verified research lives in `research` and `legal`. They are joined for display, never merged.

## Model inventory

Kept in `ai.model_registry`. Nothing is registered yet.

## Required before any model is used on public data

- Training data provenance documented (source, licence, period, language).
- Annotation handbook and inter-annotator agreement reported.
- Evaluation split by language (EN/FR), period (historical/modern) and jurisdiction (federal/provincial/territorial).
- No leakage: versions of the same instrument stay in the same split.
- Known limitations written down.
- Hallucination and citation-faithfulness tests for any generative component.

## Indigenous materials

Public availability does not imply permission for every reuse or for AI training. Materials concerning Indigenous peoples follow the CARE Principles and any community-specific protocols, and are excluded from model training until a governance decision is recorded for them.

## Source-level AI signals

Some sources state machine-readable preferences about AI use. They are recorded in the source register and respected.

- **Justice Laws Website** (`laws-lois.justice.gc.ca`): robots.txt sets `Content-Signal: search=yes, ai-train=no, use=reference` (checked 2026-12-22). The project does not train or fine-tune models on content from that site. Retrieval and citation are consistent with `use=reference`.
- **justice-laws-xml** (Justice Canada's GitHub repository): published under the Open Government Licence – Canada, with no such signal. **Open decision:** whether the website's `ai-train=no` should also cover this copy of the same text. Until a maintainer decides, treat it as covered: retrieval only, no training.

## Corrections

Anyone can report an error. Corrections are logged in `audit.correction_history` with the previous value, the new value, the reason and the reviewer.
