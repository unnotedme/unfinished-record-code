-- SQL assertions run by database/check.sh against a fresh database.
\set ON_ERROR_STOP 1

DO $$
DECLARE
  doc UUID; src_doc UUID; inst UUID; v1 UUID; ok BOOLEAN;
BEGIN
  ASSERT (SELECT count(*) FROM taxonomy.rights_categories) = 14, 'taxonomy has 14 domains';
  ASSERT (SELECT count(*) FROM taxonomy.jurisdictions WHERE level IN ('provincial','territorial')) = 13, '13 provinces and territories';

  -- 1. AI cannot verify: human_verified without a reviewer must fail.
  BEGIN
    INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code, verification_status)
    VALUES ('TEST/1', 'x', 'legislative', 'act', 'binding_law', 'en', 'CA', 'human_verified');
    RAISE EXCEPTION 'FAIL: human_verified accepted without reviewer';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code, verification_status, verified_by, verified_at)
  VALUES ('TEST/act', 'Test Act', 'legislative', 'act', 'binding_law', 'en', 'CA', 'human_verified', 'reviewer-a', now())
  RETURNING id INTO doc;
  src_doc := doc;

  -- 2. Bilingual versions coexist under one identifier.
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code)
  VALUES ('TEST/act', 'Loi d''essai', 'legislative', 'act', 'binding_law', 'fr', 'CA');

  INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code) VALUES (doc, 'act', 'CA') RETURNING id INTO inst;

  -- 3. Bitemporal versions: 1977 original, 1996 amendment.
  INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_to, source_document_id, recorded_at)
  VALUES (inst, 1, '1977-01-01', '1996-06-20', src_doc, '2026-01-01') RETURNING id INTO v1;
  INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, source_document_id, recorded_at)
  VALUES (inst, 2, '1996-06-20', src_doc, '2026-01-01');

  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '1990-01-01')) = 1, 'law in 1990 is v1';
  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '2020-01-01')) = 2, 'law in 2020 is v2';

  -- 4. Overlapping current versions are rejected.
  BEGIN
    INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, source_document_id)
    VALUES (inst, 3, '1990-01-01', src_doc);
    RAISE EXCEPTION 'FAIL: overlapping version accepted';
  EXCEPTION WHEN exclusion_violation THEN NULL;
  END;

  -- 5. Correction: in 2026-06 we learn v1 actually began in 1978. Supersede, don't update.
  UPDATE legal.legal_versions SET superseded_at = '2026-06-01' WHERE id = v1;
  INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_to, source_document_id, recorded_at)
  VALUES (inst, 1, '1978-03-01', '1996-06-20', src_doc, '2026-06-01');

  ASSERT NOT EXISTS (SELECT 1 FROM legal.version_in_force(inst, '1977-06-01')), 'now known: nothing in force mid-1977';
  ASSERT (SELECT count(*) FROM legal.version_in_force_as_known(inst, '1977-06-01', '2026-03-01')) = 1,
         'as known in March 2026: v1 in force mid-1977';

  -- 6. Royal Assent cannot be recorded without its own evidence.
  BEGIN
    INSERT INTO legal.bills (document_id, bill_number) VALUES (doc, 'C-0');
    INSERT INTO legal.legislative_events (bill_id, event_type, event_date)
    SELECT id, 'royal_assent', '1977-07-14' FROM legal.bills WHERE bill_number = 'C-0';
    RAISE EXCEPTION 'FAIL: royal assent without source accepted';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- 7. Status changes are audited.
  ASSERT (SELECT count(*) FROM audit.status_changes WHERE document_id = doc) = 1, 'status insert audited';

  RAISE NOTICE 'All schema checks passed';
END $$;

-- Loader rules (migration 0002): core.load_extracted_record()
DO $$
DECLARE
  base JSONB := jsonb_build_object(
    'canonical_identifier', 'TEST/act/L-1', 'title', 'Loader Test Act', 'record_family', 'legislative',
    'document_type', 'act', 'legal_force', 'binding_law', 'language', 'en', 'jurisdiction_code', 'CA',
    'source_id', 'justice-laws-xml', 'source_identifier', 'eng/acts/L-1.xml',
    'source_url', 'https://example.test/L-1.xml', 'retrieved_at', '2026-01-01T00:00:00Z',
    'verification_status', 'extracted', 'published_on', '2020-01-01',
    'language_group_id', '00000000-0000-5000-8000-000000000001', 'metadata', '{}'::jsonb);
  f JSONB := '{"uri": "bronze/test/x.xml", "mime_type": "application/xml", "size": 10}';
  inst UUID; doc UUID; before_change TIMESTAMPTZ; r TEXT;
