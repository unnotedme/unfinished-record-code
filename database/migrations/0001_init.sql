-- Still So Far Away: initial schema (Milestone 0)
-- Vocabularies mirror research/taxonomy/vocabularies.json; a test keeps them in sync.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS btree_gist; -- temporal exclusion constraints
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector, used from ML-04 onward

CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS legal;
CREATE SCHEMA IF NOT EXISTS taxonomy;
CREATE SCHEMA IF NOT EXISTS research;
CREATE SCHEMA IF NOT EXISTS ai;
CREATE SCHEMA IF NOT EXISTS audit;

-- ---------------------------------------------------------------------------
-- Controlled vocabularies
-- ---------------------------------------------------------------------------
CREATE TYPE core.verification_status AS ENUM (
  'discovered', 'ingested', 'extracted', 'ai_classified', 'pending_review',
  'human_verified', 'published', 'rejected', 'needs_correction');

CREATE TYPE core.record_family AS ENUM (
  'legislative', 'parliamentary_government', 'judicial_rights', 'historical_implementation');

CREATE TYPE core.legal_force AS ENUM (
  'binding_law', 'proposed_law', 'judicial_authority', 'policy',
  'international_commitment', 'evidence_only');

CREATE TYPE core.document_type AS ENUM (
  'act', 'bill', 'regulation', 'constitutional_provision', 'constitutional_amendment',
  'bylaw', 'debate', 'committee_report', 'royal_commission', 'government_report',
  'court_decision', 'tribunal_decision', 'treaty', 'international_convention',
  'historical_policy', 'implementation_report', 'statistical_release',
  'secondary_source', 'historical_event');

CREATE TYPE core.date_precision AS ENUM ('day', 'month', 'year', 'unknown');

CREATE TYPE core.source_type AS ENUM (
  'official_legislation', 'official_parliamentary', 'official_judicial',
  'government_archive', 'academic', 'journalism', 'community_archive', 'international_body');

CREATE TYPE research.document_function AS ENUM (
  'protective', 'restrictive', 'administrative', 'declaratory', 'remedial',
  'procedural', 'mixed', 'undetermined');

CREATE TYPE research.historical_effect AS ENUM (
  'expanded_legal_recognition', 'restricted_legal_recognition',
  'expanded_access_to_rights', 'restricted_access_to_rights',
  'changed_enforcement_mechanisms', 'established_government_responsibilities',
  'reproduced_structural_exclusion', 'effect_not_established');

CREATE TYPE legal.relationship_type AS ENUM (
  'amends', 'repeals', 'replaces', 'implements', 'regulates_under', 'interprets',
  'challenges', 'references', 'extends_protection', 'limits_protection', 'derived_from');

CREATE TYPE legal.legislative_event_type AS ENUM (
  'introduced', 'first_reading', 'second_reading', 'committee_referral',
  'committee_report', 'third_reading', 'passed_house', 'passed_senate',
  'royal_assent', 'coming_into_force', 'died_on_order_paper', 'defeated',
  'withdrawn', 'repealed');

-- ---------------------------------------------------------------------------
-- Taxonomy
-- ---------------------------------------------------------------------------
CREATE TABLE taxonomy.jurisdictions (
  code        TEXT PRIMARY KEY,
  name_en     TEXT NOT NULL,
  name_fr     TEXT NOT NULL,
  level       TEXT NOT NULL CHECK (level IN ('federal','provincial','territorial','municipal','international')),
  parent_code TEXT REFERENCES taxonomy.jurisdictions(code)
);

CREATE TABLE taxonomy.rights_categories (
  code        TEXT PRIMARY KEY CHECK (code ~ '^DEI-[0-9]{2}(\.[0-9]+)*$'),
  name_en     TEXT NOT NULL,
  name_fr     TEXT NOT NULL,
  parent_code TEXT REFERENCES taxonomy.rights_categories(code)
);

CREATE TABLE taxonomy.population_groups (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name_en          TEXT NOT NULL UNIQUE,
  name_fr          TEXT,
  -- Terms used in historical sources, kept for search; never used as display labels.
  historical_terms TEXT[] NOT NULL DEFAULT '{}'
);

