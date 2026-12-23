# Research Methodology

Version 0.1 · Draft · December 2026

This document defines what Canada's Unfinished Record records, how a record gets in, and how it becomes trustworthy. The machine-readable versions of its vocabularies are in [`../taxonomy/vocabularies.json`](../taxonomy/vocabularies.json); the database enforces the same values.

## 1. Record families

| Family | Examples |
| --- | --- |
| A. Legislative | Bills, Acts, regulations, constitutional amendments, repeals, municipal bylaws |
| B. Parliamentary and government | Debates, committee reports, royal commissions, white papers, consultations |
| C. Judicial and rights | Court and tribunal decisions, human rights commission decisions |
| D. Historical and implementation | Historical policies, inquiries, audits, implementation reports, outcome statistics |

Every record states its **legal force** (`binding_law`, `proposed_law`, `judicial_authority`, `policy`, `international_commitment`, `evidence_only`). A bill is not an Act; an announcement is not a commitment.

## 2. Inclusion tests

A candidate record is included only if it passes all five, and the reviewer records the result of each:

1. **Canadian connection** — concerns Canada, a Canadian jurisdiction, or a Canadian commitment.
2. **Historical relevance** — falls within 1867–2026, or is explicitly linked pre-Confederation context (stored in the separate `historical_context` collection).
3. **Substantive relevance** — concerns equality, discrimination, identity, rights, accessibility, accommodation, inclusion, or a relevant restriction.
4. **Research relevance** — helps explain how a right or policy developed, was limited, enforced or implemented.
5. **Source traceability** — links to an identifiable source, archive or responsible institution.

Discriminatory laws and failed proposals are included. News articles and community archives are included as context or evidence, never as legal authority.

## 3. Classification

A record can belong to several taxonomy domains (see [`taxonomy.csv`](../taxonomy/taxonomy.csv)). Impact is described on two independent dimensions, never as good/bad:

- **Document function**: protective, restrictive, administrative, declaratory, remedial, procedural, mixed, undetermined.
- **Historical effect**: expanded/restricted legal recognition, expanded/restricted access to rights, changed enforcement mechanisms, established government responsibilities, reproduced structural exclusion, effect not established.

A record may carry several effects, and conflicting interpretations are stored side by side, each with its reviewer, rationale and sources. Nothing forces consensus.

## 4. Lifecycle and verification statuses

`discovered → ingested → extracted → ai_classified → pending_review → human_verified → published`, with `rejected` and `needs_correction` as exits.

- AI classification can move a record at most to `ai_classified` / `pending_review`.
- `human_verified` and `published` require a named reviewer and a timestamp (database-enforced).
- KPIs report each status separately: discovered ≠ ingested ≠ classified ≠ verified.
- How a review is recorded, and the rules the database applies, are in [ADR-014](../../docs/decisions/ADR-014-human-review-workflow.md).

## 5. Source hierarchy (evidentiary authority, not whose experience matters)

1. Official legislation · 2. Official parliamentary records · 3. Official court decisions · 4. Government archives · 5. Academic publications · 6. Reputable journalism · 7. Community and advocacy archives.

Community sources can be the primary evidence for lived experience even though they are not legal authority for what a statute says.

## 6. Dates

- Store each legal event separately: introduction, readings, Royal Assent, coming into force (per section where needed), repeal.
- Never infer Royal Assent from an unrelated parliamentary event.
- Record date precision (`day`, `month`, `year`). A year-only date is stored as 1 January with precision `year` and displayed as the year only.
- A legal version is a distinct text, and starts on the date of the last amendment it contains, not on the source's point-in-time label ([ADR-011](../../docs/decisions/ADR-011-legal-version-identity.md)). Where the source disagrees with itself, the record is flagged for review rather than resolved automatically.

## 7. Coverage honesty

Historical periods are not equally documented. Early parliamentary debates were partly reconstructed from newspaper accounts, and federal point-in-time XML starts well after 1867. Each source carries coverage notes, and published analytics state their coverage limits. Federal consolidated text in the collection reaches back to the version in force on 1 January 2003, shown as starting "on or before 2002-12-31"; questions about earlier wording need the annual statutes, the 1985 revision or other primary sources. Analytics measure legislative activity, not how equitable society became.

- **Bills:** LEGISinfo covers federal bills from 1994 (35th Parliament). Earlier bills, including failed ones, need the Journals of the House and Senate and the annual statutes. A bill's link to an Act is recorded only when the Act's own text cites the bill's statute chapter (ADR-013).

## 8. Governance of sensitive material

- Preserve source wording without endorsing it.
- Do not infer an individual's gender identity, sexuality, race or disability.
- Minimize identifiable information about vulnerable individuals.
- Distinguish historical legal categories from contemporary identity terms (`population_groups.historical_terms`).
- Indigenous materials follow CARE Principles and community protocols; public availability is not permission for every reuse.

## Open questions

- Annotation handbook and inter-annotator agreement threshold (target: Cohen's κ to be set after the first 50-document pilot).
- Treatment of pre-1867 colonial law that remained in force after Confederation.
- Partnership model for Indigenous-language materials.
