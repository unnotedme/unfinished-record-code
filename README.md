# Canada's Unfinished Record

*The evolving history of rights, equality, and justice in Canada.*

### A history of rights, resistance and unfinished promises.

**Canada's Unfinished Record** is an open-source historical research, data engineering and AI project documenting Canada's legislative journey toward equality, diversity, inclusion and accessibility, from Confederation in 1867 to the present.

It documents progress and regression alike: protections that were won, bills that failed, laws that restricted or denied rights, amendments and repeals, court decisions, accessibility commitments, and the gap between legal protection and lived experience.

> We are not building a database of laws that made Canada better. We are documenting who was included, who was excluded, who fought for change, what governments proposed, what became law, and what remains unfinished.

**Canada's Unfinished Record is not a legal advice service or a measure of Canada's overall equality.** It is an evolving research archive.

---

## Status

**Milestone 1 (Data engineering) in progress.** Nothing in this repository is a verified historical record yet. See [What exists today](#what-exists-today).

## What exists today

| Area | Where | State |
| --- | --- | --- |
| Research methodology and inclusion criteria | [research/methodology/methodology.md](research/methodology/methodology.md) | Draft v0.1 |
| DEI research taxonomy (14 domains) | [research/taxonomy/taxonomy.csv](research/taxonomy/taxonomy.csv) | Draft |
| Controlled vocabularies | [research/taxonomy/vocabularies.json](research/taxonomy/vocabularies.json) | Draft |
| Jurisdiction registry (federal + 13) | [research/taxonomy/jurisdictions.csv](research/taxonomy/jurisdictions.csv) | Complete for MVP |
| Source register | [research/source-register/sources.csv](research/source-register/sources.csv) | P0–P2 sources |
| Research backlog (first 20 subjects) | [research/backlog/seed_backlog.csv](research/backlog/seed_backlog.csv) | Queued for review: 14 subjects mapped to a loaded record (1 verified), 6 waiting for a source |
| PostgreSQL schema incl. bitemporal legal versions | [database/migrations/](database/migrations/) | Applied and tested against Postgres 17 + pgvector |
| Local infrastructure | [docker-compose.yml](docker-compose.yml) | Postgres + pgvector (pilot loaded) and SeaweedFS S3 storage with a versioned `ssfa-data` bucket holding every original (3,385 files), both running locally |
| Upload of originals to S3 | [upload.py](data-engineering/ssfa_ingest/upload.py), [s3.py](data-engineering/ssfa_ingest/s3.py) | Tested; 6,770 files (originals and sidecars) uploaded and verified |
| Common connector interface + immutable bronze store | [data-engineering/ssfa_ingest/](data-engineering/ssfa_ingest/) | Tested, stdlib only |
| Justice Laws connector (consolidated federal Acts, EN/FR) | [justice_laws.py](data-engineering/ssfa_ingest/connectors/federal/justice_laws.py) | Tested; all 898 consolidated Acts × 2 languages (current files), plus repository history since 2021-02-26 for the 12 pilot Acts (104 files) |
| Point-in-time connector (every version since 2003, FTP) | [justice_laws_pit.py](data-engineering/ssfa_ingest/connectors/federal/justice_laws_pit.py) | Tested; 226 versions of the 12 pilot Acts fetched. Full history for every Act (about 24,000 files, 3.9 GB, 4 hours) not fetched yet |
| LEGISinfo connector (federal bills since 1994, EN/FR) | [legisinfo.py](data-engineering/ssfa_ingest/connectors/federal/legisinfo.py), [0005](database/migrations/0005_bills.sql) | Tested and loaded: 7,168 bills (1994–2026) × EN/FR, 14,009 dated stages per language, 10,321 bill-to-Act links (340 enactments and 4,820 amendments per language, across 869 of the 1,092 bills with a public statute chapter; most of the rest are supply Acts, which are not consolidated); list and bill-file dates agree for all 1,263 bills that have both |
| Curated records (subjects with no bulk source): Constitution Acts 1867 and 1982 and Charter s. 15 as enacted, Persons Case citation; 6 entries waiting for hand-downloaded files | [curated.py](data-engineering/ssfa_ingest/connectors/curated.py), [records.json](research/curated/records.json), [ADR-015](docs/decisions/ADR-015-curated-records.md) | Tested and loaded |
| Dashboard export (every dataset from one command) | [dashboard.py](data-engineering/ssfa_ingest/dashboard.py) | `make dashboard-export`; the files are then uploaded to the dashboard artifact |
| Federal regulations (EN and FR) linked to their enabling Acts | [justice_regulations.py](data-engineering/ssfa_ingest/connectors/federal/justice_regulations.py), [ADR-016](docs/decisions/ADR-016-regulations.md) | Tested; Accessible Canada Act and Canada Disability Benefit Act regulations loaded, full set being fetched |
| Website: bilingual static site built from the database, checked on every build (`make site`) | [apps/web](apps/web/README.md), [ADR-017](docs/decisions/ADR-017-static-website.md) | **Live at https://unnotedme.github.io/unfinished-record/** (published 2026-12-22; [how to update](docs/plans/github-pages.md)) |
| Loader: silver records → Postgres, with version history | [load.py](data-engineering/ssfa_ingest/load.py), [0002](database/migrations/0002_silver_loader.sql), [0003](database/migrations/0003_version_history.sql), [0004](database/migrations/0004_point_in_time.sql) | Tested on throwaway Postgres 17: 212 versions back to 2003, no clashes, reload is a no-op, upgrade path and fresh load give identical timelines |
| Categories: AI-assisted suggestions for all 898 Acts, published once approved | [research/categories/acts.csv](research/categories/acts.csv), [ADR-018](docs/decisions/ADR-018-categories.md) | All suggestions approved by the project lead and published 2026-12-22 (195 Acts in scope) |
| History of rights: filterable timeline of Acts, changes, constitutional texts and court decisions, with openly licensed images | [research/history/](research/history/images.json), [ADR-020](docs/decisions/ADR-020-history-and-images.md) | Built; 11 images |
| Law pages as research profiles: at a glance, the law's own purpose section, its parts, provenance; full sourced profile for the Accessible Canada Act | [research/profiles/](research/profiles/README.md), [ADR-019](docs/decisions/ADR-019-ai-research.md) | Built; 1 full profile (pilot) |
| Research coverage: provincial, territorial and pilot city sources registered, with what was checked and collected | [research/source-register/coverage.csv](research/source-register/coverage.csv), [ADR-021](docs/decisions/ADR-021-provincial-municipal-coverage.md) | Registered; nothing provincial collected yet |
| Jurisdiction pages for every province and territory; laws listed by link when their text cannot be copied; five access models | [research/external/records.csv](research/external/records.csv), [ADR-022](docs/decisions/ADR-022-access-models-and-linked-records.md) | Built; 6 laws and 5 agencies listed for the NS, ON and BC pilot |
| Architecture decision records | [docs/decisions/](docs/decisions/) | ADR-001 to ADR-022 |
| AI governance | [AI_GOVERNANCE.md](AI_GOVERNANCE.md) | Draft |

## Quick start

Requirements: Docker, Python 3.12+.

```bash
cp .env.example .env
make up          # start Postgres (pgvector) and SeaweedFS (S3 storage, versioned bucket)
make db-migrate  # apply new migrations (tracked in public.schema_migrations) and the seeds
make test        # run the Python test suite
make db-check    # apply the schema to a throwaway container and run SQL assertions
make ingest      # fetch the 12 pilot Acts (EN + FR) from Justice Canada's XML repository; add --all via the CLI for every Act
make ingest-history  # also fetch every earlier copy since 2021-02-26 (one GitHub API request per file)
make ingest-pit  # every version since 2003 from Justice Canada's point-in-time XML (FTP, about 5 minutes)
make ingest-legisinfo  # every federal bill since 1994 from LEGISinfo (about 25 minutes)
make db-load     # load what was ingested into Postgres (safe to repeat)
make upload      # copy originals to the versioned S3 bucket (safe to repeat, never overwrites)
```

`make ingest` writes originals to `.data/bronze/` and extracted records to `.data/silver/justice-laws-xml/records.jsonl`. Records arrive as `extracted`: ingestion never classifies or verifies anything.

`make db-load` checks every record again and every original against its checksum, then loads everything in one transaction, or nothing if anything is wrong. Each record becomes a document (one per language, English and French in one language group), a version with its file, its source link and, for Acts, a legal instrument with bitemporal versions. A legal version is a distinct text: files that differ only in labels share one, and each version starts on the date of the last amendment it contains ([ADR-011](docs/decisions/ADR-011-legal-version-identity.md)). Versions can be loaded in any order; the timeline is renumbered by superseding rows, never by editing them. Clashing texts or dates are flagged in `audit.pipeline_events` for review, not resolved. Documents a reviewer has already touched keep their title and status. Run reports and snapshot logs go to the `audit` tables.

When extraction improves, `python3 -m ssfa_ingest.cli justice-laws --reextract` and `justice-laws-pit --reextract` (with `PYTHONPATH=data-engineering`) rebuild every record from the stored originals without fetching anything; the loader keeps the latest extraction of each file.

**History coverage.** Two feeds are combined: Justice Canada's point-in-time XML (every version since 2003) and the repository's history (since 2021-02-26, which also confirms recent versions). A version in force on 2003-01-01 is shown as starting "on or before 2002-12-31": that is where Justice's data begins, and the text is older. Before that the database answers "unknown". Earlier wording needs the annual statutes, the Revised Statutes of 1985 and other primary sources.

**Bills.** `make ingest-legisinfo` records every federal bill from 1994 onward, in English and French, with reading and Royal Assent dates. Bills that became law are linked to the Acts they enacted or amended, using only the citations in the Acts' own text ([ADR-013](docs/decisions/ADR-013-legisinfo-bills.md)). A bill's status is the last stage it reached: one from an ended session shown "at second reading" went no further. LEGISinfo content is under parliamentary copyright, so the originals are kept privately and the bucket must stay private.

**Categories.** Laws are grouped into the 14 categories of the taxonomy. Categories were suggested with AI help and are published only once the project lead approves them in [research/categories/acts.csv](research/categories/acts.csv) (how: [research/categories/README.md](research/categories/README.md), decision: [ADR-018](docs/decisions/ADR-018-categories.md)). Regulations take their Act's categories. The earlier per-record review workflow was removed (ADR-018); its tables stay in the database.

**Regulations.** `make ingest-regulations` fetches every consolidated federal regulation, and `python3 -m ssfa_ingest.cli regulations --acts A-0.6` fetches only those made under the Acts given. After `make db-load`, each one is linked to the Act it is made under ([ADR-016](docs/decisions/ADR-016-regulations.md)).

**Notes for local setup**

- `make db-migrate` applies only migrations it has not recorded, and refuses if an applied file was edited: add a new migration instead. A database whose schema was applied before tracking existed needs `./database/migrate.sh --baseline` once.
- If port 5432 is taken, set `POSTGRES_PORT` in `.env` (this machine uses 5434).
- Object storage is SeaweedFS on port 8333, replacing MinIO, whose images stopped being published ([ADR-012](docs/decisions/ADR-012-seaweedfs-object-storage.md)). `make upload` copies originals and their sidecars from `.data/bronze/` under the same keys the database records (`bronze/<source>/<sha[:2]>/<sha>.<ext>`). Each file is checked against the hash in its name first; the store rejects any body that doesn't match its declared SHA-256; each object is read back after upload; an existing object is skipped if identical and never overwritten if not. The snapshot logs are not uploaded: they change, and their contents are in the `audit` tables.

## Architecture in one picture

```
Source connectors ─► Bronze (immutable originals, checksums)
                 ─► Silver (extracted text, sections, metadata)
                 ─► Gold (verified, research-ready, bitemporal)
                 ─► AI services (classification, retrieval; never auto-verified)
                 ─► API + accessible public interface
```

Key decisions are recorded in [docs/decisions](docs/decisions/). The three that shape everything else:

1. **Source-first.** Originals are stored immutably and never replaced by summaries (ADR-005).
2. **Bitemporal law.** "What did the law say in 1990?" and "what did we know in 2026?" are both answerable (ADR-004).
3. **Humans verify; AI cites its sources.** Only a named person can mark a record verified, and the database enforces it. AI may research and publish on the website, but every AI statement links to its source in the archive (ADR-019, replacing ADR-006).

## Roadmap

| Milestone | Scope | State |
| --- | --- | --- |
| 0 — Foundation | Repo, methodology, taxonomy, source register, ERD, Docker | Done |
| 1 — Data engineering | Justice Laws XML connector ✓, loading into Postgres ✓, version history 2003– ✓ (git history and point-in-time XML), LEGISinfo adapter, regulations, Airflow | **In progress** |
| 2 — Warehouse | dbt staging/marts, data quality tests | |
| 3 — ML/AI | Pilot annotated dataset, baseline classifier, NER, chunking, RAG prototype | |
| 4 — Public platform | FastAPI, archive search, timeline, document pages, accessibility testing | Static site started (ADR-017) |

## Principles

- Evidence before interpretation.
- Historical accuracy and transparent methodology.
- Human oversight of AI-generated classifications.
- Respect for marginalized communities, including Indigenous data sovereignty.
- Accessible technology (WCAG 2.2 AA target).
- Open research and reproducible data.

## Licensing

- Code: [Apache-2.0](LICENSE). Documentation: [CC BY 4.0](docs/LICENSE-docs.txt). See [NOTICE](NOTICE).
- Data: no project-wide licence; each record keeps its source's terms, checked against each source's published terms and recorded in the [source register](research/source-register/sources.csv) ([ADR-009](docs/decisions/ADR-009-separate-licensing.md)).
  - Federal enactments are reproduced under the Reproduction of Federal Law Order, never as the official version.
  - LEGISinfo is under Parliament of Canada copyright: kept private until permission to republish is granted.
- [Terms of use](TERMS.md) (reviewed 2026-12-22).

*The work is not finished. Neither is the story.*