BEGIN
  ASSERT core.load_extracted_record(base || '{"checksum": "1111111111111111111111111111111111111111111111111111111111111111"}', f) = 'new_document', 'L1 first load';
  ASSERT core.load_extracted_record(base || '{"checksum": "1111111111111111111111111111111111111111111111111111111111111111"}', f) = 'unchanged', 'L2 reload is a no-op';

  -- New consolidation file, same point-in-time date: new file, same legal version.
  ASSERT core.load_extracted_record(base || '{"checksum": "2222222222222222222222222222222222222222222222222222222222222222", "retrieved_at": "2026-02-01T00:00:00Z", "source_url": "https://example.test/v2"}', f) = 'new_file', 'L3 new file';
  SELECT i.id, d.id INTO inst, doc FROM legal.instruments i JOIN core.documents d ON d.id = i.document_id
  WHERE d.canonical_identifier = 'TEST/act/L-1';
  ASSERT (SELECT count(*) FROM legal.legal_versions WHERE instrument_id = inst) = 1, 'L3 still one legal version';
  ASSERT (SELECT source_url FROM core.document_sources WHERE document_id = doc) = 'https://example.test/v2', 'L3 latest retrieval wins';

  -- Later point-in-time date: previous version closed by superseding, not editing.
  COMMIT;  -- what came before is now committed knowledge
  before_change := clock_timestamp();
  ASSERT core.load_extracted_record(base || '{"checksum": "3333333333333333333333333333333333333333333333333333333333333333", "published_on": "2022-06-01"}', f) = 'new_legal_version', 'L4 new legal version';
  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '2021-01-01')) = 1, 'L4 v1 in force in 2021';
  ASSERT (SELECT valid_to FROM legal.version_in_force(inst, '2021-01-01')) = '2022-06-01', 'L4 v1 now ends 2022-06-01';
  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '2023-01-01')) = 2, 'L4 v2 in force in 2023';
  ASSERT (SELECT valid_to FROM legal.version_in_force_as_known(inst, '2023-01-01', before_change)) IS NULL,
         'L4 before the change, v1 was believed open-ended';
  ASSERT (SELECT count(*) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NOT NULL) = 1, 'L4 one superseded belief';

  -- Earlier date than every known version (0003): fitted in front, versions renumbered by superseding.
  ASSERT core.load_extracted_record(base || '{"checksum": "4444444444444444444444444444444444444444444444444444444444444444", "published_on": "2019-01-01"}', f) = 'new_legal_version', 'L5 older text fitted in';
  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '2019-06-01')) = 1, 'L5 2019 text is now v1';
  ASSERT (SELECT version_number FROM legal.version_in_force(inst, '2023-01-01')) = 3, 'L5 latest is now v3';
  ASSERT (SELECT count(*) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NULL) = 3, 'L5 three current versions';

  -- Rows from before text hashes get the hash recorded when the same date comes back with one.
  ASSERT core.load_extracted_record(base || '{"checksum": "7777777777777777777777777777777777777777777777777777777777777777", "published_on": "2022-06-01", "text_checksum": "9999999999999999999999999999999999999999999999999999999999999999"}', f) = 'new_file', 'L5b same date, new file';
  ASSERT (SELECT text_checksum FROM legal.version_in_force(inst, '2023-01-01')) = repeat('9', 64), 'L5b text hash recorded';

  -- Ingestion cannot verify.
  BEGIN
    PERFORM core.load_extracted_record(base || '{"checksum": "5555555555555555555555555555555555555555555555555555555555555555", "verification_status": "human_verified"}', f);
    RAISE EXCEPTION 'FAIL: loader accepted a human_verified record';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FAIL%' THEN RAISE; END IF;
  END;

  -- A reviewed document keeps its title and status when the source changes.
  UPDATE core.documents SET verification_status = 'human_verified', verified_by = 'reviewer-b', verified_at = now() WHERE id = doc;
  r := core.load_extracted_record(base || '{"checksum": "6666666666666666666666666666666666666666666666666666666666666666", "title": "Renamed by source", "published_on": "2025-01-01"}', f);
  ASSERT (SELECT title FROM core.documents WHERE id = doc) = 'Loader Test Act', 'L6 reviewed title kept';
  ASSERT (SELECT verification_status FROM core.documents WHERE id = doc) = 'human_verified', 'L6 reviewed status kept';

  RAISE NOTICE 'All loader checks passed';
END $$;

-- Version history rules (migration 0003): identity by text, conflicts flagged, any load order.
DO $$
DECLARE
  base JSONB := jsonb_build_object(
    'canonical_identifier', 'TEST/act/L-2', 'title', 'History Test Act', 'record_family', 'legislative',
    'document_type', 'act', 'legal_force', 'binding_law', 'language', 'en', 'jurisdiction_code', 'CA',
    'source_id', 'justice-laws-xml', 'source_identifier', 'eng/acts/L-2.xml',
    'source_url', 'https://example.test/L-2.xml', 'retrieved_at', '2026-01-01T00:00:00Z',
    'verification_status', 'extracted', 'metadata', '{}'::jsonb);
  f JSONB := '{"uri": "bronze/test/y.xml", "mime_type": "application/xml", "size": 10}';
  t0 TEXT := repeat('c', 64); t1 TEXT := repeat('d', 64); t2 TEXT := repeat('e', 64); t3 TEXT := repeat('f', 64);
  inst UUID; before_backfill TIMESTAMPTZ;
