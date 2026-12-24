# Curated records

Subjects that no bulk connector covers are listed one by one in [`records.json`](records.json) and loaded with `make ingest-curated`, then `make db-load` ([ADR-015](../../docs/decisions/ADR-015-curated-records.md)).

## What an entry holds

- `id`, `document_type`, `record_family`, `legal_force`, `jurisdiction_code`, `candidate_domains`
- `languages`: a title per language, and optionally the `element_id` of the part of the file that is this record (the Charter's section 15 inside the Constitution Act, 1982)
- `original`, one of:
  - `url`: an openly licensed file fetched politely (5 seconds between requests);
  - `inbox`: a file a person saved by hand under `.data/inbox/` (for sites that refuse automated access);
  - neither: a citation-only record, for sources whose terms forbid keeping a copy. The entry itself is stored as the original.
- `citation`, `published_on`, `valid_from`, and `valid_from_basis` when the date is not in the file
- `evidence`: the pages or files each fact was read from, and when
- `entered_by`, `notes` (`notes` is one per language: `{"en": …, "fr": …}`)
- `summary` (optional): one or two sentences per language, paraphrased from the cited page, shown on the record page and the timeline
- `summary_checked_on`, `summary_checked_against` (optional): when the summary was last compared with a source, and which (`cited page`, or `original text` once the decision or enacted text has been read)
- `later` (optional): what happened afterwards (repeal, replacement, apology, redress, a later decision), each item with `year`, `en`, `fr`, the `evidence` page it was read from, and optionally the `record` it points to; shown on the record page under “What came after”
- `related` (optional): ids of related records; the link shows on both records' pages
- `citation` may be a string, or one per language (`{"en": "2016 CHRT 2", "fr": "2016 TCDP 2"}`)
- `categories` (optional): suggested category codes, shown on the site and marked as waiting for the project lead's approval until `categories_approved_on` records the date they approved them

## Rules

1. Never enter a fact from memory. A fact without a file behind it says its basis, and the reviewer checks it.
2. Records load as `extracted` (with a file) or `discovered` (citation only). Only a person's review verifies them.
3. To add a subject to the review queue, map it in [`../backlog/backlog_documents.csv`](../backlog/backlog_documents.csv) and run `make review ARGS="seed"`.

## Files waiting for a person

`make ingest-curated` lists entries still waiting under `waiting_for_files`. Save each file at the path its entry names, add the page you got it from as `original.page_url`, and rerun.
