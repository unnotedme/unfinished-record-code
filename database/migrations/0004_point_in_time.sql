-- SSFA migration 0004: point-in-time history (Justice Canada PIT XML, Acts from 2003).
--
-- Adds what a full version history needs:
--   * 'on_or_before' date precision: Justice's data floors every version older than 2003 at
--     2002-12-31. Such a version was in force by that date and began earlier.
--   * Continuations: a source can list the same text again under a later date (its own
--     version changed, the law's text did not). The text already in force covers it.
--   * Earlier starts: a source can show a known text began sooner than first recorded.
--   * Precision corrections when a newer extraction changes a start date's precision.
-- All changes to the timeline still supersede rows; none are edited (ADR-004, ADR-011).
-- One refinement: transaction time is commit time. A row recorded and then replaced inside
-- the same transaction (one bulk load) was never committed knowledge, so it is replaced
-- rather than superseded. Rows from earlier transactions are always superseded.

-- ADD VALUE must commit before the new value can be used.
ALTER TYPE core.date_precision ADD VALUE IF NOT EXISTS 'on_or_before';

BEGIN;

DROP FUNCTION legal.record_text_version(UUID, DATE, CHAR(64), UUID, UUID);

-- Returns 'same_version' | 'new_legal_version' | 'earlier_start' | 'corrected'
--       | 'text_conflict' | 'date_conflict'
CREATE FUNCTION legal.record_text_version(p_instrument UUID, p_from DATE, p_precision core.date_precision,
                                          p_text CHAR(64), p_document UUID, p_version UUID) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  ts       TIMESTAMPTZ := clock_timestamp();
  hit      legal.legal_versions%ROWTYPE;
  at_date  legal.legal_versions%ROWTYPE;
  mode     TEXT;
  r        RECORD;
  last_end DATE;
BEGIN
  PERFORM 1 FROM legal.instruments WHERE id = p_instrument FOR UPDATE;

  -- The current version starting on this date, if any.
  SELECT * INTO at_date FROM legal.legal_versions
  WHERE instrument_id = p_instrument AND superseded_at IS NULL AND valid_from = p_from;

  IF p_text IS NOT NULL THEN
    SELECT * INTO hit FROM legal.legal_versions
    WHERE instrument_id = p_instrument AND superseded_at IS NULL AND text_checksum = p_text
    ORDER BY valid_from LIMIT 1;
    IF FOUND THEN
      IF hit.valid_from = p_from THEN
        IF hit.valid_from_precision = p_precision THEN RETURN 'same_version'; END IF;
        mode := 'corrected';
      ELSIF hit.valid_from < p_from AND (hit.valid_to IS NULL OR hit.valid_to > p_from) THEN
        RETURN 'same_version';                       -- continuation: this text was already in force
      ELSIF p_from < hit.valid_from AND at_date.id IS NULL AND NOT EXISTS (
              SELECT 1 FROM legal.legal_versions WHERE instrument_id = p_instrument AND superseded_at IS NULL
                 AND valid_from > p_from AND valid_from < hit.valid_from) THEN
        mode := 'earlier_start';                     -- nothing else in between: the text began sooner
      ELSE
        INSERT INTO audit.pipeline_events (level, message, context) VALUES ('warning', 'date_conflict',
          jsonb_build_object('instrument_id', p_instrument, 'legal_version_id', hit.id,
                             'known_from', hit.valid_from, 'file_says', p_from, 'document_version_id', p_version));
        RETURN 'date_conflict';
      END IF;
    END IF;
  END IF;

  IF mode IS NULL AND at_date.id IS NOT NULL THEN
    IF at_date.text_checksum IS NULL THEN
      UPDATE legal.legal_versions
         SET text_checksum = p_text, source_version_id = COALESCE(source_version_id, p_version)
       WHERE id = at_date.id AND p_text IS NOT NULL;
      RETURN 'same_version';
    END IF;
    IF p_text IS NULL THEN RETURN 'same_version'; END IF;
    INSERT INTO audit.pipeline_events (level, message, context) VALUES ('warning', 'text_conflict',
      jsonb_build_object('instrument_id', p_instrument, 'legal_version_id', at_date.id,
                         'valid_from', p_from, 'document_version_id', p_version));
    RETURN 'text_conflict';
  END IF;
  mode := COALESCE(mode, 'new_legal_version');

  -- Rebuild the current timeline with the change, then supersede only rows that differ.
  SELECT valid_to INTO last_end FROM legal.legal_versions
  WHERE instrument_id = p_instrument AND superseded_at IS NULL ORDER BY valid_from DESC LIMIT 1;

  IF to_regclass('pg_temp._timeline') IS NOT NULL THEN DROP TABLE _timeline; END IF;
  CREATE TEMP TABLE _timeline (
    old_id UUID, valid_from DATE, valid_from_precision core.date_precision, text_checksum CHAR(64),
    source_document_id UUID, source_version_id UUID, version_number INT, valid_to DATE
  ) ON COMMIT DROP;
  INSERT INTO _timeline (old_id, valid_from, valid_from_precision, text_checksum, source_document_id, source_version_id)
  SELECT id, valid_from, valid_from_precision, text_checksum, source_document_id, source_version_id
  FROM legal.legal_versions WHERE instrument_id = p_instrument AND superseded_at IS NULL;

  IF mode = 'new_legal_version' THEN
    INSERT INTO _timeline (old_id, valid_from, valid_from_precision, text_checksum, source_document_id, source_version_id)
    VALUES (NULL, p_from, p_precision, p_text, p_document, p_version);
  ELSIF mode = 'earlier_start' THEN
    UPDATE _timeline SET valid_from = p_from, valid_from_precision = p_precision, source_version_id = p_version
    WHERE old_id = hit.id;
  ELSE  -- corrected
    UPDATE _timeline SET valid_from_precision = p_precision WHERE old_id = hit.id;
  END IF;

  UPDATE _timeline t SET version_number = o.n, valid_to = o.next_from
  FROM (SELECT valid_from, row_number() OVER w AS n, lead(valid_from) OVER w AS next_from
        FROM _timeline WINDOW w AS (ORDER BY valid_from)) o
  WHERE t.valid_from = o.valid_from;
  UPDATE _timeline SET valid_to = CASE WHEN mode = 'new_legal_version' AND p_from = valid_from THEN NULL ELSE last_end END
  WHERE valid_to IS NULL;

  FOR r IN SELECT t.*, lv.version_number AS old_number, lv.valid_to AS old_to, lv.valid_from AS old_from,
                  lv.valid_from_precision AS old_precision, lv.recorded_at AS old_recorded_at
           FROM _timeline t JOIN legal.legal_versions lv ON lv.id = t.old_id LOOP
    IF r.old_number <> r.version_number OR r.old_to IS DISTINCT FROM r.valid_to
       OR r.old_from <> r.valid_from OR r.old_precision <> r.valid_from_precision THEN
      IF r.old_recorded_at >= transaction_timestamp() THEN
        DELETE FROM legal.legal_versions WHERE id = r.old_id;   -- recorded in this transaction
      ELSE
        UPDATE legal.legal_versions SET superseded_at = ts WHERE id = r.old_id;
      END IF;
    ELSE
      DELETE FROM _timeline WHERE old_id = r.old_id;
    END IF;
  END LOOP;

  INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_from_precision, valid_to,
                                    recorded_at, source_document_id, text_checksum, source_version_id)
  SELECT p_instrument, version_number, valid_from, valid_from_precision, valid_to,
         ts, source_document_id, text_checksum, source_version_id
  FROM _timeline;
  RETURN mode;
