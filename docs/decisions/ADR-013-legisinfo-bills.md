# ADR-013: Federal bills from LEGISinfo, linked to Acts through the Acts' own citations

- Status: Accepted
- Date: 2026-12-22

## Context

Canada's Unfinished Record documents what was proposed as well as what became law, including bills that failed. LEGISinfo (Library of Parliament) publishes JSON for every federal bill from the 35th Parliament (1994) onward: a list per session, and a file per bill with its stages. Both files hold English and French in one document. Sessions before 35-1 return an empty list.

## Decision

**What is fetched.**
- Every session list.
- The bill file for every bill that received Royal Assent: only that file carries the statute citation (`StatuteYear`, `StatuteChapter`).
- The bill file for every bill in a session still under way, so a bill gets a new version only when that bill changes.
- Every other bill is recorded from its session list. The lists of ended sessions no longer change.

**Documents.** Each bill is an English and a French document (`CA/bill/<parl>-<session>/<number>`), `proposed_law`, sharing a language group (ADR-008) and one stored file. Migration 0005 allows one file to back several documents: the unique key moves from the file checksum to (version, checksum).

**Stages.** Events are only the dated stages the newest file gives: first, second and third reading in each House, and Royal Assent. A Royal Assent event cites the bill's own LEGISinfo document as evidence (charter §18). The source's status text, meaning the last stage reached, is kept as written. The project does not invent an event for a bill that "died on the order paper", because LEGISinfo gives no date for it.

**Dates.** The bill files give local dates. The session lists give the same values shifted by a time zone; converting them back to UTC recovers the local date. Tests pin this on a real pair (C-13, 44-1).

**Links to Acts.** Links are never built from titles or similarity. They come from the Act's own XML:
- **enacts:** the Act's `Chapter/AnnualStatuteId` is the bill's statute citation.
- **amends:** the Act cites the bill's statute in a historical note, in its recent-amendments list, or in its list of amendments not yet in force.

Links pair documents of the same language. They are rebuilt on each load. Links still at `extracted` disappear when their evidence does; links a person has reviewed are kept.

**Royal Assent by written declaration.** LEGISinfo dates it on the day both Houses were notified, which can differ from the declaration itself. When the date differs from the enacted Act's own date, the difference is logged in `audit.pipeline_events` and not resolved.

**People.** A sponsor's name and office title are kept, as part of the public record of who proposed a bill. Speeches, votes and caucus details are not extracted, and no identity attributes are inferred.

**Terms.** parl.ca reserves copyright; permission to reproduce "may be sought". Originals are kept privately for research. The S3 bucket must stay private for this source, and any public release of LEGISinfo-derived content needs a permission review first. Short factual fields (numbers, dates, citations) are what the database relies on.

## Consequences

- Bills from 1994 onward have dated stages, and the ones that became law link to the pilot Acts they enacted or amended. Bills before 1994 need other sources: Journals, annual statutes and Library of Parliament histories.
- Amendment links only reach Acts that are loaded, and only through citations the consolidated text still shows. A repealed provision's history notes can vanish from later texts. Every stored version is searched for that reason.
- A full run makes about 1,300 requests at one per second.
