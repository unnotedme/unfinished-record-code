# ADR-015: Curated records for subjects without a bulk source

- Status: Accepted
- Date: 2026-12-22

## Context

Half the research backlog has no source that a connector can read in bulk. The Constitution is not in Justice Canada's XML, and the Justice Laws website refuses automated access. Old annual statutes are scanned at Canadiana, whose terms forbid automated downloading. The Privy Council's decisions are at BAILII, which forbids storing copies, and the UN reserves all rights.

## Decision

- **One reviewed list:** `research/curated/records.json` lists such records one by one, with the evidence for each fact. It is loaded by the `curated` connector through the same bronze, silver and loader path as every other source.
- **Three kinds of original:**
  - an openly licensed file fetched politely;
  - a file a person downloaded by hand into `.data/inbox/`;
  - for sources whose terms forbid keeping a copy, the entry itself, stored under the source `ssfa-curated`, with the cited source in metadata.
- **One file, several records:** a file can back several records. Each record names its part (`element_id`) and gets its own text hash, so a section can have its own version history.
- **Facts without a file are marked:** dates not present in the file are entered with their basis (for example "proclamation, still needed as evidence"). The records stay `extracted` or `discovered` until a person reviews them.
- **Original enactments of the Constitution:** these come from legislation.gov.uk (Open Government Licence v3.0): the British North America Act, 1867, and the Canada Act 1982 with the Constitution Act, 1982 in English and French. They are the texts as enacted, not Canada's consolidation as amended.

## Consequences

- Subjects open for review as soon as an entry and a mapping exist.
- Bot checks, terms and copyright are respected: anything that needs a person's hands waits in the inbox.
- Canada's consolidated Constitution Acts still need a hand download from Justice Laws.