END $$;

CREATE OR REPLACE FUNCTION core.load_extracted_record(rec JSONB, f JSONB) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  rec_status core.verification_status := (rec->>'verification_status')::core.verification_status;
  v_from     DATE := COALESCE((rec->>'valid_from')::date, (rec->>'published_on')::date);
  v_prec     core.date_precision := COALESCE(rec->>'valid_from_precision', 'day')::core.date_precision;
  doc_id     UUID;
  ver_id     UUID;
  inst_id    UUID;
  is_new_doc BOOLEAN := FALSE;
  is_new_file BOOLEAN := FALSE;
  legal      TEXT;
BEGIN
  IF rec_status NOT IN ('discovered', 'ingested', 'extracted') THEN
    RAISE EXCEPTION 'loader accepts only pre-review records; % (%) has status %',
      rec->>'canonical_identifier', rec->>'language', rec_status;
  END IF;

  INSERT INTO core.documents (canonical_identifier, title, record_family, document_type, legal_force,
                              language, language_group_id, jurisdiction_code, verification_status)
  VALUES (rec->>'canonical_identifier', rec->>'title',
          (rec->>'record_family')::core.record_family, (rec->>'document_type')::core.document_type,
          (rec->>'legal_force')::core.legal_force, rec->>'language',
          (rec->>'language_group_id')::uuid, rec->>'jurisdiction_code', rec_status)
  ON CONFLICT (canonical_identifier, language) DO NOTHING
  RETURNING id INTO doc_id;

  IF doc_id IS NOT NULL THEN
    is_new_doc := TRUE;
  ELSE
    SELECT id INTO doc_id FROM core.documents
    WHERE canonical_identifier = rec->>'canonical_identifier' AND language = rec->>'language';
    UPDATE core.documents
       SET verification_status = GREATEST(verification_status, rec_status),
           language_group_id = COALESCE(language_group_id, (rec->>'language_group_id')::uuid)
     WHERE id = doc_id
       AND verification_status IN ('discovered', 'ingested', 'extracted')
       AND (verification_status < rec_status OR language_group_id IS NULL);
  END IF;

  INSERT INTO core.document_sources (document_id, source_id, source_identifier, source_url, retrieved_at)
  VALUES (doc_id, rec->>'source_id', rec->>'source_identifier', rec->>'source_url',
          (rec->>'retrieved_at')::timestamptz)
  ON CONFLICT (document_id, source_id, source_identifier) DO NOTHING;

  SELECT id INTO ver_id FROM core.document_versions
  WHERE document_id = doc_id AND checksum = rec->>'checksum';
  IF FOUND THEN
    -- Same file, possibly re-extracted by a newer connector: keep the derived facts current.
    UPDATE core.document_versions SET metadata = COALESCE(rec->'metadata', '{}')
     WHERE id = ver_id AND metadata IS DISTINCT FROM COALESCE(rec->'metadata', '{}');
  ELSE
    is_new_file := TRUE;
    INSERT INTO core.document_versions (document_id, version_label, published_at, checksum, metadata)
    VALUES (doc_id, COALESCE(v_from::text, 'undated') || ' ' || (rec->>'checksum'),
            v_from, rec->>'checksum', COALESCE(rec->'metadata', '{}'))
    RETURNING id INTO ver_id;
    INSERT INTO core.document_files (version_id, file_uri, mime_type, file_size, checksum)
    VALUES (ver_id, f->>'uri', f->>'mime_type', (f->>'size')::bigint, rec->>'checksum');
  END IF;

  -- The title and source link follow the newest text seen, while nobody has reviewed the record.
  IF v_from >= ALL (SELECT published_at FROM core.document_versions
                    WHERE document_id = doc_id AND published_at IS NOT NULL) THEN
    UPDATE core.documents SET title = rec->>'title'
     WHERE id = doc_id AND title <> rec->>'title'
       AND verification_status IN ('discovered', 'ingested', 'extracted');
    UPDATE core.document_sources SET source_url = rec->>'source_url', retrieved_at = (rec->>'retrieved_at')::timestamptz
     WHERE document_id = doc_id AND source_id = rec->>'source_id' AND source_identifier = rec->>'source_identifier'
       AND source_url <> rec->>'source_url';
  END IF;

  IF rec->>'document_type' IN ('act', 'regulation', 'constitutional_provision', 'constitutional_amendment', 'bylaw')
     AND v_from IS NOT NULL THEN
    INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code)
    VALUES (doc_id, (rec->>'document_type')::core.document_type, rec->>'jurisdiction_code')
    ON CONFLICT (document_id) DO NOTHING;
    SELECT id INTO inst_id FROM legal.instruments WHERE document_id = doc_id;
    legal := legal.record_text_version(inst_id, v_from, v_prec, rec->>'text_checksum', doc_id, ver_id);
    IF legal IN ('text_conflict', 'date_conflict') THEN RETURN legal; END IF;
    IF legal IN ('new_legal_version', 'earlier_start', 'corrected') AND NOT is_new_doc THEN RETURN legal; END IF;
  END IF;

  RETURN CASE WHEN is_new_doc THEN 'new_document' WHEN is_new_file THEN 'new_file' ELSE 'unchanged' END;
END $$;


COMMIT;
