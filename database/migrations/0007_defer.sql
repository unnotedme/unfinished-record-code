-- 0007: defer and reopen review items (ADR-014 follow-up).
-- A deferred item leaves the open queue with a reason and a named reviewer; reopening brings it back.
-- The unused 'skipped' status is replaced by 'deferred'.
BEGIN;

ALTER TABLE research.review_items DROP CONSTRAINT review_items_status_check;
ALTER TABLE research.review_items DROP CONSTRAINT review_items_check;
UPDATE research.review_items SET status = CASE WHEN language_group_id IS NULL THEN 'needs_source' ELSE 'open' END
 WHERE status = 'skipped';
ALTER TABLE research.review_items
  ADD CONSTRAINT review_items_status_check CHECK (status IN ('needs_source', 'open', 'done', 'deferred')),
  -- waiting for a source means no record yet; open and done items have one; a deferred item may have either
  ADD CONSTRAINT review_items_group_check CHECK (
    (status = 'needs_source' AND language_group_id IS NULL)
    OR (status IN ('open', 'done') AND language_group_id IS NOT NULL)
    OR status = 'deferred'),
  ADD COLUMN deferred_reason TEXT,
  ADD COLUMN deferred_by     TEXT REFERENCES research.reviewers(name),
  ADD COLUMN deferred_at     TIMESTAMPTZ,
  ADD CONSTRAINT review_items_deferred_check CHECK (
    (status = 'deferred') = (deferred_reason IS NOT NULL AND deferred_by IS NOT NULL AND deferred_at IS NOT NULL));

CREATE TABLE research.review_item_events (
  id             BIGSERIAL PRIMARY KEY,
  review_item_id INTEGER NOT NULL REFERENCES research.review_items(id),
  action         TEXT NOT NULL CHECK (action IN ('deferred', 'reopened')),
  reviewer       TEXT NOT NULL REFERENCES research.reviewers(name),
  reason         TEXT NOT NULL,
  at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION research.defer_item(p_item INTEGER, p_reviewer TEXT, p_reason TEXT)
RETURNS TEXT LANGUAGE plpgsql AS $$
DECLARE it research.review_items%ROWTYPE;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM research.reviewers WHERE name = p_reviewer AND active) THEN
    RAISE EXCEPTION 'reviewer % is not a registered, active reviewer', p_reviewer;
  END IF;
  IF COALESCE(p_reason, '') !~ '\S' THEN RAISE EXCEPTION 'deferring needs a reason'; END IF;
  SELECT * INTO it FROM research.review_items WHERE id = p_item FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'no review item %', p_item; END IF;
  IF it.status NOT IN ('open', 'needs_source') THEN
    RAISE EXCEPTION 'item % is %; only open or waiting items can be deferred', p_item, it.status;
  END IF;
  UPDATE research.review_items SET status = 'deferred', deferred_reason = p_reason, deferred_by = p_reviewer,
         deferred_at = now() WHERE id = p_item;
  INSERT INTO research.review_item_events (review_item_id, action, reviewer, reason) VALUES (p_item, 'deferred', p_reviewer, p_reason);
  RETURN format('item %s deferred', p_item);
END $$;

CREATE OR REPLACE FUNCTION research.reopen_item(p_item INTEGER, p_reviewer TEXT, p_reason TEXT)
RETURNS TEXT LANGUAGE plpgsql AS $$
DECLARE it research.review_items%ROWTYPE; next_status TEXT;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM research.reviewers WHERE name = p_reviewer AND active) THEN
    RAISE EXCEPTION 'reviewer % is not a registered, active reviewer', p_reviewer;
  END IF;
  IF COALESCE(p_reason, '') !~ '\S' THEN RAISE EXCEPTION 'reopening needs a reason'; END IF;
  SELECT * INTO it FROM research.review_items WHERE id = p_item FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'no review item %', p_item; END IF;
  IF it.status <> 'deferred' THEN RAISE EXCEPTION 'item % is %, not deferred', p_item, it.status; END IF;
  next_status := CASE WHEN it.language_group_id IS NULL THEN 'needs_source' ELSE 'open' END;
  UPDATE research.review_items SET status = next_status, deferred_reason = NULL, deferred_by = NULL, deferred_at = NULL
   WHERE id = p_item;
  INSERT INTO research.review_item_events (review_item_id, action, reviewer, reason) VALUES (p_item, 'reopened', p_reviewer, p_reason);
  RETURN format('item %s reopened (%s)', p_item, next_status);
END $$;

CREATE OR REPLACE VIEW research.review_queue AS
SELECT i.id, i.queue, i.priority, i.subject, i.status,
       (SELECT string_agg(d.canonical_identifier || ' ' || d.language || '=' || d.verification_status, ', '
                          ORDER BY d.language)
          FROM core.documents d WHERE d.language_group_id = i.language_group_id) AS documents,
       (SELECT count(*) FROM research.reviews r WHERE r.review_item_id = i.id) AS reviews,
       i.deferred_reason, i.deferred_by
  FROM research.review_items i;

COMMIT;
