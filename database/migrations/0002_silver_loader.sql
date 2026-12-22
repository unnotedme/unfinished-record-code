-- SSFA migration 0002: loading extracted (silver) records into the core and legal schemas.
--
-- The loader in data-engineering/ssfa_ingest/load.py writes one SELECT per record that calls
-- core.load_extracted_record(). Keeping the rules here means every client gets them, and
-- database/check.sql can test them.
BEGIN;

-- Per-file facts (dates, counts, section list) belong to a version, not to the document.
ALTER TABLE core.document_versions
  ADD COLUMN metadata JSONB NOT NULL DEFAULT '{}';
ALTER TABLE core.document_versions
  ADD CONSTRAINT document_versions_document_checksum_key UNIQUE (document_id, checksum);

-- A run report can be loaded more than once; run_key makes that a no-op.
ALTER TABLE audit.ingestion_runs
  ADD COLUMN run_key TEXT UNIQUE,
  ADD COLUMN details JSONB NOT NULL DEFAULT '{}';

-- Loads one extracted record and its bronze file. Returns what happened:
--   'new_document'        first time this document (identifier + language) is seen
--   'new_file'            known document, new consolidation file, same legal version
--   'new_legal_version'   known document, later point-in-time date: previous version closed
--   'unchanged'           this exact file is already loaded
--   'older_than_current'  file's point-in-time date is earlier than the current version; file
--                         stored, legal versions left alone (history backfill is separate work)
-- Ingestion never reviews (ADR-006): records beyond 'extracted' are refused, and a document
-- someone has already reviewed keeps its title and status.
CREATE FUNCTION core.load_extracted_record(rec JSONB, f JSONB) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE
  rec_status core.verification_status := (rec->>'verification_status')::core.verification_status;
  v_from     DATE := (rec->>'published_on')::date;
  ts         TIMESTAMPTZ := clock_timestamp();
  doc_id     UUID;
  ver_id     UUID;
  inst_id    UUID;
  cur        legal.legal_versions%ROWTYPE;
  is_new_doc BOOLEAN := FALSE;
BEGIN
  IF rec_status NOT IN ('discovered', 'ingested', 'extracted') THEN
    RAISE EXCEPTION 'loader accepts only pre-review records; % (%) has status %',
      rec->>'canonical_identifier', rec->>'language', rec_status;
  END IF;

  -- Document (one row per language, ADR-008)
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
    -- Only unreviewed records follow the source; status only moves forward.
    UPDATE core.documents
       SET title = rec->>'title',
           verification_status = GREATEST(verification_status, rec_status),
           language_group_id = COALESCE(language_group_id, (rec->>'language_group_id')::uuid)
     WHERE id = doc_id
       AND verification_status IN ('discovered', 'ingested', 'extracted')
       AND (title <> rec->>'title' OR verification_status < rec_status OR language_group_id IS NULL);
  END IF;

  -- Where it came from: latest retrieval wins; full history is in audit.source_snapshots.
  INSERT INTO core.document_sources (document_id, source_id, source_identifier, source_url, retrieved_at)
  VALUES (doc_id, rec->>'source_id', rec->>'source_identifier', rec->>'source_url',
          (rec->>'retrieved_at')::timestamptz)
  ON CONFLICT (document_id, source_id, source_identifier) DO UPDATE
    SET source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at
    WHERE EXCLUDED.retrieved_at > core.document_sources.retrieved_at;

  -- Version + file, keyed by checksum
  SELECT id INTO ver_id FROM core.document_versions
  WHERE document_id = doc_id AND checksum = rec->>'checksum';
  IF FOUND THEN
    RETURN 'unchanged';
  END IF;

  INSERT INTO core.document_versions (document_id, version_label, published_at, checksum, metadata)
  VALUES (doc_id,
          COALESCE(v_from::text, 'undated') || ' ' || left(rec->>'checksum', 12),
          v_from, rec->>'checksum', COALESCE(rec->'metadata', '{}'))
  RETURNING id INTO ver_id;

  INSERT INTO core.document_files (version_id, file_uri, mime_type, file_size, checksum)
  VALUES (ver_id, f->>'uri', f->>'mime_type', (f->>'size')::bigint, rec->>'checksum');

  -- Legal instrument and bitemporal version (ADR-004)
  IF rec->>'document_type' NOT IN ('act', 'regulation', 'constitutional_provision', 'constitutional_amendment', 'bylaw')
     OR v_from IS NULL THEN
    RETURN CASE WHEN is_new_doc THEN 'new_document' ELSE 'new_file' END;
  END IF;

  INSERT INTO legal.instruments (document_id, instrument_type, jurisdiction_code)
  VALUES (doc_id, (rec->>'document_type')::core.document_type, rec->>'jurisdiction_code')
  ON CONFLICT (document_id) DO NOTHING;
  SELECT id INTO inst_id FROM legal.instruments WHERE document_id = doc_id;

  SELECT * INTO cur FROM legal.legal_versions
  WHERE instrument_id = inst_id AND superseded_at IS NULL AND valid_to IS NULL
  ORDER BY valid_from DESC LIMIT 1;

  IF NOT FOUND THEN
    INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_to, recorded_at, source_document_id)
    VALUES (inst_id,
            COALESCE((SELECT max(version_number) FROM legal.legal_versions WHERE instrument_id = inst_id), 0) + 1,
            v_from, NULL, ts, doc_id);
  ELSIF v_from = cur.valid_from THEN
    NULL;  -- same text in force; only the consolidation file changed
  ELSIF v_from > cur.valid_from THEN
    -- Correct by superseding, never by editing (ADR-004): retire the open-ended belief,
    -- record the same version closed at the new date, then the new version.
    UPDATE legal.legal_versions SET superseded_at = ts WHERE id = cur.id;
    INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_from_precision,
                                      valid_to, recorded_at, source_document_id)
    VALUES (inst_id, cur.version_number, cur.valid_from, cur.valid_from_precision, v_from, ts, cur.source_document_id);
    INSERT INTO legal.legal_versions (instrument_id, version_number, valid_from, valid_to, recorded_at, source_document_id)
    VALUES (inst_id,
            (SELECT max(version_number) FROM legal.legal_versions WHERE instrument_id = inst_id) + 1,
            v_from, NULL, ts, doc_id);
    RETURN 'new_legal_version';
  ELSE
    RETURN 'older_than_current';
  END IF;

  RETURN CASE WHEN is_new_doc THEN 'new_document' ELSE 'new_file' END;
END $$;

COMMIT;