-- ---------------------------------------------------------------------------
-- Core documents and provenance
-- ---------------------------------------------------------------------------
CREATE TABLE core.sources (
  id             TEXT PRIMARY KEY,               -- e.g. 'justice-laws'
  institution    TEXT NOT NULL,
  name           TEXT NOT NULL,
  source_type    core.source_type NOT NULL,
  base_url       TEXT,
  licence        TEXT NOT NULL,
  coverage_notes TEXT
);

CREATE TABLE core.documents (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_identifier TEXT NOT NULL,            -- e.g. 'CA/act/H-6'
  title                TEXT NOT NULL,
  common_title         TEXT,
  record_family        core.record_family NOT NULL,
  document_type        core.document_type NOT NULL,
  legal_force          core.legal_force NOT NULL,
  language             CHAR(2) NOT NULL CHECK (language IN ('en','fr','iu','cr','oj','mi','xx')),
  -- English and French versions share a group but are never merged (ADR-008).
  language_group_id    UUID,
  jurisdiction_code    TEXT NOT NULL REFERENCES taxonomy.jurisdictions(code),
  is_historical_context BOOLEAN NOT NULL DEFAULT FALSE,  -- pre-1867 collection
  verification_status  core.verification_status NOT NULL DEFAULT 'discovered',
  verified_by          TEXT,
  verified_at          TIMESTAMPTZ,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (canonical_identifier, language),
  -- ADR-006: only a named human can verify or publish.
  CONSTRAINT human_verification_required CHECK (
    verification_status NOT IN ('human_verified','published')
    OR (verified_by IS NOT NULL AND verified_at IS NOT NULL))
);

CREATE TABLE core.document_versions (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id   UUID NOT NULL REFERENCES core.documents(id),
  version_label TEXT NOT NULL,
  published_at  DATE,
  checksum      CHAR(64) NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
  UNIQUE (document_id, version_label)
);

CREATE TABLE core.document_files (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  version_id UUID NOT NULL REFERENCES core.document_versions(id),
  file_uri   TEXT NOT NULL,                       -- s3://ssfa-data/bronze/...
  mime_type  TEXT NOT NULL,
  file_size  BIGINT NOT NULL CHECK (file_size >= 0),
  checksum   CHAR(64) NOT NULL UNIQUE CHECK (checksum ~ '^[0-9a-f]{64}$')
);

CREATE TABLE core.document_sources (
  document_id       UUID NOT NULL REFERENCES core.documents(id),
  source_id         TEXT NOT NULL REFERENCES core.sources(id),
  source_identifier TEXT NOT NULL,
  source_url        TEXT NOT NULL,                 -- every published record is traceable
  retrieved_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (document_id, source_id, source_identifier)
);

CREATE TABLE core.document_references (
  source_document_id UUID NOT NULL REFERENCES core.documents(id),
  target_document_id UUID NOT NULL REFERENCES core.documents(id),
  reference_type     TEXT NOT NULL,
  PRIMARY KEY (source_document_id, target_document_id, reference_type),
  CHECK (source_document_id <> target_document_id)
);

-- ---------------------------------------------------------------------------
-- Legal
-- ---------------------------------------------------------------------------
CREATE TABLE legal.instruments (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id       UUID NOT NULL UNIQUE REFERENCES core.documents(id),
  instrument_type   core.document_type NOT NULL,
  jurisdiction_code TEXT NOT NULL REFERENCES taxonomy.jurisdictions(code)
);

CREATE TABLE legal.bills (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID NOT NULL UNIQUE REFERENCES core.documents(id),
  bill_number TEXT NOT NULL,
  parliament  SMALLINT,
  session     SMALLINT,
  chamber     TEXT CHECK (chamber IN ('house','senate','legislature')),
  -- the Act this bill became, if any
  enacted_instrument_id UUID REFERENCES legal.instruments(id)
);

CREATE TABLE legal.legislative_events (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  bill_id        UUID NOT NULL REFERENCES legal.bills(id),
  event_type     legal.legislative_event_type NOT NULL,
  event_date     DATE NOT NULL,
  date_precision core.date_precision NOT NULL DEFAULT 'day',
  chamber        TEXT,
  -- A Royal Assent must cite its own evidence, never be inferred (charter §18).
  source_document_id UUID REFERENCES core.documents(id),
  CONSTRAINT royal_assent_needs_source CHECK (
    event_type <> 'royal_assent' OR source_document_id IS NOT NULL)
);

