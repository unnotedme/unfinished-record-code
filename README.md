# Canada's Unfinished Record

*The evolving history of rights, equality, and justice in Canada.*

**Live site: [English](https://unnotedme.github.io/unfinished-record/en/) · [Français](https://unnotedme.github.io/unfinished-record/fr/)**

[![The home page of Canada's Unfinished Record, with a timeline of enactments from 1867 to today](docs/images/site-home.jpg)](https://unnotedme.github.io/unfinished-record/)

### A history of rights, resistance and unfinished promises.

**Canada's Unfinished Record** is an open-source historical research, data engineering and AI project documenting Canada's legislative journey toward equality, diversity, inclusion and accessibility, from Confederation in 1867 to the present.

It documents progress and regression alike: protections that were won, bills that failed, laws that restricted or denied rights, amendments and repeals, court decisions, accessibility commitments, and the gap between legal protection and lived experience.

> We are not building a database of laws that made Canada better. We are documenting who was included, who was excluded, who fought for change, what governments proposed, what became law, and what remains unfinished.

**Canada's Unfinished Record is not a legal advice service or a measure of Canada's overall equality.** It is an evolving research archive. Law texts on the site are unofficial copies; each page links to the official version.

This repository holds the code, the database schema, the research files and the decision records. The built website is published from [unnotedme/unfinished-record](https://github.com/unnotedme/unfinished-record).

---

## What's in the archive

As of the site build of 2026-12-23:

| | |
| --- | --- |
| Federal Acts, consolidated, in English and French | 947 |
| Federal regulations, each linked to the Act it is made under | 3,911 |
| Dated versions, every one traced to its original file | 18,120, back to 2003 |
| Constitutional texts | Constitution Acts 1867 and 1982, Charter s. 15 as enacted |
| Records on the site, including historical laws and court decisions | 4,905 |
| Acts with approved categories (of 14) | 202 |
| Pages on the site, in English and French | 28,063 |

- **Provinces and territories** each have a page. Their laws are listed by title, citation and official link, because their texts can't be copied yet: 6 laws and 5 agencies so far, for the Nova Scotia, Ontario and British Columbia pilot ([ADR-022](docs/decisions/ADR-022-access-models-and-linked-records.md)).
- **Federal bills:** 7,168 bills since 1994 are loaded in the database but not published, because LEGISinfo's terms don't allow it ([ADR-013](docs/decisions/ADR-013-legisinfo-bills.md)).
- **Not yet in the collection:** earlier wording of laws before 2003, most historical laws, provincial texts, and evidence of how laws worked in practice. The site's [Methods and limits](https://unnotedme.github.io/unfinished-record/en/methods/) page lists what's missing.

## How it works

```
Source connectors ─► Bronze  immutable originals, stored by SHA-256, in a versioned S3 bucket
                 ─► Silver  extracted text, sections and metadata (rebuildable from Bronze)
                 ─► Gold    PostgreSQL: documents, bitemporal legal versions, categories, audit
                 ─► Site    static bilingual website, built from Gold and the stored originals
```

Key decisions are recorded in [docs/decisions](docs/decisions/) (ADR-001 to ADR-022). The ones that shape everything else:

1. **Source-first.** Originals are stored unchanged and never replaced by summaries. Any fact on the site can be traced back to a file and its checksum ([ADR-003](docs/decisions/ADR-003-medallion-layers.md), [ADR-005](docs/decisions/ADR-005-immutable-originals.md)).
2. **Bitemporal law.** "What did the law say on that date?" and "what did we believe about it back then?" are both answerable. Corrections add rows; they never edit them ([ADR-004](docs/decisions/ADR-004-bitemporal-legal-versioning.md)).
3. **A version is a distinct text.** Files that differ only in labels share one version, and clashing texts or dates are logged for a person to review, not guessed ([ADR-011](docs/decisions/ADR-011-legal-version-identity.md)).
4. **Humans verify; AI cites its sources.** Only a named person can mark a record verified, and the database enforces it. AI may research and publish on the website, but every AI statement links to its source in the archive ([ADR-019](docs/decisions/ADR-019-ai-research.md)).
5. **Static and bilingual.** The website has no server, works without JavaScript, aims for WCAG 2.2 AA, and every page exists in English and French ([ADR-017](docs/decisions/ADR-017-static-website.md), [ADR-008](docs/decisions/ADR-008-bilingual-architecture.md), [ADR-010](docs/decisions/ADR-010-wcag-target.md)).

## Repository layout

| Folder | What's in it |
| --- | --- |
| [data-engineering/ssfa_ingest](data-engineering/ssfa_ingest/) | Connectors (Justice Laws, point-in-time, regulations, LEGISinfo, curated records), the Bronze store, the loader and the S3 upload. Python standard library only. |
| [database](database/) | SQL migrations, seeds, the migration runner and SQL assertions run against a throwaway Postgres |
| [apps/web](apps/web/README.md) | The static site builder, its checker and the deploy script |
| [research](research/) | Methodology, taxonomy, source register, categories, curated records, history images, law profiles, coverage and linked records |
| [docs](docs/) | Decision records, the GitHub Pages plan, and governance, architecture and accessibility notes |
| [tools](tools/) | The script that builds the map of Canada used on the site |
| `ai`, `ml`, `warehouse`, `infrastructure` | Placeholders for later milestones |

## Quick start

Requirements: Docker, Python 3.12+.

```bash
cp .env.example .env   # then set your own passwords
make up                # start Postgres (pgvector) and SeaweedFS (S3 storage, versioned bucket)
make db-migrate        # apply new migrations and the seeds
make test              # run the Python test suite (data pipeline and website)
make db-check          # apply the schema to a throwaway container and run the SQL assertions
```

Then fetch, load and build:

```bash
make ingest              # the 12 pilot Acts (EN + FR); add --all via the CLI for every Act
make ingest-pit          # every version since 2003 from Justice Canada's point-in-time XML
make ingest-regulations  # every consolidated federal regulation
make ingest-curated      # constitutional texts and other hand-picked records
make db-load             # load what was ingested into Postgres (safe to repeat)
make upload              # copy originals to the versioned S3 bucket (safe to repeat, never overwrites)
make site                # build the website into .data/site and check it
```

Other targets: `make ingest-history` (repository history since 2021-02-26), `make ingest-legisinfo` (federal bills since 1994, kept private), `make psql`, `make down`.

CI runs `make test` and `make db-check` on every push and pull request.

### Updating the public site

```bash
make refresh        # fetch current Acts and regulations, reload, rebuild and check the public site (about 1.5 hours)
make deploy         # dry run
make deploy PUSH=1  # publish to unnotedme/unfinished-record
```

`make refresh` never publishes on its own: the build is looked at first. More in [docs/plans/github-pages.md](docs/plans/github-pages.md).

## Pipeline details

**Ingesting.** `make ingest` writes originals to `.data/bronze/` and extracted records to `.data/silver/`. Records arrive as `extracted`: ingestion never classifies or verifies anything. When extraction improves, `python3 -m ssfa_ingest.cli justice-laws --reextract` and `justice-laws-pit --reextract` (with `PYTHONPATH=data-engineering`) rebuild every record from the stored originals without fetching anything.

**Loading.** `make db-load` checks every record again and every original against its checksum, then loads everything in one transaction, or nothing if anything is wrong. Each record becomes a document (one per language, English and French in one language group), a version with its file and source link and, for Acts, a legal instrument with bitemporal versions. Each version starts on the date of the last amendment it contains. Versions can be loaded in any order; the timeline is renumbered by superseding rows, never by editing them. Clashing texts or dates are flagged in `audit.pipeline_events` for review. Run reports and snapshot logs go to the `audit` tables.

**History coverage.** Two feeds are combined: Justice Canada's point-in-time XML (every version since 2003) and the repository's history (since 2021-02-26, which also confirms recent versions). A version in force on 2003-01-01 is shown as starting "on or before 2002-12-31": that is where Justice's data begins, and the text is older. Before that the database answers "unknown". Earlier wording needs the annual statutes, the Revised Statutes of 1985 and other primary sources.

**Bills.** `make ingest-legisinfo` records every federal bill from 1994 onward, in English and French, with reading and Royal Assent dates. Bills that became law are linked to the Acts they enacted or amended, using only the citations in the Acts' own text. A bill's status is the last stage it reached. LEGISinfo content is under parliamentary copyright, so the originals are kept privately, the bucket must stay private, and the public site build fails its checks if any bill content appears.

**Categories.** Laws are grouped into the 15 categories of the [taxonomy](research/taxonomy/taxonomy.csv) (the 15th, environmental rights and justice, added 2026-12-23 with its own inclusion test). Categories were suggested with AI help and are published only once the project lead approves them in [research/categories/acts.csv](research/categories/acts.csv) ([how](research/categories/README.md), [ADR-018](docs/decisions/ADR-018-categories.md)). Regulations take their Act's categories unless the sheet says otherwise.

**Regulations.** `python3 -m ssfa_ingest.cli regulations --acts A-0.6` fetches only the regulations made under the Acts given. After `make db-load`, each one is linked to the Act it is made under ([ADR-016](docs/decisions/ADR-016-regulations.md)).

**Local setup notes**

- `make db-migrate` applies only migrations it has not recorded, and refuses if an applied file was edited: add a new migration instead. A database whose schema was applied before tracking existed needs `./database/migrate.sh --baseline` once.
- If port 5432 is taken, set `POSTGRES_PORT` in `.env`.
- Object storage is SeaweedFS on port 8333 ([ADR-012](docs/decisions/ADR-012-seaweedfs-object-storage.md)). `make upload` copies originals and their sidecars under the same keys the database records (`bronze/<source>/<sha[:2]>/<sha>.<ext>`). Each file is checked against the hash in its name, the store rejects any body that doesn't match its declared SHA-256, each object is read back after upload, and an existing object is never overwritten.

## Roadmap

| Milestone | Scope | State |
| --- | --- | --- |
| 0 — Foundation | Repo, methodology, taxonomy, source register, schema, Docker | Done |
| 1 — Data engineering | Justice Laws, point-in-time history since 2003, regulations, LEGISinfo bills, curated records, loader | Done, apart from scheduling (Airflow) |
| 2 — Warehouse | dbt staging and marts, data quality tests | Not started |
| 3 — ML/AI | Annotated dataset, classifiers, retrieval with pgvector, sourced AI research | Categories suggested with AI help; the rest not started |
| 4 — Public platform | Bilingual static site, timeline, law pages, jurisdictions; then a search API | Site live; search API not started |
| Next | Provincial texts (starting with British Columbia's licences), history before 2003, evidence of outcomes | |

## Contributing and reporting errors

- Found a mistake on the site? Every page has a "Report an error" link, which opens an issue in [unnotedme/unfinished-record](https://github.com/unnotedme/unfinished-record/issues).
- To contribute code or research, read [CONTRIBUTING.md](CONTRIBUTING.md), the [methodology](research/methodology/methodology.md) and, for anything involving AI, [AI_GOVERNANCE.md](AI_GOVERNANCE.md).
- Security issues: see [SECURITY.md](SECURITY.md). Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Principles

- Evidence before interpretation.
- Historical accuracy and transparent methodology.
- Human oversight of AI-generated classifications.
- Respect for marginalized communities, including Indigenous data sovereignty (CARE principles).
- Accessible technology (WCAG 2.2 AA target).
- Open research and reproducible data.

## Licensing

- Code: [Apache-2.0](LICENSE). Documentation: [CC BY 4.0](docs/LICENSE-docs.txt). See [NOTICE](NOTICE).
- Data: no project-wide licence; each record keeps its source's terms, recorded in the [source register](research/source-register/sources.csv) ([ADR-009](docs/decisions/ADR-009-separate-licensing.md)).
  - Federal enactments are reproduced under the Reproduction of Federal Law Order, never as the official version.
  - LEGISinfo is under Parliament of Canada copyright: kept private until permission to republish is granted.
- [Terms of use](TERMS.md) (reviewed 2026-12-22).

*The work is not finished. Neither is the story.*
