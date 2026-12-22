-- 0009: large loads no longer run out of lock slots.
-- legal.record_text_version (0004) created and dropped a temporary table on every call. Each new
-- table takes a lock held until the transaction commits, so loading 7,820 regulation records in
-- one transaction exceeded max_locks_per_transaction. The table is now created once per
-- transaction and emptied on each call; the function's behaviour is otherwise unchanged.

CREATE OR REPLACE FUNCTION legal.record_text_version(p_instrument UUID, p_from DATE, p_precision core.date_precision,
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

  -- One scratch table per transaction, emptied on each call: a new table per call takes a
  -- lock that is held until commit, and a load of thousands of records ran out of lock slots.
  IF to_regclass('pg_temp._timeline') IS NULL THEN
    CREATE TEMP TABLE _timeline (
      old_id UUID, valid_from DATE, valid_from_precision core.date_precision, text_checksum CHAR(64),
      source_document_id UUID, source_version_id UUID, version_number INT, valid_to DATE
    ) ON COMMIT DROP;
  ELSE
    TRUNCATE _timeline;
  END IF;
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
