#!/usr/bin/env bash
# Applies migrations not yet recorded in public.schema_migrations, then the seeds
# (seeds are upserts, so they are safe to run every time).
#
#   ./database/migrate.sh             apply what is new
#   ./database/migrate.sh --baseline  record every migration file as applied without running it,
#                                     for a database whose schema was applied before tracking existed
#
# Talks to the Compose database by default; set SSFA_PSQL to use another psql command.
set -euo pipefail
cd "$(dirname "$0")/.."

read -r -a PSQL <<< "${SSFA_PSQL:-docker compose exec -T postgres psql -X -q -v ON_ERROR_STOP=1 -U ${POSTGRES_USER:-ssfa} -d ${POSTGRES_DB:-ssfa}}"
run() { "${PSQL[@]}" "$@"; }
query() { run -At -c "$1"; }

run -c "SET client_min_messages = warning; CREATE TABLE IF NOT EXISTS public.schema_migrations (
  filename   TEXT PRIMARY KEY,
  checksum   CHAR(64) NOT NULL,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"

recorded=$(query "SELECT count(*) FROM public.schema_migrations")
has_schema=$(query "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'documents'")

if [[ "${1:-}" == "--baseline" ]]; then
  for f in database/migrations/*.sql; do
    name=$(basename "$f"); sum=$(shasum -a 256 "$f" | cut -d' ' -f1)
    query "INSERT INTO public.schema_migrations (filename, checksum) VALUES ('$name', '$sum') ON CONFLICT (filename) DO NOTHING" >/dev/null
    echo "recorded $name as applied"
  done
  exit 0
fi

if [[ "$recorded" == "0" && "$has_schema" != "0" ]]; then
  echo "The database already has the project's schema but no record of which migrations made it." >&2
  echo "If every file in database/migrations/ is already applied, run: ./database/migrate.sh --baseline" >&2
  exit 1
fi

for f in database/migrations/*.sql; do
  name=$(basename "$f"); sum=$(shasum -a 256 "$f" | cut -d' ' -f1)
  applied=$(query "SELECT checksum FROM public.schema_migrations WHERE filename = '$name'")
  if [[ -n "$applied" ]]; then
    if [[ "$applied" != "$sum" ]]; then
      echo "$name was changed after it was applied. Add a new migration instead of editing an applied one." >&2
      exit 1
    fi
    continue
  fi
  echo "applying $name"
  run < "$f"
  query "INSERT INTO public.schema_migrations (filename, checksum) VALUES ('$name', '$sum')" >/dev/null
done

for f in database/seeds/*.sql; do
  echo "seeding $(basename "$f")"
  run < "$f" >/dev/null
done
echo "database is up to date"
