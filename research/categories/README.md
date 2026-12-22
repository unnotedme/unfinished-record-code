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

## Then

```bash
make site-public
make deploy PUSH=1
```

The build stops with the row number if a cell can't be read (for example `decision = maybe` or an unknown code).