BEGIN
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '1', 'valid_from', '2020-01-01', 'text_checksum', t1), f) = 'new_document', 'H1';
  SELECT i.id INTO inst FROM legal.instruments i JOIN core.documents d ON d.id = i.document_id WHERE d.canonical_identifier = 'TEST/act/L-2';
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '2', 'valid_from', '2022-01-01', 'text_checksum', t2, 'title', 'History Test Act (renamed)'), f) = 'new_legal_version', 'H2';
  ASSERT (SELECT title FROM core.documents d JOIN legal.instruments i ON i.document_id = d.id WHERE i.id = inst) = 'History Test Act (renamed)', 'H2 title follows newest text';

  -- A file with different labels but the same text and date is the same legal version.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '3', 'valid_from', '2020-01-01', 'text_checksum', t1, 'published_on', '2023-06-22', 'title', 'Old title'), f) = 'new_file', 'H3 same text, new file';
  ASSERT (SELECT title FROM core.documents d JOIN legal.instruments i ON i.document_id = d.id WHERE i.id = inst) = 'History Test Act (renamed)', 'H3 older file does not rename';

  -- Clashes are flagged, not resolved by the loader.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '4', 'valid_from', '2022-01-01', 'text_checksum', t3), f) = 'text_conflict', 'H4 two texts, one date';
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '5', 'valid_from', '2023-01-01', 'text_checksum', t1), f) = 'date_conflict', 'H5 replaced text claims a later date';
  ASSERT (SELECT count(*) FROM audit.pipeline_events WHERE message IN ('text_conflict', 'date_conflict')
          AND context->>'instrument_id' = inst::text) = 2, 'H4/H5 flagged for review';
  ASSERT (SELECT count(*) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NULL) = 2, 'H4/H5 timeline unchanged';

  -- An older text arriving last is fitted in front; the earlier belief stays queryable.
  COMMIT;
  before_backfill := clock_timestamp();
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('a', 63) || '6', 'valid_from', '2018-03-01', 'text_checksum', t0), f) = 'new_legal_version', 'H6';
  ASSERT (SELECT text_checksum FROM legal.version_in_force(inst, '2019-01-01')) = t0, 'H6 2019 has the oldest text';
  ASSERT (SELECT valid_to FROM legal.version_in_force(inst, '2019-01-01')) = '2020-01-01', 'H6 oldest ends when next starts';
  ASSERT (SELECT array_agg(version_number ORDER BY valid_from) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NULL) = ARRAY[1, 2, 3], 'H6 numbered by date';
  ASSERT NOT EXISTS (SELECT 1 FROM legal.version_in_force_as_known(inst, '2019-01-01', before_backfill)), 'H6 before backfill, 2019 was unknown';
  ASSERT (SELECT source_version_id IS NOT NULL FROM legal.version_in_force(inst, '2019-01-01')), 'H6 version cites its file';

  RAISE NOTICE 'All version history checks passed';
END $$;

-- Point-in-time rules (migration 0004): continuations, earlier starts, the 2002-12-31 floor.
DO $$
DECLARE
  base JSONB := jsonb_build_object(
    'canonical_identifier', 'TEST/act/P-1', 'title', 'PIT Test Act', 'record_family', 'legislative',
    'document_type', 'act', 'legal_force', 'binding_law', 'language', 'en', 'jurisdiction_code', 'CA',
    'source_id', 'justice-laws-xml', 'source_identifier', 'eng/acts/P-1.xml',
    'source_url', 'https://example.test/P-1.xml', 'retrieved_at', '2026-01-01T00:00:00Z',
    'verification_status', 'extracted', 'metadata', '{}'::jsonb);
  f JSONB := '{"uri": "bronze/test/z.xml", "mime_type": "application/xml", "size": 10}';
  ta TEXT := repeat('1', 63) || 'a'; tb TEXT := repeat('1', 63) || 'b'; tc TEXT := repeat('1', 63) || 'c';
  inst UUID;