-- Bitemporal versions (ADR-004).
--   valid_from/valid_to      : when the text had legal effect   (valid time)
--   recorded_at/superseded_at: when SSFA held this belief       (transaction time)
CREATE TABLE legal.legal_versions (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  instrument_id       UUID NOT NULL REFERENCES legal.instruments(id),
  version_number      INTEGER NOT NULL CHECK (version_number > 0),
  valid_from          DATE NOT NULL,
  valid_from_precision core.date_precision NOT NULL DEFAULT 'day',
  valid_to            DATE,                              -- NULL = still in effect
  recorded_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  superseded_at       TIMESTAMPTZ,                       -- NULL = current belief
  source_document_id  UUID NOT NULL REFERENCES core.documents(id),
  UNIQUE (instrument_id, version_number, recorded_at),
  CONSTRAINT valid_range_ordered CHECK (valid_to IS NULL OR valid_to > valid_from),
  CONSTRAINT tx_range_ordered    CHECK (superseded_at IS NULL OR superseded_at > recorded_at),
  -- Among current beliefs, an instrument cannot have two versions in force at once.
  CONSTRAINT no_overlapping_current_versions EXCLUDE USING gist (
    instrument_id WITH =,
    daterange(valid_from, valid_to, '[)') WITH &&
  ) WHERE (superseded_at IS NULL)
);

CREATE TABLE legal.provisions (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  legal_version_id UUID NOT NULL REFERENCES legal.legal_versions(id),
  section_number   TEXT NOT NULL,
  provision_text   TEXT NOT NULL,
  UNIQUE (legal_version_id, section_number)
);

-- Sections can come into force on their own dates.
CREATE TABLE legal.provision_commencements (
  provision_id      UUID NOT NULL REFERENCES legal.provisions(id),
  in_force_from     DATE NOT NULL,
  date_precision    core.date_precision NOT NULL DEFAULT 'day',
  source_document_id UUID NOT NULL REFERENCES core.documents(id),
  PRIMARY KEY (provision_id, in_force_from)
);

