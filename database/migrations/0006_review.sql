-- 0006: human review workflow (ADR-014).
-- Registered people review records from a queue. One call records a whole review: the five
-- inclusion tests, domains, an optional impact interpretation, notes, sources, and the status.
BEGIN;

-- Only registered people can review. Nothing registers itself: a person is added by name.
CREATE TABLE research.reviewers (
  name       TEXT PRIMARY KEY CHECK (name ~ '\S' AND length(name) <= 120),
  added_by   TEXT NOT NULL,
  added_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  active     BOOLEAN NOT NULL DEFAULT TRUE,
  -- Reviews of records about Indigenous peoples follow the CARE Principles (charter);
  -- this marks reviewers recognised for that work. It records, it does not gate (yet).
  care_reviewer BOOLEAN NOT NULL DEFAULT FALSE,
  notes      TEXT
);

-- A subject to review. It may have no document yet: then it waits for a source.
CREATE TABLE research.review_items (
  id                SERIAL PRIMARY KEY,
  queue             TEXT NOT NULL,
  priority          INTEGER NOT NULL DEFAULT 100,
  subject           TEXT NOT NULL,
  language_group_id UUID,                    -- the record's EN and FR documents
  status            TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('needs_source', 'open', 'done', 'skipped')),
  guidance          TEXT,                    -- what to look out for, from the research backlog
  mapping_note      TEXT,                    -- why this document was proposed for this subject
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  closed_at         TIMESTAMPTZ,
  CHECK ((status = 'needs_source') = (language_group_id IS NULL)),
  UNIQUE (queue, subject)
);
CREATE INDEX ON research.review_items (queue, status, priority);