BEGIN
  -- Git history first: text B known from 2021-08-31 (its first commit), text C from 2024.
  PERFORM core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '1', 'valid_from', '2021-08-31', 'text_checksum', tb), f);
  PERFORM core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '2', 'valid_from', '2024-08-19', 'text_checksum', tc), f);
  SELECT i.id INTO inst FROM legal.instruments i JOIN core.documents d ON d.id = i.document_id WHERE d.canonical_identifier = 'TEST/act/P-1';

  -- PIT lists text B again under 2023-06-22: its own version changed, the text did not.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '3', 'valid_from', '2023-06-22', 'text_checksum', tb, 'source_id', 'justice-laws-pit', 'source_identifier', 'acts/P-1/20230622/P-1.xml'), f) = 'new_file', 'P1 continuation';
  ASSERT (SELECT count(*) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NULL) = 2, 'P1 no new version';
  ASSERT (SELECT count(*) FROM core.document_sources ds JOIN core.documents d ON d.id = ds.document_id WHERE d.canonical_identifier = 'TEST/act/P-1') = 2, 'P1 both sources cited';

  -- The text in force on the 2002-12-31 floor: in force by then, began earlier.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '4', 'valid_from', '2002-12-31', 'valid_from_precision', 'on_or_before', 'text_checksum', ta), f) = 'new_legal_version', 'P2 floor version';
  ASSERT (SELECT valid_from_precision FROM legal.version_in_force(inst, '2010-01-01')) = 'on_or_before', 'P2 precision kept';
  ASSERT (SELECT valid_to FROM legal.version_in_force(inst, '2010-01-01')) = '2021-08-31', 'P2 ends when B starts';

  -- PIT shows text B began on 2019-07-12, earlier than its first commit: start moves back.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '5', 'valid_from', '2019-07-12', 'text_checksum', tb), f) = 'earlier_start', 'P3 earlier start';
  ASSERT (SELECT text_checksum FROM legal.version_in_force(inst, '2020-01-01')) = tb, 'P3 B in force in 2020';
  ASSERT (SELECT valid_to FROM legal.version_in_force(inst, '2010-01-01')) = '2019-07-12', 'P3 A now ends 2019-07-12';
  ASSERT (SELECT array_agg(version_number ORDER BY valid_from) FROM legal.legal_versions WHERE instrument_id = inst AND superseded_at IS NULL) = ARRAY[1, 2, 3], 'P3 numbering';

  -- A newer extraction changes only the precision of a known start: corrected by superseding.
  ASSERT core.load_extracted_record(base || jsonb_build_object('checksum', repeat('b', 63) || '6', 'valid_from', '2002-12-31', 'valid_from_precision', 'day', 'text_checksum', ta), f) = 'corrected', 'P4 precision corrected';
  ASSERT (SELECT valid_from_precision FROM legal.version_in_force(inst, '2010-01-01')) = 'day', 'P4 new precision';

  -- Within one transaction, intermediate rows are replaced, not kept as superseded beliefs.
  PERFORM core.load_extracted_record(base || jsonb_build_object('canonical_identifier', 'TEST/act/P-2', 'checksum', repeat('9', 63) || '1', 'valid_from', '2010-01-01', 'text_checksum', ta), f);
  PERFORM core.load_extracted_record(base || jsonb_build_object('canonical_identifier', 'TEST/act/P-2', 'checksum', repeat('9', 63) || '2', 'valid_from', '2012-01-01', 'text_checksum', tb), f);
  PERFORM core.load_extracted_record(base || jsonb_build_object('canonical_identifier', 'TEST/act/P-2', 'checksum', repeat('9', 63) || '3', 'valid_from', '2008-01-01', 'text_checksum', tc), f);
  ASSERT (SELECT count(*) FROM legal.legal_versions lv JOIN legal.instruments i ON i.id = lv.instrument_id
          JOIN core.documents d ON d.id = i.document_id WHERE d.canonical_identifier = 'TEST/act/P-2') = 3, 'P5 no uncommitted beliefs kept';
  ASSERT (SELECT array_agg(valid_to ORDER BY valid_from) FROM legal.legal_versions lv JOIN legal.instruments i ON i.id = lv.instrument_id
          JOIN core.documents d ON d.id = i.document_id WHERE d.canonical_identifier = 'TEST/act/P-2') = ARRAY['2010-01-01', '2012-01-01', NULL]::date[], 'P5 timeline';

  RAISE NOTICE 'All point-in-time checks passed';
END $$;

-- Bill rules (migration 0005): shared bilingual files, stage dates, links from the Acts' citations.
DO $$
DECLARE
  facts JSONB := '{"number": "C-81", "parliament": 42, "session": 1, "chamber": "house", "legisinfo_id": 1,
    "bill_type": "House Government Bill", "status": {"en": "Royal assent received", "fr": "Sanction royale reçue"},
    "statute": {"year": 2019, "chapter": 10}, "file": "bill-detail",
    "events": [{"type": "first_reading", "chamber": "house", "date": "2018-06-20", "source_field": "x"},
               {"type": "royal_assent", "chamber": null, "date": "2019-06-21", "source_field": "y"}]}';
  bill JSONB := jsonb_build_object(
    'canonical_identifier', 'TEST/bill/42-1/C-81', 'title', 'An Act to ensure a barrier-free Canada',
    'record_family', 'legislative', 'document_type', 'bill', 'legal_force', 'proposed_law', 'language', 'en',
    'jurisdiction_code', 'CA', 'source_id', 'legisinfo', 'source_identifier', '42-1/C-81',
    'source_url', 'https://example.test/C-81', 'retrieved_at', '2026-01-01T00:00:00Z', 'published_on', '2018-06-20',
    'checksum', repeat('c', 64), 'verification_status', 'extracted', 'metadata', jsonb_build_object('bill', facts));
  act JSONB := jsonb_build_object(
    'canonical_identifier', 'TEST/act/B-1', 'title', 'Barrier Test Act', 'record_family', 'legislative',
    'document_type', 'act', 'legal_force', 'binding_law', 'language', 'en', 'jurisdiction_code', 'CA',
    'source_id', 'justice-laws-xml', 'source_identifier', 'eng/acts/B-1.xml', 'source_url', 'https://example.test/B-1.xml',
    'retrieved_at', '2026-01-01T00:00:00Z', 'verification_status', 'extracted', 'valid_from', '2019-07-11',
    'checksum', repeat('d', 64), 'text_checksum', repeat('e', 64),
    'metadata', '{"enacted_by": {"year": 2019, "chapter": 10}, "enacted_on": "2019-06-21",
                  "amending_citations": [{"year": 2019, "chapter": 10, "bases": ["historical-note"], "dates": []},
                                         {"year": 2023, "chapter": 15, "bases": ["recent-amendments", "historical-note"], "dates": ["2023-08-01"]}]}'::jsonb);
  f JSONB := '{"uri": "bronze/legisinfo/cc/c.json", "mime_type": "application/json", "size": 10}';
  b UUID; b2 UUID; inst UUID; r JSONB;
