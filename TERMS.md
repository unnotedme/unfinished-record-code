# Terms of use

*Reviewed before public release, 2026-12-22. These terms describe how the project treats its sources and what anyone using its outputs must respect.*

## 1. What the licences cover

| Part | Licence |
| --- | --- |
| Code | [Apache-2.0](LICENSE) |
| Documentation (this repository's own prose, diagrams, methodology) | [CC BY 4.0](docs/LICENSE-docs.txt) |
| Data collected from sources | **No project-wide licence.** Each record keeps its source's terms ([ADR-009](docs/decisions/ADR-009-separate-licensing.md)) |
| Human annotations (inclusion assessments, interpretations, notes) | To be decided by the governance group before publication; until then, not published |

## 2. The sources and what they allow

Checked against each source's own published terms on 2026-12-22. The register is [`research/source-register/sources.csv`](research/source-register/sources.csv); its `licence` column is loaded into `core.sources`.

| Source | What we may do | Conditions | Status in this project |
| --- | --- | --- | --- |
| Federal Acts and regulations (Justice Laws, its XML repository and point-in-time files) | Reproduce without charge or permission | Take due care that the text is accurate; never present it as the official version. The XML repository is also under the Open Government Licence – Canada: attribute with "Contains information licensed under the Open Government Licence – Canada." | Collected; may be republished with those notices |
| Decisions of federally constituted courts (e.g. Supreme Court of Canada) | Reproduce without charge or permission | Same as above | Not yet collected |
| LEGISinfo (Parliament of Canada) | Read and use for private research | Parliament of Canada copyright; permission to reproduce must be sought (info@parl.gc.ca) | Collected; originals and bucket kept private; **nothing republished until permission is granted** |
| BAILII (Privy Council decisions) | Read; copy with BAILII named as source | BAILII cannot license the judgments' own copyright; no storing of its HTML, no bulk or automated downloading | Cite and link only |
| Canadiana (digitized historical statutes) | Personal and non-commercial research use | No robots or automated downloading without written permission from CRKN; Héritage items are Crown copyright held by Library and Archives Canada | Manual, item-by-item use only |
| Nova Scotia legislation | Non-commercial reproduction | Commercial publication of statutes needs the Chief Legislative Counsel's approval | Not yet collected |
| United Nations | Read | All rights reserved; reproduction needs written permission | Cite and link only; prefer Canada's own publication of treaty texts |

Sources not listed here (provincial portals, CanLII, Library and Archives Canada) are used only after their terms are checked and recorded.

## 3. Rules for anyone reusing Canada's Unfinished Record outputs

1. **Not an official version of any law.** For legal purposes, consult the official publications. Reproductions here may contain errors despite our care.
2. **Keep each record's attribution and licence.** Exports carry them per record; do not strip them.
3. **Status means what it says.** Only `human_verified` records were checked by a named reviewer. `extracted` and `ai_classified` records have not been checked by a person. AI output is never verified fact ([AI_GOVERNANCE.md](AI_GOVERNANCE.md)).
4. **Interpretations are attributed, and several may coexist.** An interpretation is its reviewer's reading, not the project's verdict.
5. **Indigenous data.** Records concerning Indigenous peoples are handled under the CARE Principles. Reuse must respect any restrictions recorded on them.
6. **No inference about individuals.** Do not use the project's data to infer anyone's identity attributes.
7. **No endorsement.** No source institution endorses this project or your use of it.
8. **No warranty.** Everything is provided as is.

## 4. How the project collects

- It respects each source's rate limits and terms, identifies itself, and does not get around access controls or bot checks.
- Originals are stored unchanged and hashed, so every record can be traced to the file it came from.
- Material whose terms do not allow redistribution stays in private storage.

## 5. Corrections and takedown

Errors, or a request from a rights holder, can be reported through the website's "Report an error" page, which opens an issue in the public site repository ([unnotedme/unfinished-record](https://github.com/unnotedme/unfinished-record/issues)). Reports there are public, so they should not include personal information. Corrections are logged in `audit.correction_history`.
