-- 0008: link regulations to the Acts they are made under (ADR-016).
-- Each regulation's newest file names its enabling Act(s) (metadata.enabling_acts). The link is
-- 'regulates_under', regulation -> Act, same language, with the regulation as evidence.
-- Links made here are recomputed on each load; a link with another evidence document is left alone.
BEGIN;

CREATE OR REPLACE FUNCTION legal.link_regulations_to_acts() RETURNS JSONB
LANGUAGE plpgsql AS $$
DECLARE added INTEGER; removed INTEGER; unmatched JSONB;
BEGIN
  CREATE TEMP TABLE _reg_links ON COMMIT DROP AS
  WITH newest AS (
    SELECT DISTINCT ON (v.document_id) v.document_id, v.metadata
      FROM core.document_versions v
      JOIN core.documents d ON d.id = v.document_id AND d.document_type = 'regulation'
     ORDER BY v.document_id, v.metadata->>'current_to' DESC NULLS LAST, v.published_at DESC NULLS LAST, v.id
  )
  SELECT ri.id AS reg_instrument, rd.id AS reg_document, rd.language, ch.chapter,
         ai.id AS act_instrument, (n.metadata->>'registered_on')::date AS registered_on
    FROM newest n
    JOIN core.documents rd ON rd.id = n.document_id
    JOIN legal.instruments ri ON ri.document_id = rd.id
    CROSS JOIN LATERAL jsonb_array_elements_text(COALESCE(n.metadata->'enabling_acts', '[]')) AS ch(chapter)
    LEFT JOIN core.documents ad ON ad.canonical_identifier = 'CA/act/' || ch.chapter AND ad.language = rd.language
    LEFT JOIN legal.instruments ai ON ai.document_id = ad.id;

  DELETE FROM legal.relationships r
   WHERE r.relationship_type = 'regulates_under'
     AND r.evidence_document_id IN (SELECT reg_document FROM _reg_links UNION
                                    SELECT d.id FROM core.documents d WHERE d.document_type = 'regulation')
     AND r.evidence_document_id = (SELECT i.document_id FROM legal.instruments i WHERE i.id = r.source_instrument_id)
     AND NOT EXISTS (SELECT 1 FROM _reg_links l WHERE l.reg_instrument = r.source_instrument_id
                       AND l.act_instrument = r.target_instrument_id);
  GET DIAGNOSTICS removed = ROW_COUNT;

  INSERT INTO legal.relationships (source_instrument_id, target_instrument_id, relationship_type, effective_date, evidence_document_id)
  SELECT reg_instrument, act_instrument, 'regulates_under', registered_on, reg_document
    FROM _reg_links WHERE act_instrument IS NOT NULL
  ON CONFLICT (source_instrument_id, target_instrument_id, relationship_type) DO UPDATE
    SET effective_date = EXCLUDED.effective_date
    WHERE relationships.effective_date IS DISTINCT FROM EXCLUDED.effective_date
      AND relationships.evidence_document_id = EXCLUDED.evidence_document_id;
  GET DIAGNOSTICS added = ROW_COUNT;

  -- Chapters no loaded Act matches (a repealed Act, or one not loaded yet), English only to count each once.
  SELECT COALESCE(jsonb_object_agg(chapter, n), '{}') INTO unmatched
    FROM (SELECT chapter, count(*) n FROM _reg_links WHERE act_instrument IS NULL AND language = 'en'
           GROUP BY chapter ORDER BY count(*) DESC LIMIT 20) u;

  DROP TABLE _reg_links;
  RETURN jsonb_build_object('links_written_or_redated', added, 'links_removed', removed,
                            'links_total', (SELECT count(*) FROM legal.relationships WHERE relationship_type = 'regulates_under'),
                            'unmatched_chapters_top20', unmatched);
END $$;

COMMIT;