BEGIN
  -- One bilingual file backs the English and the French document.
  ASSERT core.load_bill_record(bill, f) = 'new_document', 'B1 EN loads';
  ASSERT core.load_bill_record(bill || '{"language": "fr", "title": "Loi visant à faire du Canada un pays exempt d''obstacles"}', f) = 'new_document', 'B1 FR loads from the same file';
  ASSERT (SELECT count(*) FROM core.document_files WHERE checksum = repeat('c', 64)) = 2, 'B1 one file, two documents';
  SELECT bl.id INTO b FROM legal.bills bl JOIN core.documents d ON d.id = bl.document_id
   WHERE d.canonical_identifier = 'TEST/bill/42-1/C-81' AND d.language = 'en';
  ASSERT (SELECT (statute_year, statute_chapter, status_text) = (2019::smallint, 10, 'Royal assent received') FROM legal.bills WHERE id = b), 'B1 facts';
  ASSERT (SELECT status_text FROM legal.bills bl JOIN core.documents d ON d.id = bl.document_id
           WHERE d.canonical_identifier = 'TEST/bill/42-1/C-81' AND d.language = 'fr') = 'Sanction royale reçue', 'B1 status in its language';

  -- Stage dates, with Royal Assent citing the bill's own source document.
  ASSERT (SELECT count(*) FROM legal.legislative_events WHERE bill_id = b) = 2, 'B2 events';
  ASSERT (SELECT source_document_id = (SELECT document_id FROM legal.bills WHERE id = b)
            FROM legal.legislative_events WHERE bill_id = b AND event_type = 'royal_assent'), 'B2 royal assent evidence';
  ASSERT core.load_bill_record(bill, f) = 'unchanged', 'B3 rerun unchanged';

  -- A newer file: the events become exactly what it says.
  ASSERT core.load_bill_record(bill || jsonb_build_object('checksum', repeat('c', 63) || '1', 'retrieved_at', '2026-02-01T00:00:00Z',
    'metadata', jsonb_build_object('bill', facts || '{"events": [{"type": "first_reading", "chamber": "house", "date": "2018-06-20"},
      {"type": "second_reading", "chamber": "senate", "date": "2019-05-02"}, {"type": "royal_assent", "chamber": null, "date": "2019-06-21"}]}')),
    f || '{"uri": "bronze/legisinfo/cc/c1.json"}') = 'new_file', 'B4 new file';
  ASSERT (SELECT array_agg(event_type::text || '/' || COALESCE(chamber, '-') ORDER BY event_date) FROM legal.legislative_events WHERE bill_id = b)
         = ARRAY['first_reading/house', 'second_reading/senate', 'royal_assent/-'], 'B4 events follow newest file';
  -- The loader sends older files only through load_extracted_record: nothing changes.
  ASSERT core.load_extracted_record(bill, f) = 'unchanged', 'B4 old file again is not news';
  ASSERT (SELECT count(*) FROM legal.legislative_events WHERE bill_id = b) = 3, 'B4 events kept';

  -- Without metadata.bill there is nothing to load.
  BEGIN
    PERFORM core.load_bill_record(bill || '{"metadata": {}}', f);
    RAISE EXCEPTION 'B5 should have failed';
  EXCEPTION WHEN raise_exception THEN
    ASSERT SQLERRM LIKE '%no metadata.bill%', 'B5 ' || SQLERRM;
  END;

  -- Links come from the Act's own citations, in the same language only.
  PERFORM core.load_extracted_record(act, '{"uri": "bronze/test/b1.xml", "mime_type": "application/xml", "size": 10}');
  SELECT i.id INTO inst FROM legal.instruments i JOIN core.documents d ON d.id = i.document_id WHERE d.canonical_identifier = 'TEST/act/B-1';
  PERFORM core.load_bill_record(bill || jsonb_build_object('canonical_identifier', 'TEST/bill/44-1/C-13', 'source_identifier', '44-1/C-13',
    'checksum', repeat('c', 63) || '2', 'metadata', jsonb_build_object('bill', facts || '{"number": "C-13", "parliament": 44, "statute": {"year": 2023, "chapter": 15}, "events": []}')),
    f || '{"uri": "bronze/legisinfo/cc/c2.json"}');
  SELECT bl.id INTO b2 FROM legal.bills bl JOIN core.documents d ON d.id = bl.document_id WHERE d.canonical_identifier = 'TEST/bill/44-1/C-13';
  r := legal.link_bills_to_acts();
  ASSERT (SELECT array_agg(link_type ORDER BY link_type) FROM legal.bill_act_links WHERE instrument_id = inst) = ARRAY['amends', 'enacts'], 'B6 links ' || r;
  ASSERT (SELECT link_type FROM legal.bill_act_links WHERE bill_id = b) = 'enacts', 'B6 own enacting citation is not an amendment';
  ASSERT (SELECT enacted_instrument_id FROM legal.bills WHERE id = b) = inst, 'B6 enacted instrument set';
  ASSERT (SELECT (citation, bases, amendment_dates) = ('2023, c. 15', ARRAY['historical-note', 'recent-amendments'], ARRAY['2023-08-01']::date[])
            FROM legal.bill_act_links WHERE bill_id = b2), 'B6 amendment details';
  ASSERT NOT EXISTS (SELECT 1 FROM legal.bill_act_links l JOIN legal.bills bl ON bl.id = l.bill_id JOIN core.documents d ON d.id = bl.document_id
                      WHERE d.language = 'fr'), 'B6 no cross-language links';
  ASSERT (SELECT verification_status FROM legal.bill_act_links WHERE bill_id = b) = 'extracted', 'B6 never verified by the loader';
  ASSERT (legal.link_bills_to_acts()->>'links_written')::int = 0, 'B6 relinking writes nothing';

  -- A Royal Assent date that differs from the Act's enacted date is logged once, not changed.
  UPDATE legal.legislative_events SET event_date = '2019-06-24' WHERE bill_id = b AND event_type = 'royal_assent';
  ASSERT (legal.link_bills_to_acts()->>'new_date_warnings')::int = 1, 'B7 warning';
  ASSERT (legal.link_bills_to_acts()->>'new_date_warnings')::int = 0, 'B7 logged once';
  ASSERT (SELECT event_date FROM legal.legislative_events WHERE bill_id = b AND event_type = 'royal_assent') = '2019-06-24', 'B7 date untouched';

  -- When the citation disappears, extracted links go; reviewed ones stay for a person to decide.
  UPDATE legal.bill_act_links SET verification_status = 'pending_review' WHERE bill_id = b2;
  UPDATE core.document_versions SET metadata = metadata - 'amending_citations' - 'enacted_by'
   WHERE document_id = (SELECT document_id FROM legal.instruments WHERE id = inst);
  r := legal.link_bills_to_acts();
  ASSERT NOT EXISTS (SELECT 1 FROM legal.bill_act_links WHERE bill_id = b), 'B8 unsupported extracted link removed ' || r;
  ASSERT EXISTS (SELECT 1 FROM legal.bill_act_links WHERE bill_id = b2), 'B8 reviewed link kept';

  RAISE NOTICE 'All bill checks passed';
