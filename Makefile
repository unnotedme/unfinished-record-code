PY ?= python3
COMPOSE ?= docker compose
-include .env
export

.PHONY: up down test db-migrate db-check psql ingest ingest-history ingest-pit db-load upload ingest-legisinfo ingest-curated dashboard-export ingest-regulations site site-public deploy refresh

DATA ?= .data

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

test:
	PYTHONPATH=data-engineering $(PY) -m unittest discover -s data-engineering/ssfa_ingest/tests -t data-engineering -v
	PYTHONPATH=apps/web $(PY) -m unittest discover -s apps/web/tests -t apps/web -v

# Applies only migrations not yet recorded in public.schema_migrations, then the seeds.
db-migrate:
	./database/migrate.sh

# Applies the schema to a disposable container and runs SQL assertions.
db-check:
	./database/check.sh

psql:
	$(COMPOSE) exec postgres psql -U $(POSTGRES_USER) -d $(POSTGRES_DB)

# Fetch the pilot Acts (EN + FR) from Justice Canada's XML repository.
ingest:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli justice-laws --out $(DATA)

# Also fetch every earlier copy since the repository began (2021-02-26). One GitHub API
# request per file: 60 an hour without GITHUB_TOKEN, so the pilot (24 files) fits.
ingest-history:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli justice-laws --history --out $(DATA)

# Every version of each pilot Act since 2003, from Justice Canada's point-in-time XML (FTP).
ingest-pit:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli justice-laws-pit --out $(DATA)

# Federal bills since 1994 from LEGISinfo (about 25 minutes at one request a second).
ingest-legisinfo:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli legisinfo --out $(DATA)

# Load ingested records into the local database (after make up and make db-migrate).
# Safe to repeat: files already loaded are left alone.
db-load:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli load --data $(DATA) \
	  --psql "$(COMPOSE) exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U $(POSTGRES_USER) -d $(POSTGRES_DB)"

# Copy bronze originals to the versioned S3 bucket (after make up). Safe to repeat;
# never overwrites an object.
upload:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli upload --data $(DATA)


# Records listed one by one in research/curated/records.json (files in $(DATA)/inbox are picked up).
ingest-curated:
	PYTHONPATH=data-engineering python3 -m ssfa_ingest.cli curated --out $(DATA)

# Export the dashboard's datasets from the database (then upload them to the dashboard artifact).
dashboard-export:
	PYTHONPATH=data-engineering python3 -m ssfa_ingest.cli dashboard-export


# Every consolidated federal regulation, EN and FR (about 7,800 files, an hour at the polite rate).
ingest-regulations:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli regulations --all --out $(DATA)

# The public website, built from the database into $(DATA)/site, then checked (links, languages, headings,
# no LEGISinfo). BASE=/path/ when served under a sub-path. Preview: python3 -m http.server -d $(DATA)/site.
site:
	PYTHONPATH=apps/web $(PY) -m ssfa_site --out $(DATA)/site --data $(DATA) --base $(or $(BASE),/)
	PYTHONPATH=apps/web $(PY) -m ssfa_site.check $(DATA)/site $(or $(BASE),/)

# The public build: listed by search engines, with error reports going to the site repository.
SITE_REPO ?= unnotedme/unfinished-record
site-public:
	PYTHONPATH=apps/web $(PY) -m ssfa_site --out $(DATA)/site --data $(DATA) --base /unfinished-record/ --indexable \
	  --site-url https://unnotedme.github.io/unfinished-record/ --issues-repo $(SITE_REPO)
	PYTHONPATH=apps/web $(PY) -m ssfa_site.check $(DATA)/site /unfinished-record/

# Checks the build, then publishes it (public): make deploy PUSH=1. Without PUSH it is a dry run.
deploy:
	PYTHONPATH=apps/web $(PY) -m ssfa_site.deploy --repo $(SITE_REPO) $(if $(PUSH),--push)

# The weekly refresh: fetch the current consolidated Acts and regulations from Justice Canada, reload the
# curated records, load everything new, then rebuild and check the public site in $(DATA)/site.
# It does not publish: run make deploy PUSH=1 after the project lead has looked at the build.
# Takes about an hour and a half (regulations are fetched at the polite rate). Needs make up first.
refresh:
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli justice-laws --all --out $(DATA)
	PYTHONPATH=data-engineering $(PY) -m ssfa_ingest.cli regulations --all --out $(DATA)
	$(MAKE) ingest-curated db-load site-public