CREATE TABLE legal.status_history (
  instrument_id  UUID NOT NULL REFERENCES legal.instruments(id),
  status         TEXT NOT NULL CHECK (status IN ('proposed','enacted','in_force','partially_in_force','repealed','failed','expired','struck_down')),
  effective_from DATE NOT NULL,
  effective_to   DATE,
  PRIMARY KEY (instrument_id, status, effective_from),
  CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

CREATE TABLE legal.relationships (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_instrument_id UUID NOT NULL REFERENCES legal.instruments(id),
  target_instrument_id UUID NOT NULL REFERENCES legal.instruments(id),
  relationship_type    legal.relationship_type NOT NULL,
  effective_date       DATE,
  evidence_document_id UUID REFERENCES core.documents(id),
  UNIQUE (source_instrument_id, target_instrument_id, relationship_type),
  CHECK (source_instrument_id <> target_instrument_id)
);

-- "What did the law say on date d, as SSFA understands it now?"
CREATE FUNCTION legal.version_in_force(p_instrument UUID, p_on DATE)
RETURNS SETOF legal.legal_versions LANGUAGE sql STABLE AS $$
  SELECT * FROM legal.legal_versions
  WHERE instrument_id = p_instrument
    AND superseded_at IS NULL
    AND valid_from <= p_on AND (valid_to IS NULL OR valid_to > p_on)
$$;

-- "What did SSFA believe on date k about the law on date d?"
CREATE FUNCTION legal.version_in_force_as_known(p_instrument UUID, p_on DATE, p_known TIMESTAMPTZ)
RETURNS SETOF legal.legal_versions LANGUAGE sql STABLE AS $$
  SELECT * FROM legal.legal_versions
  WHERE instrument_id = p_instrument
    AND recorded_at <= p_known AND (superseded_at IS NULL OR superseded_at > p_known)
    AND valid_from <= p_on AND (valid_to IS NULL OR valid_to > p_on)
$$;

-- ---------------------------------------------------------------------------
-- Research (human interpretation)
-- ---------------------------------------------------------------------------
CREATE TABLE research.document_categories (
  document_id   UUID NOT NULL REFERENCES core.documents(id),
  category_code TEXT NOT NULL REFERENCES taxonomy.rights_categories(code),
  reviewer      TEXT NOT NULL,
  PRIMARY KEY (document_id, category_code)
);

CREATE TABLE research.document_groups (
  document_id UUID NOT NULL REFERENCES core.documents(id),
  group_id    UUID NOT NULL REFERENCES taxonomy.population_groups(id),
  PRIMARY KEY (document_id, group_id)
);

-- Several interpretations may coexist and contradict each other (charter §8).
CREATE TABLE research.impact_interpretations (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id       UUID NOT NULL REFERENCES core.documents(id),
  document_function research.document_function NOT NULL,
  historical_effects research.historical_effect[] NOT NULL CHECK (cardinality(historical_effects) > 0),
  rationale         TEXT NOT NULL,
  reviewer          TEXT NOT NULL,
  reviewed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  supporting_sources TEXT[] NOT NULL DEFAULT '{}'
);

CREATE TABLE research.inclusion_assessments (
  document_id            UUID PRIMARY KEY REFERENCES core.documents(id),
  canadian_connection    BOOLEAN NOT NULL,
  historical_relevance   BOOLEAN NOT NULL,
  substantive_relevance  BOOLEAN NOT NULL,
  research_relevance     BOOLEAN NOT NULL,
  source_traceability    BOOLEAN NOT NULL,
  reviewer               TEXT NOT NULL,
  notes                  TEXT,
  assessed_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE research.annotations (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID NOT NULL REFERENCES core.documents(id),
  annotation  TEXT NOT NULL,
  reviewer    TEXT NOT NULL,
  reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE research.implementation_evidence (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id        UUID NOT NULL REFERENCES core.documents(id),
  dimension          TEXT NOT NULL CHECK (dimension IN ('legal_recognition','enforcement','implementation','outcomes')),
  population_group_id UUID REFERENCES taxonomy.population_groups(id),
  jurisdiction_code  TEXT REFERENCES taxonomy.jurisdictions(code),
  observation_start  DATE,
  observation_end    DATE,
  methodology        TEXT,
  limitations        TEXT,
  source_id          TEXT NOT NULL REFERENCES core.sources(id),
  review_status      core.verification_status NOT NULL DEFAULT 'pending_review'
);

-- ---------------------------------------------------------------------------
-- AI (kept apart from verified research; ADR-006)
-- ---------------------------------------------------------------------------
CREATE TABLE ai.model_registry (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name       TEXT NOT NULL,
  version    TEXT NOT NULL,
  parameters JSONB NOT NULL DEFAULT '{}',
  registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (name, version)
);

CREATE TABLE ai.document_chunks (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_version_id UUID NOT NULL REFERENCES core.document_versions(id),
  page                INTEGER,
  section             TEXT,
  text                TEXT NOT NULL,
  language            CHAR(2) NOT NULL
);

CREATE TABLE ai.predictions (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID NOT NULL REFERENCES core.documents(id),
  model_id    UUID NOT NULL REFERENCES ai.model_registry(id),   -- always traceable
  task        TEXT NOT NULL,                                     -- e.g. 'domain_classification'
  prediction  JSONB NOT NULL,
  confidence  REAL CHECK (confidence BETWEEN 0 AND 1),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai.prediction_evidence (
  prediction_id UUID NOT NULL REFERENCES ai.predictions(id),
  chunk_id      UUID NOT NULL REFERENCES ai.document_chunks(id),
  evidence_type TEXT NOT NULL,
  PRIMARY KEY (prediction_id, chunk_id)
);

CREATE TABLE ai.human_reviews (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  prediction_id UUID NOT NULL REFERENCES ai.predictions(id),
  reviewer_id   TEXT NOT NULL,
  decision      TEXT NOT NULL CHECK (decision IN ('accepted','corrected','rejected')),
  notes         TEXT,
  reviewed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Dimension fixed when the first embedding model is chosen (ML-04).
CREATE TABLE ai.embeddings (
  chunk_id UUID NOT NULL REFERENCES ai.document_chunks(id),
  model_id UUID NOT NULL REFERENCES ai.model_registry(id),
  vector   vector NOT NULL,
  PRIMARY KEY (chunk_id, model_id)
);

CREATE TABLE ai.evaluation_runs (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  model_id        UUID NOT NULL REFERENCES ai.model_registry(id),
  dataset_version TEXT NOT NULL,
  slice           TEXT NOT NULL DEFAULT 'all',  -- e.g. 'fr', 'pre-1950', 'provincial'
  metrics         JSONB NOT NULL,
  run_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Audit
-- ---------------------------------------------------------------------------
CREATE TABLE audit.ingestion_runs (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id         TEXT NOT NULL REFERENCES core.sources(id),
  connector_version TEXT NOT NULL,
  started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at       TIMESTAMPTZ,
  discovered        INTEGER NOT NULL DEFAULT 0,
  stored_new        INTEGER NOT NULL DEFAULT 0,
  changed           INTEGER NOT NULL DEFAULT 0,
  duplicates        INTEGER NOT NULL DEFAULT 0,
  invalid           INTEGER NOT NULL DEFAULT 0,
  failed            INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE audit.source_snapshots (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ingestion_run_id  UUID REFERENCES audit.ingestion_runs(id),
  source_id         TEXT NOT NULL REFERENCES core.sources(id),
  source_identifier TEXT NOT NULL,
  checksum          CHAR(64) NOT NULL,
  retrieved_at      TIMESTAMPTZ NOT NULL,
  UNIQUE (source_id, source_identifier, checksum)
);

CREATE TABLE audit.pipeline_events (
  id               BIGSERIAL PRIMARY KEY,
  ingestion_run_id UUID REFERENCES audit.ingestion_runs(id),
  level            TEXT NOT NULL CHECK (level IN ('debug','info','warning','error')),
  message          TEXT NOT NULL,
  context          JSONB NOT NULL DEFAULT '{}',
  at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit.data_quality_results (
  id        BIGSERIAL PRIMARY KEY,
  check_name TEXT NOT NULL,
  passed    BOOLEAN NOT NULL,
  details   JSONB NOT NULL DEFAULT '{}',
  run_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit.correction_history (
  id          BIGSERIAL PRIMARY KEY,
  table_name  TEXT NOT NULL,
  row_id      TEXT NOT NULL,
  old_value   JSONB,
  new_value   JSONB,
  reason      TEXT NOT NULL,
  reviewer    TEXT NOT NULL,
  corrected_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit.publication_history (
  id           BIGSERIAL PRIMARY KEY,
  document_id  UUID NOT NULL REFERENCES core.documents(id),
  action       TEXT NOT NULL CHECK (action IN ('published','unpublished','corrected')),
  actor        TEXT NOT NULL,
  at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Every status change is logged automatically.
CREATE TABLE audit.status_changes (
  id          BIGSERIAL PRIMARY KEY,
  document_id UUID NOT NULL,
  old_status  core.verification_status,
  new_status  core.verification_status NOT NULL,
  changed_by  TEXT,
  at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE FUNCTION audit.log_status_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'INSERT' OR NEW.verification_status IS DISTINCT FROM OLD.verification_status THEN
    INSERT INTO audit.status_changes (document_id, old_status, new_status, changed_by)
    VALUES (NEW.id, CASE WHEN TG_OP = 'UPDATE' THEN OLD.verification_status END,
            NEW.verification_status, NEW.verified_by);
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER documents_status_audit
AFTER INSERT OR UPDATE OF verification_status ON core.documents
FOR EACH ROW EXECUTE FUNCTION audit.log_status_change();

-- ---------------------------------------------------------------------------
-- Indexes
-- ---------------------------------------------------------------------------
CREATE INDEX ON core.documents (jurisdiction_code, document_type);
CREATE INDEX ON core.documents (verification_status);
CREATE INDEX ON core.documents (language_group_id);
CREATE INDEX ON legal.legislative_events (bill_id, event_date);
CREATE INDEX ON ai.predictions (document_id, task);
CREATE INDEX ON ai.document_chunks USING gin (to_tsvector('simple', text));

COMMIT;