END $$;

-- Review workflow (0006, ADR-014).
DO $$
DECLARE
  g UUID := gen_random_uuid(); en UUID; fr UUID; item INTEGER; rid BIGINT;
  yes JSONB := '{"canonical_connection":true}';
  pass JSONB := '{"canadian_connection":true,"historical_relevance":true,"substantive_relevance":true,"research_relevance":true,"source_traceability":true}';
  fail JSONB := '{"canadian_connection":true,"historical_relevance":true,"substantive_relevance":false,"research_relevance":true,"source_traceability":true}';
  src TEXT[] := ARRAY['https://laws-lois.justice.gc.ca/eng/acts/R-1/'];
  msg TEXT;
BEGIN
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, language_group_id, jurisdiction_code, verification_status)
  VALUES ('TEST/review', 'Review Act', 'legislative', 'act', 'binding_law', 'en', g, 'CA', 'extracted') RETURNING id INTO en;
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, language_group_id, jurisdiction_code, verification_status)
  VALUES ('TEST/review', 'Loi d''examen', 'legislative', 'act', 'binding_law', 'fr', g, 'CA', 'extracted') RETURNING id INTO fr;
  INSERT INTO research.review_items (queue, subject, language_group_id) VALUES ('check', 'Review Act', g) RETURNING id INTO item;

  -- R1 only registered, active reviewers
  BEGIN PERFORM research.record_review(en, 'nobody', 'verified', pass, ARRAY['DEI-03'], src, NULL, NULL, item);
        RAISE EXCEPTION 'FAIL R1';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT;
        IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  INSERT INTO research.reviewers (name, added_by) VALUES ('Reviewer A', 'check'), ('Reviewer B', 'check');

  -- R2 every test needs an answer; R3 verified needs all five; R4 a source; R5 a domain; R6 notes for a rejection
  BEGIN PERFORM research.record_review(en, 'Reviewer A', 'verified', yes, ARRAY['DEI-03'], src, NULL, NULL, item);
        RAISE EXCEPTION 'FAIL R2';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.record_review(en, 'Reviewer A', 'verified', fail, ARRAY['DEI-03'], src, NULL, NULL, item);
        RAISE EXCEPTION 'FAIL R3';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.record_review(en, 'Reviewer A', 'verified', pass, ARRAY['DEI-03'], '{}', NULL, NULL, item);
        RAISE EXCEPTION 'FAIL R4';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.record_review(en, 'Reviewer A', 'verified', pass, '{}', src, NULL, NULL, item);
        RAISE EXCEPTION 'FAIL R5';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.record_review(en, 'Reviewer A', 'rejected', fail, '{}', '{}', '  ', NULL, item);
        RAISE EXCEPTION 'FAIL R6';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  ASSERT (SELECT verification_status FROM core.documents WHERE id = en) = 'extracted', 'R1-R6 refusals change nothing';
  ASSERT NOT EXISTS (SELECT 1 FROM research.reviews WHERE document_id = en), 'R1-R6 no review rows';

  -- R7 a valid verification: status, reviewer, audit, item stays open until FR is reviewed too
  rid := research.record_review(en, 'Reviewer A', 'verified', pass, ARRAY['DEI-03'], src, 'Checked against the consolidated text.',
         '{"document_function":"protective","historical_effects":["expanded_access_to_rights"],"rationale":"Creates duties."}', item);
  ASSERT (SELECT verification_status = 'human_verified' AND verified_by = 'Reviewer A' FROM core.documents WHERE id = en), 'R7 verified';
  ASSERT (SELECT changed_by FROM audit.status_changes WHERE document_id = en ORDER BY id DESC LIMIT 1) = 'Reviewer A', 'R7 audit names reviewer';
  ASSERT (SELECT status FROM research.review_items WHERE id = item) = 'open', 'R7 item open until both languages';
  ASSERT (SELECT count(*) FROM research.impact_interpretations WHERE document_id = en) = 1, 'R7 interpretation';
  PERFORM research.record_review(fr, 'Reviewer A', 'verified', pass, ARRAY['DEI-03'], src, NULL, NULL, item);
  ASSERT (SELECT status FROM research.review_items WHERE id = item) = 'done', 'R7 item done';

  -- R8 a second reviewer disagrees: status falls back, interpretations coexist, the changed tests keep history
  PERFORM research.record_review(en, 'Reviewer B', 'needs_correction', pass, '{}', src, 'Short title differs from the 2019 text.',
         '{"document_function":"mixed","historical_effects":["effect_not_established"],"rationale":"Too early to tell."}', NULL);
  ASSERT (SELECT verification_status = 'needs_correction' AND verified_by IS NULL FROM core.documents WHERE id = en), 'R8 status';
  ASSERT (SELECT count(*) FROM research.impact_interpretations WHERE document_id = en) = 2, 'R8 interpretations side by side';
  ASSERT (SELECT count(*) FROM audit.correction_history WHERE table_name = 'research.inclusion_assessments' AND row_id = en::text) = 1, 'R8 history';
  ASSERT (SELECT count(*) FROM research.reviews WHERE document_id = en) = 2, 'R8 both reviews kept';

  -- R9 verifying again works with the domain already recorded; an unknown code is refused
  PERFORM research.record_review(en, 'Reviewer B', 'verified', pass, '{}', src, NULL, NULL, NULL);
  BEGIN PERFORM research.record_review(en, 'Reviewer B', 'verified', pass, ARRAY['DEI-99'], src, NULL, NULL, NULL);
        RAISE EXCEPTION 'FAIL R9';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  ASSERT (SELECT verified_by FROM core.documents WHERE id = en) = 'Reviewer B', 'R9';

  RAISE NOTICE 'All review checks passed';
