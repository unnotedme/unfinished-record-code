-- 0005: federal bills from LEGISinfo, their stage dates, and links to the Acts they enacted
-- or amended (ADR-013).
BEGIN;

-- One stored file can evidence several documents: a bilingual LEGISinfo file backs the English
-- and the French document of a bill, and a session list backs every bill in it.
ALTER TABLE core.document_files DROP CONSTRAINT document_files_checksum_key;
ALTER TABLE core.document_files ADD CONSTRAINT document_files_version_checksum_key UNIQUE (version_id, checksum);
CREATE INDEX ON core.document_files (checksum);

ALTER TABLE legal.bills
  ADD COLUMN legisinfo_id    BIGINT,
  ADD COLUMN bill_type       TEXT,
  ADD COLUMN status_text     TEXT,            -- last stage reached, as the source words it
  ADD COLUMN statute_year    SMALLINT,
  ADD COLUMN statute_chapter INTEGER,
  ADD CONSTRAINT bills_statute_both CHECK ((statute_year IS NULL) = (statute_chapter IS NULL));
CREATE INDEX ON legal.bills (statute_year, statute_chapter);

ALTER TABLE legal.legislative_events
  ADD COLUMN source_field TEXT,
  ADD CONSTRAINT legislative_events_once UNIQUE NULLS NOT DISTINCT (bill_id, event_type, chamber, event_date);

-- Derived from the Acts' own citations, never from titles or guesses. Rebuilt by
-- legal.link_bills_to_acts(); rows a person has reviewed are kept as they are.
CREATE TABLE legal.bill_act_links (
  bill_id              UUID NOT NULL REFERENCES legal.bills(id),
  instrument_id        UUID NOT NULL REFERENCES legal.instruments(id),
  link_type            TEXT NOT NULL CHECK (link_type IN ('enacts', 'amends')),
  citation             TEXT NOT NULL,                  -- '2019, c. 10'
  bases                TEXT[] NOT NULL,                -- where the Act cites it
  amendment_dates      DATE[] NOT NULL DEFAULT '{}',   -- from the Act's RecentAmendments, if listed
  evidence_document_id UUID NOT NULL REFERENCES core.documents(id),
  verification_status  core.verification_status NOT NULL DEFAULT 'extracted',
  PRIMARY KEY (bill_id, instrument_id, link_type)
);

-- Facts of one bill from its newest record (the loader calls this only for that record), after
-- core.load_extracted_record has stored the document and file.
CREATE OR REPLACE FUNCTION legal.load_bill_facts(rec JSONB) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  b       JSONB := rec->'metadata'->'bill';
  doc_id  UUID;
  bill    UUID;
  changed BOOLEAN := FALSE;
  n       INTEGER;
BEGIN
  IF b IS NULL THEN
    RAISE EXCEPTION 'bill record % (%) has no metadata.bill', rec->>'canonical_identifier', rec->>'language';
  END IF;
  SELECT id INTO doc_id FROM core.documents
   WHERE canonical_identifier = rec->>'canonical_identifier' AND language = rec->>'language';

  SELECT id INTO bill FROM legal.bills WHERE document_id = doc_id;
  IF bill IS NULL THEN
    INSERT INTO legal.bills (document_id, bill_number, parliament, session, chamber)
    VALUES (doc_id, b->>'number', (b->>'parliament')::smallint, (b->>'session')::smallint, b->>'chamber')
    RETURNING id INTO bill;
    changed := TRUE;
  END IF;
  UPDATE legal.bills SET
    legisinfo_id = (b->>'legisinfo_id')::bigint,
    bill_type = b->>'bill_type',
    status_text = b->'status'->>(rec->>'language'),
    statute_year = (b->'statute'->>'year')::smallint,
    statute_chapter = (b->'statute'->>'chapter')::integer
  WHERE id = bill AND (legisinfo_id, bill_type, status_text, statute_year, statute_chapter)
        IS DISTINCT FROM ((b->>'legisinfo_id')::bigint, b->>'bill_type', b->'status'->>(rec->>'language'),
                          (b->'statute'->>'year')::smallint, (b->'statute'->>'chapter')::integer);
  GET DIAGNOSTICS n = ROW_COUNT;
  changed := changed OR n > 0;

  -- Events: exactly the dated stages the newest file gives. A Royal Assent cites this bill's
  -- own LEGISinfo document as its evidence (charter §18), never an inference.
  IF to_regclass('pg_temp._events') IS NULL THEN
    CREATE TEMP TABLE _events (event_type legal.legislative_event_type, chamber TEXT,
                                           event_date DATE, source_field TEXT) ON COMMIT DROP;
  ELSE
    TRUNCATE _events;
  END IF;
  INSERT INTO _events
  SELECT (e->>'type')::legal.legislative_event_type, e->>'chamber', (e->>'date')::date, e->>'source_field'
    FROM jsonb_array_elements(COALESCE(b->'events', '[]')) e;

  DELETE FROM legal.legislative_events le
   WHERE le.bill_id = bill
     AND NOT EXISTS (SELECT 1 FROM _events e WHERE e.event_type = le.event_type
                       AND e.chamber IS NOT DISTINCT FROM le.chamber AND e.event_date = le.event_date);
  GET DIAGNOSTICS n = ROW_COUNT;
  changed := changed OR n > 0;
  INSERT INTO legal.legislative_events (bill_id, event_type, event_date, chamber, source_document_id, source_field)
  SELECT bill, e.event_type, e.event_date, e.chamber, doc_id, e.source_field FROM _events e
  ON CONFLICT ON CONSTRAINT legislative_events_once DO NOTHING;
  GET DIAGNOSTICS n = ROW_COUNT;
  changed := changed OR n > 0;

  RETURN CASE WHEN changed THEN 'bill_facts_updated' ELSE 'unchanged' END;