CREATE TABLE research.reviews (
  id             BIGSERIAL PRIMARY KEY,
  review_item_id INTEGER REFERENCES research.review_items(id),
  document_id    UUID NOT NULL REFERENCES core.documents(id),
  reviewer       TEXT NOT NULL REFERENCES research.reviewers(name),
  decision       TEXT NOT NULL CHECK (decision IN ('verified', 'rejected', 'needs_correction')),
  status_before  core.verification_status NOT NULL,
  notes          TEXT,
  sources        TEXT[] NOT NULL DEFAULT '{}',   -- what the reviewer checked the record against
  reviewed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON research.reviews (document_id, reviewed_at);

-- Who changed a status: the reviewer of the transaction when there is one.
CREATE OR REPLACE FUNCTION audit.log_status_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'INSERT' OR NEW.verification_status IS DISTINCT FROM OLD.verification_status THEN
    INSERT INTO audit.status_changes (document_id, old_status, new_status, changed_by)
    VALUES (NEW.id, CASE WHEN TG_OP = 'UPDATE' THEN OLD.verification_status END,
            NEW.verification_status, COALESCE(NULLIF(current_setting('ssfa.actor', true), ''), NEW.verified_by));
  END IF;
  RETURN NEW;
END $$;

-- Record one person's review of one document.
--   p_tests      : {"canadian_connection": bool, "historical_relevance": bool, "substantive_relevance": bool,
--                   "research_relevance": bool, "source_traceability": bool}
--   p_categories : taxonomy codes to add (DEI-03, ...)
--   p_interpretation (optional): {"document_function": "...", "historical_effects": [...], "rationale": "..."}
-- Rules: the reviewer is registered and active; verified needs all five tests true, at least one
-- category (existing or new) and at least one source; rejected and needs_correction need notes.
CREATE OR REPLACE FUNCTION research.record_review(
  p_document UUID, p_reviewer TEXT, p_decision TEXT, p_tests JSONB, p_categories TEXT[],
  p_sources TEXT[], p_notes TEXT, p_interpretation JSONB DEFAULT NULL, p_item INTEGER DEFAULT NULL)
RETURNS BIGINT LANGUAGE plpgsql AS $$
DECLARE
  doc        core.documents%ROWTYPE;
  t          TEXT;
  all_pass   BOOLEAN;
  old_assess JSONB;
  new_assess JSONB;
  review_id  BIGINT;
  new_status core.verification_status;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM research.reviewers WHERE name = p_reviewer AND active) THEN
    RAISE EXCEPTION 'reviewer % is not a registered, active reviewer', p_reviewer;
  END IF;
  SELECT * INTO doc FROM core.documents WHERE id = p_document FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'no document %', p_document; END IF;
  IF p_decision NOT IN ('verified', 'rejected', 'needs_correction') THEN
    RAISE EXCEPTION 'decision must be verified, rejected or needs_correction, not %', p_decision;
  END IF;
  FOREACH t IN ARRAY ARRAY['canadian_connection', 'historical_relevance', 'substantive_relevance',
                           'research_relevance', 'source_traceability'] LOOP
    IF jsonb_typeof(p_tests->t) IS DISTINCT FROM 'boolean' THEN
      RAISE EXCEPTION 'inclusion test % needs a yes or no answer', t;
    END IF;
  END LOOP;
  all_pass := (p_tests->>'canadian_connection')::boolean AND (p_tests->>'historical_relevance')::boolean
          AND (p_tests->>'substantive_relevance')::boolean AND (p_tests->>'research_relevance')::boolean
          AND (p_tests->>'source_traceability')::boolean;
  IF p_categories IS NOT NULL AND EXISTS (
       SELECT 1 FROM unnest(p_categories) c WHERE c NOT IN (SELECT code FROM taxonomy.rights_categories)) THEN
    RAISE EXCEPTION 'unknown taxonomy code in %', p_categories;
  END IF;
  IF p_decision = 'verified' THEN
    IF NOT all_pass THEN
      RAISE EXCEPTION 'a record is included only if it passes all five inclusion tests; reject it instead';
    END IF;
    IF COALESCE(cardinality(p_sources), 0) = 0 OR NOT EXISTS (SELECT 1 FROM unnest(p_sources) s WHERE s ~ '\S') THEN
      RAISE EXCEPTION 'verifying needs at least one source the record was checked against';
    END IF;
    IF COALESCE(cardinality(p_categories), 0) = 0
       AND NOT EXISTS (SELECT 1 FROM research.document_categories WHERE document_id = p_document) THEN
      RAISE EXCEPTION 'verifying needs at least one taxonomy domain';
    END IF;
  ELSIF COALESCE(p_notes, '') !~ '\S' THEN
    RAISE EXCEPTION 'a % decision needs notes saying why', p_decision;
  END IF;

  PERFORM set_config('ssfa.actor', p_reviewer, true);

  -- Inclusion tests: one current assessment per document; a changed one keeps its history.
  new_assess := p_tests || jsonb_build_object('reviewer', p_reviewer);
  SELECT to_jsonb(a) - 'document_id' INTO old_assess FROM research.inclusion_assessments a WHERE document_id = p_document;
  INSERT INTO research.inclusion_assessments (document_id, canadian_connection, historical_relevance,
    substantive_relevance, research_relevance, source_traceability, reviewer, notes)
  VALUES (p_document, (p_tests->>'canadian_connection')::boolean, (p_tests->>'historical_relevance')::boolean,
          (p_tests->>'substantive_relevance')::boolean, (p_tests->>'research_relevance')::boolean,
          (p_tests->>'source_traceability')::boolean, p_reviewer, p_notes)
  ON CONFLICT (document_id) DO UPDATE SET
    canadian_connection = EXCLUDED.canadian_connection, historical_relevance = EXCLUDED.historical_relevance,
    substantive_relevance = EXCLUDED.substantive_relevance, research_relevance = EXCLUDED.research_relevance,
    source_traceability = EXCLUDED.source_traceability, reviewer = EXCLUDED.reviewer, notes = EXCLUDED.notes,
    assessed_at = now();
  IF old_assess IS NOT NULL THEN
    INSERT INTO audit.correction_history (table_name, row_id, old_value, new_value, reason, reviewer)
    VALUES ('research.inclusion_assessments', p_document::text, old_assess, new_assess,
            COALESCE(NULLIF(p_notes, ''), 'reassessed in review'), p_reviewer);
  END IF;

  INSERT INTO research.document_categories (document_id, category_code, reviewer)
  SELECT p_document, c, p_reviewer FROM unnest(COALESCE(p_categories, '{}')) c
  ON CONFLICT (document_id, category_code) DO NOTHING;

  -- Interpretations are added side by side, never overwritten (methodology §3).
  IF p_interpretation IS NOT NULL THEN
    INSERT INTO research.impact_interpretations (document_id, document_function, historical_effects,
                                                 rationale, reviewer, supporting_sources)
    VALUES (p_document, (p_interpretation->>'document_function')::research.document_function,
            ARRAY(SELECT jsonb_array_elements_text(p_interpretation->'historical_effects'))::research.historical_effect[],
            p_interpretation->>'rationale', p_reviewer, COALESCE(p_sources, '{}'));
  END IF;
  IF COALESCE(p_notes, '') ~ '\S' THEN
    INSERT INTO research.annotations (document_id, annotation, reviewer) VALUES (p_document, p_notes, p_reviewer);
  END IF;

  INSERT INTO research.reviews (review_item_id, document_id, reviewer, decision, status_before, notes, sources)
  VALUES (p_item, p_document, p_reviewer, p_decision, doc.verification_status, p_notes, COALESCE(p_sources, '{}'))
  RETURNING id INTO review_id;

  new_status := CASE p_decision WHEN 'verified' THEN 'human_verified' WHEN 'rejected' THEN 'rejected'
                ELSE 'needs_correction' END::core.verification_status;
  UPDATE core.documents SET
    verification_status = new_status,
    verified_by = CASE WHEN p_decision = 'verified' THEN p_reviewer END,
    verified_at = CASE WHEN p_decision = 'verified' THEN now() END
  WHERE id = p_document;
  IF doc.verification_status = 'published' THEN
    INSERT INTO audit.publication_history (document_id, action, actor) VALUES (p_document, 'corrected', p_reviewer);
  END IF;

  -- The item is done once every document in its group has a decision.
  IF p_item IS NOT NULL THEN
    UPDATE research.review_items i SET status = 'done', closed_at = now()
     WHERE i.id = p_item AND i.status = 'open'
       AND NOT EXISTS (SELECT 1 FROM core.documents d WHERE d.language_group_id = i.language_group_id
                         AND NOT EXISTS (SELECT 1 FROM research.reviews r WHERE r.document_id = d.id AND r.review_item_id = i.id));
  END IF;
  RETURN review_id;
END $$;

-- What each queue holds, and how far review has got.
CREATE OR REPLACE VIEW research.review_queue AS
SELECT i.id, i.queue, i.priority, i.subject, i.status,
       (SELECT string_agg(d.canonical_identifier || ' ' || d.language || '=' || d.verification_status, ', '
                          ORDER BY d.language)
          FROM core.documents d WHERE d.language_group_id = i.language_group_id) AS documents,
       (SELECT count(*) FROM research.reviews r WHERE r.review_item_id = i.id) AS reviews
  FROM research.review_items i;

COMMIT;