END $$;

-- Defer and reopen (0007).
DO $$
DECLARE g UUID := gen_random_uuid(); item INTEGER; waiting INTEGER; msg TEXT;
BEGIN
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, language_group_id, jurisdiction_code)
  VALUES ('TEST/defer', 'Defer Act', 'legislative', 'act', 'binding_law', 'en', g, 'CA');
  INSERT INTO research.review_items (queue, subject, language_group_id) VALUES ('check', 'Defer Act', g) RETURNING id INTO item;
  INSERT INTO research.review_items (queue, subject, status) VALUES ('check', 'Waiting subject', 'needs_source') RETURNING id INTO waiting;

  -- D1 a reason and a registered reviewer are required
  BEGIN PERFORM research.defer_item(item, 'Reviewer A', ' '); RAISE EXCEPTION 'FAIL D1';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.defer_item(item, 'nobody', 'later'); RAISE EXCEPTION 'FAIL D1b';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;

  -- D2 deferring records who, why and when; reopening restores the right status
  PERFORM research.defer_item(item, 'Reviewer A', 'Waiting for CARE review with partners');
  ASSERT (SELECT status = 'deferred' AND deferred_by = 'Reviewer A' AND deferred_reason LIKE 'Waiting%' FROM research.review_items WHERE id = item), 'D2 deferred';
  PERFORM research.reopen_item(item, 'Reviewer B', 'Partners agreed');
  ASSERT (SELECT status = 'open' AND deferred_reason IS NULL FROM research.review_items WHERE id = item), 'D2 reopened open';
  PERFORM research.defer_item(waiting, 'Reviewer A', 'Out of scope for now');
  PERFORM research.reopen_item(waiting, 'Reviewer A', 'Back in scope');
  ASSERT (SELECT status FROM research.review_items WHERE id = waiting) = 'needs_source', 'D2 reopened waiting';
  ASSERT (SELECT count(*) FROM research.review_item_events WHERE review_item_id IN (item, waiting)) = 4, 'D2 events logged';

  -- D3 a done item cannot be deferred; an open item cannot be reopened
  UPDATE research.review_items SET status = 'done' WHERE id = item;
  BEGIN PERFORM research.defer_item(item, 'Reviewer A', 'x'); RAISE EXCEPTION 'FAIL D3';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;
  BEGIN PERFORM research.reopen_item(waiting, 'Reviewer A', 'x'); RAISE EXCEPTION 'FAIL D3b';
  EXCEPTION WHEN raise_exception THEN GET STACKED DIAGNOSTICS msg = MESSAGE_TEXT; IF msg LIKE 'FAIL%' THEN RAISE; END IF; END;

  -- D4 the table itself refuses a deferred item without a reason
  BEGIN UPDATE research.review_items SET status = 'deferred' WHERE id = waiting; RAISE EXCEPTION 'FAIL D4';
  EXCEPTION WHEN check_violation THEN NULL; END;

  RAISE NOTICE 'All defer checks passed';