END $$;

CREATE OR REPLACE FUNCTION core.load_bill_record(rec JSONB, f JSONB) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  outcome TEXT;
  facts   TEXT;
BEGIN
  outcome := core.load_extracted_record(rec, f);
  facts := legal.load_bill_facts(rec);
  RETURN CASE WHEN outcome = 'unchanged' AND facts <> 'unchanged' THEN facts ELSE outcome END;
END $$;

-- Link bills to Acts in the same language, using the citations each Act's stored versions make:
--   enacts : the Act's own Chapter/AnnualStatuteId is the bill's statute citation
--   amends : the Act cites the bill's statute in its history or amendment lists
-- Royal Assent dates that differ from the enacted Act's own date are logged, not resolved.
CREATE OR REPLACE FUNCTION legal.link_bills_to_acts() RETURNS JSONB
LANGUAGE plpgsql AS $$
DECLARE
  added INTEGER; removed INTEGER; mismatched INTEGER;
BEGIN
  IF to_regclass('pg_temp._cites') IS NULL THEN
    CREATE TEMP TABLE _cites (instrument_id UUID, document_id UUID, language TEXT, link_type TEXT,
    year INTEGER, chapter INTEGER, bases TEXT[], dates DATE[], enacted_on DATE) ON COMMIT DROP;
  ELSE
    TRUNCATE _cites;
  END IF;

  INSERT INTO _cites
  SELECT i.id, d.id, d.language, 'enacts', (v.metadata->'enacted_by'->>'year')::int,
         (v.metadata->'enacted_by'->>'chapter')::int, ARRAY['annual-statute-id'], '{}',
         max((v.metadata->>'enacted_on')::date)
    FROM legal.instruments i
    JOIN core.documents d ON d.id = i.document_id
    JOIN core.document_versions v ON v.document_id = d.id
   WHERE d.document_type = 'act' AND v.metadata ? 'enacted_by' AND jsonb_typeof(v.metadata->'enacted_by') = 'object'
   GROUP BY 1, 2, 3, 5, 6;

  INSERT INTO _cites
  SELECT i.id, d.id, d.language, 'amends', (c->>'year')::int, (c->>'chapter')::int,
         ARRAY(SELECT DISTINCT x FROM unnest(array_agg(b.basis)) x ORDER BY 1),
         COALESCE(ARRAY(SELECT DISTINCT x FROM unnest(array_agg(dt.d)) x WHERE x IS NOT NULL ORDER BY 1), '{}'),
         NULL
    FROM legal.instruments i
    JOIN core.documents d ON d.id = i.document_id
    JOIN core.document_versions v ON v.document_id = d.id
    CROSS JOIN LATERAL jsonb_array_elements(COALESCE(v.metadata->'amending_citations', '[]')) c
    CROSS JOIN LATERAL jsonb_array_elements_text(c->'bases') b(basis)
    LEFT JOIN LATERAL (SELECT (x)::date AS d FROM jsonb_array_elements_text(c->'dates') x) dt ON TRUE
   WHERE d.document_type = 'act'
   GROUP BY 1, 2, 3, 5, 6;
  -- An Act's history cites its own enacting statute; that is the enactment, not an amendment.
  DELETE FROM _cites a USING _cites e
   WHERE a.link_type = 'amends' AND e.link_type = 'enacts' AND a.instrument_id = e.instrument_id
     AND a.year = e.year AND a.chapter = e.chapter;

  IF to_regclass('pg_temp._links') IS NULL THEN
    CREATE TEMP TABLE _links (bill_id UUID, instrument_id UUID, link_type TEXT, citation TEXT,
    bases TEXT[], dates DATE[], evidence UUID) ON COMMIT DROP;
  ELSE
    TRUNCATE _links;
  END IF;
  INSERT INTO _links
  SELECT bl.id, c.instrument_id, c.link_type, c.year || CASE WHEN c.language = 'fr' THEN ', ch. ' ELSE ', c. ' END || c.chapter,
         c.bases, c.dates, c.document_id
    FROM _cites c
    JOIN legal.bills bl ON bl.statute_year = c.year AND bl.statute_chapter = c.chapter
    JOIN core.documents bd ON bd.id = bl.document_id AND bd.language = c.language;

  DELETE FROM legal.bill_act_links l
   WHERE l.verification_status IN ('discovered', 'ingested', 'extracted')
     AND NOT EXISTS (SELECT 1 FROM _links x WHERE x.bill_id = l.bill_id AND x.instrument_id = l.instrument_id
                       AND x.link_type = l.link_type);
  GET DIAGNOSTICS removed = ROW_COUNT;

  INSERT INTO legal.bill_act_links (bill_id, instrument_id, link_type, citation, bases, amendment_dates, evidence_document_id)
  SELECT bill_id, instrument_id, link_type, citation, bases, dates, evidence FROM _links
  ON CONFLICT (bill_id, instrument_id, link_type) DO UPDATE
     SET citation = EXCLUDED.citation, bases = EXCLUDED.bases, amendment_dates = EXCLUDED.amendment_dates,
         evidence_document_id = EXCLUDED.evidence_document_id
   WHERE legal.bill_act_links.verification_status IN ('discovered', 'ingested', 'extracted')
     AND (legal.bill_act_links.citation, legal.bill_act_links.bases, legal.bill_act_links.amendment_dates)
         IS DISTINCT FROM (EXCLUDED.citation, EXCLUDED.bases, EXCLUDED.amendment_dates);
  GET DIAGNOSTICS added = ROW_COUNT;

  UPDATE legal.bills bl SET enacted_instrument_id = l.instrument_id
    FROM legal.bill_act_links l
   WHERE l.bill_id = bl.id AND l.link_type = 'enacts' AND bl.enacted_instrument_id IS DISTINCT FROM l.instrument_id;

  WITH m AS (
    SELECT bd.canonical_identifier AS bill, ad.canonical_identifier AS act, bd.language,
           le.event_date AS legisinfo_royal_assent, c.enacted_on AS act_enacted_on
      FROM legal.bill_act_links l
      JOIN legal.bills bl ON bl.id = l.bill_id
      JOIN core.documents bd ON bd.id = bl.document_id
      JOIN legal.legislative_events le ON le.bill_id = bl.id AND le.event_type = 'royal_assent'
      JOIN _cites c ON c.instrument_id = l.instrument_id AND c.link_type = 'enacts'
      JOIN core.documents ad ON ad.id = c.document_id
     WHERE l.link_type = 'enacts' AND c.enacted_on IS NOT NULL AND c.enacted_on <> le.event_date
       AND NOT EXISTS (SELECT 1 FROM audit.pipeline_events p WHERE p.message = 'royal_assent_date_differs'
                         AND p.context->>'bill' = bd.canonical_identifier AND p.context->>'language' = bd.language
                         AND p.context->>'act_enacted_on' = c.enacted_on::text
                         AND p.context->>'legisinfo_royal_assent' = le.event_date::text))
  INSERT INTO audit.pipeline_events (level, message, context)
  SELECT 'warning', 'royal_assent_date_differs', to_jsonb(m) FROM m;
  GET DIAGNOSTICS mismatched = ROW_COUNT;

  RETURN jsonb_build_object('links_written', added, 'links_removed', removed,
                            'new_date_warnings', mismatched,
                            'links', (SELECT count(*) FROM legal.bill_act_links));
END $$;

COMMIT;
