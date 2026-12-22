-- SSFA migration 0003: past versions recovered from source history.
--
-- A legal version is a distinct text. Files that differ only in labels (consolidation dates,
-- ids) share a text_checksum and therefore a legal version. Versions can now arrive in any
-- order: an older text is fitted into the timeline, and versions are renumbered by
-- superseding rows, never by editing them (ADR-004). Clashes are flagged for a person.
BEGIN;

ALTER TABLE legal.legal_versions
  ADD COLUMN text_checksum CHAR(64) CHECK (text_checksum ~ '^[0-9a-f]{64}$'),
  -- the first file in which SSFA saw this text
  ADD COLUMN source_version_id UUID REFERENCES core.document_versions(id);

-- Rows loaded before this migration: point them at the file they came from.
UPDATE legal.legal_versions lv
   SET source_version_id = (SELECT dv.id FROM core.document_versions dv
                            WHERE dv.document_id = lv.source_document_id AND dv.published_at = lv.valid_from
                            ORDER BY dv.id LIMIT 1)
 WHERE source_version_id IS NULL;

-- Fits one text into an instrument's timeline. Returns:
--   'same_version'      this text (or, for older rows without a text hash, this start date) is known
--   'new_legal_version' timeline rebuilt with the new text
--   'text_conflict'     another text already starts on this date: flagged, nothing changed
--   'date_conflict'     this text is known with a different start date: flagged, nothing changed
CREATE FUNCTION legal.record_text_version(p_instrument UUID, p_from DATE, p_text CHAR(64),
                                          p_document UUID, p_version UUID) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  ts       TIMESTAMPTZ := clock_timestamp();
  hit      legal.legal_versions%ROWTYPE;
  r        RECORD;
  last_end DATE;
BEGIN
  -- Serialize timeline changes per instrument.
  PERFORM 1 FROM legal.instruments WHERE id = p_instrument FOR UPDATE;

  IF p_text IS NOT NULL THEN
    SELECT * INTO hit FROM legal.legal_versions
    WHERE instrument_id = p_instrument AND superseded_at IS NULL AND text_checksum = p_text
    ORDER BY valid_from LIMIT 1;
    IF FOUND THEN
      IF hit.valid_from = p_from THEN RETURN 'same_version'; END IF;
      INSERT INTO audit.pipeline_events (level, message, context) VALUES ('warning', 'date_conflict',
        jsonb_build_object('instrument_id', p_instrument, 'legal_version_id', hit.id,
                           'known_from', hit.valid_from, 'file_says', p_from, 'document_version_id', p_version));
      RETURN 'date_conflict';
    END IF;
  END IF;

  SELECT * INTO hit FROM legal.legal_versions
  WHERE instrument_id = p_instrument AND superseded_at IS NULL AND valid_from = p_from;
  IF FOUND THEN
    IF hit.text_checksum IS NULL THEN
      -- Row from before text hashes existed: record the hash; the belief itself is unchanged.
      UPDATE legal.legal_versions
         SET text_checksum = p_text, source_version_id = COALESCE(source_version_id, p_version)
       WHERE id = hit.id AND p_text IS NOT NULL;
      RETURN 'same_version';
    END IF;
    IF p_text IS NULL THEN RETURN 'same_version'; END IF;
    INSERT INTO audit.pipeline_events (level, message, context) VALUES ('warning', 'text_conflict',
      jsonb_build_object('instrument_id', p_instrument, 'legal_version_id', hit.id,
                         'valid_from', p_from, 'document_version_id', p_version));
    RETURN 'text_conflict';
  END IF;

  -- New text: rebuild the current timeline with it, in date order.
  SELECT valid_to INTO last_end FROM legal.legal_versions
  WHERE instrument_id = p_instrument AND superseded_at IS NULL ORDER BY valid_from DESC LIMIT 1;

  IF to_regclass('pg_temp._timeline') IS NULL THEN
    CREATE TEMP TABLE _timeline (
      old_id UUID, valid_from DATE, valid_from_precision core.date_precision, text_checksum CHAR(64),
      source_document_id UUID, source_version_id UUID, version_number INT, valid_to DATE
    ) ON COMMIT DROP;
  END IF;
  TRUNCATE _timeline;
  INSERT INTO _timeline (old_id, valid_from, valid_from_precision, text_checksum, source_document_id, source_version_id)
  SELECT id, valid_from, valid_from_precision, text_checksum, source_document_id, source_version_id
  FROM legal.legal_versions WHERE instrument_id = p_instrument AND superseded_at IS NULL
  UNION ALL
  SELECT NULL, p_from, 'day', p_text, p_document, p_version;

  UPDATE _timeline t SET version_number = o.n, valid_to = o.next_from
  FROM (SELECT valid_from, row_number() OVER w AS n, lead(valid_from) OVER w AS next_from
        FROM _timeline WINDOW w AS (ORDER BY valid_from)) o
  WHERE t.valid_from = o.valid_from;
  -- The latest version keeps the end it had (NULL while in force), unless the new text is later.
  UPDATE _timeline SET valid_to = CASE WHEN p_from = valid_from THEN NULL ELSE last_end END
  WHERE valid_to IS NULL;

  -- Retire every belief that changes, then record the new ones.
  FOR r IN SELECT t.*, lv.version_number AS old_number, lv.valid_to AS old_to
           FROM _timeline t JOIN legal.legal_versions lv ON lv.id = t.old_id LOOP
    IF r.old_number <> r.version_number OR r.old_to IS DISTINCT FROM r.valid_to THEN
      UPDATE legal.legal_versions SET superseded_at = ts WHERE id = r.old_id;
    ELSE
      DELETE FROM _timeline WHERE old_id = r.old_id;  -- unchanged, keep as is
    END IF;
  END LOOP;

  INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_from_precision, valid_to,
                                    recorded_at, source_document_id, text_checksum, source_version_id)
  SELECT p_instrument, version_number, valid_from, valid_from_precision, valid_to,
         ts, source_document_id, text_checksum, source_version_id
  FROM _timeline;
  RETURN 'new_legal_version';
END $$;

-- Same contract as in 0002, with history-aware versions. Outcomes:
--   'new_document' | 'new_file' | 'new_legal_version' | 'unchanged' | 'text_conflict' | 'date_conflict'
CREATE OR REPLACE FUNCTION core.load_extracted_record(rec JSONB, f JSONB) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  rec_status core.verification_status := (rec->>'verification_status')::core.verification_status;
  v_from     DATE := COALESCE((rec->>'valid_from')::date, (rec->>'published_on')::date);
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
    legal := legal.record_text_version(inst_id, v_from, rec->>'text_checksum', doc_id, ver_id);
    IF legal IN ('text_conflict', 'date_conflict') THEN RETURN legal; END IF;
    IF legal = 'new_legal_version' AND NOT is_new_doc THEN RETURN legal; END IF;
  END IF;

  RETURN CASE WHEN is_new_doc THEN 'new_document' WHEN is_new_file THEN 'new_file' ELSE 'unchanged' END;
END $$;

COMMIT;