END $$;

-- Regulation-to-Act links (0008).
DO $$
DECLARE a1 UUID; a2 UUID; rg UUID; ai1 UUID; ai2 UUID; ri UUID; ver UUID; r JSONB;
BEGIN
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code)
  VALUES ('CA/act/TEST-R1', 'Act one', 'legislative', 'act', 'binding_law', 'en', 'CA') RETURNING id INTO a1;
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code)
  VALUES ('CA/act/TEST-R2', 'Act two', 'legislative', 'act', 'binding_law', 'en', 'CA') RETURNING id INTO a2;
  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force, language, jurisdiction_code)
  VALUES ('CA/regulation/TEST-REG', 'Regs', 'legislative', 'regulation', 'binding_law', 'en', 'CA') RETURNING id INTO rg;
  INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code) VALUES (a1, 'act', 'CA') RETURNING id INTO ai1;
  INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code) VALUES (a2, 'act', 'CA') RETURNING id INTO ai2;
  INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code) VALUES (rg, 'regulation', 'CA') RETURNING id INTO ri;
  INSERT INTO core.document_versions (document_id, version_label, checksum, metadata)
  VALUES (rg, 'v1', repeat('a', 64), '{"enabling_acts": ["TEST-R1", "TEST-GONE"], "registered_on": "2021-12-13", "current_to": "2025-01-01"}')
  RETURNING id INTO ver;

  -- G1 a link per named Act that is loaded; unmatched chapters are reported
  r := legal.link_regulations_to_acts();
  ASSERT (SELECT count(*) FROM legal.relationships WHERE source_instrument_id = ri AND target_instrument_id = ai1
            AND relationship_type = 'regulates_under' AND effective_date = '2021-12-13' AND evidence_document_id = rg) = 1, 'G1 link';
  ASSERT r->'unmatched_chapters_top20' ? 'TEST-GONE', 'G1 unmatched reported';
  -- G2 relinking writes nothing
  ASSERT (legal.link_regulations_to_acts()->>'links_written_or_redated')::int = 0, 'G2 idempotent';
  -- G3 a newer file naming another Act moves the link
  INSERT INTO core.document_versions (document_id, version_label, checksum, metadata)
  VALUES (rg, 'v2', repeat('b', 64), '{"enabling_acts": ["TEST-R2"], "registered_on": "2021-12-13", "current_to": "2026-01-01"}');
  r := legal.link_regulations_to_acts();
  ASSERT (SELECT array_agg(target_instrument_id) FROM legal.relationships WHERE source_instrument_id = ri) = ARRAY[ai2], 'G3 moved';
  ASSERT (r->>'links_removed')::int = 1, 'G3 removed count';
  RAISE NOTICE 'All regulation link checks passed';
END $$;
