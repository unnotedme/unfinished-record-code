# Approving categories

[acts.csv](acts.csv) lists every federal Act we hold, one per row. Open it in Numbers, Excel or Google Sheets.

The first 195 rows are the Acts that look relevant, each with suggested categories and a one-line reason. They were written with AI help after reading each Act's title and purpose. The other 703 are suggested as **Not in scope**.

**Nothing shows on the website until you decide.** For each row, fill in one of:

| Column | What to write | What happens |
| --- | --- | --- |
| `decision` | `yes` | The suggested categories are published |
| `decision` | `no` | The Act is not in scope and gets no category |
| `your_categories` | Codes, for example `03; 14` | These categories instead of the suggestion |
| (both empty) | | Not decided yet: no category shown |

`regulations_follow`: `yes` means the Act's regulations take its categories; `no` means they don't. It is set to `no` for eight broad Acts whose regulations cover many unrelated subjects: the Criminal Code, the Public Service Employment Act, the Canada Transportation Act, the Canada Labour Code, the Broadcasting Act, the RCMP Act, the Canada Elections Act and the Department of Employment and Social Development Act.

Save it as CSV with the same name. You can do it in several sittings: undecided rows simply wait.

## The categories

| Code | Category |
| --- | --- |
| 01 | Indigenous rights, sovereignty and reconciliation |
| 02 | Gender equality and women's rights |
| 03 | Disability rights and accessibility |
| 04 | LGBTQIA+ rights |
| 05 | Racial equality and anti-racism |
| 06 | Immigration, refugee and citizenship rights |
| 07 | Economic and social equality |
| 08 | Language and communication rights |
| 09 | Religious freedom and accommodation |
| 10 | Age equality and youth rights |
| 11 | Family, caregiving and reproductive rights |
| 12 | Housing, education and public-service equality |
| 13 | Privacy, surveillance and identity-related protections |
| 14 | Intersectional and overlapping protections |
| 15 | Environmental rights and justice |

## Environmental rights and justice (15)

Added on 2026-12-23. Most environmental law (pollution limits, permits, species, parks) is not about rights or equality, and stays out. A law takes this category only if its text does at least one of these:

1. **Recognizes an environmental right**, such as a right to a healthy environment.
2. **Addresses environmental harm that falls unequally**: on Indigenous, racialized, low-income or other groups the other categories protect, or on vulnerable populations.
3. **Makes Indigenous peoples' rights a factor in environmental decisions**: a decision-maker must take effects on those rights into account. Considering Indigenous knowledge alone does not qualify, and neither does the standard clause saying the Act does not abrogate section 35 rights.

It usually sits alongside another category (racial equality, Indigenous rights), so readers can reach a law from either one.

Suggested so far, from each Act's current text:

| Act | Test | Status |
| --- | --- | --- |
| C-15.31 Canadian Environmental Protection Act, 1999 | 1 and 2: the preamble recognizes "a right to a healthy environment as provided under this Act"; the Government must uphold environmental justice, "including the avoidance of adverse effects that disproportionately affect vulnerable populations" | Waiting in `acts.csv` |
| I-2.75 Impact Assessment Act | 3: an assessment must take into account adverse impacts on section 35 rights of Indigenous peoples, "including Indigenous women" | Waiting in `acts.csv` |
| N-16.85 National Strategy Respecting Environmental Racism and Environmental Justice Act | 2: a national strategy to assess, prevent and address environmental racism | Already approved with 05 and 01. To add 15, write `05; 01; 15` in its `your_categories` |

Looked at and not suggested: Acts that only ask for Indigenous knowledge to be considered (Fisheries Act, Species at Risk Act, Canadian Navigable Waters Act, Canada Water Agency Act, Canadian Net-Zero Emissions Accountability Act, Canadian Sustainable Jobs Act), the northern resource management and assessment Acts (already in 01), and the Federal Sustainable Development Act (intergenerational equity is not one of the tests).

## Then

```bash
make site-public
make deploy PUSH=1
```

The build stops with the row number if a cell can't be read (for example `decision = maybe` or an unknown code).
