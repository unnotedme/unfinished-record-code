#!/usr/bin/env bash
# Applies migrations + seeds to a disposable pgvector container and runs check.sql.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME="ssfa-db-check-$$"
docker run -d --rm --name "$NAME" -e POSTGRES_PASSWORD=check -e POSTGRES_DB=ssfa pgvector/pgvector:pg17 >/dev/null
trap 'docker stop "$NAME" >/dev/null' EXIT
until docker exec "$NAME" pg_isready -U postgres -d ssfa -q; do sleep 1; done
sleep 1
for f in database/migrations/*.sql database/seeds/*.sql database/check.sql; do
  echo "== $f"
  docker exec -i "$NAME" psql -q -v ON_ERROR_STOP=1 -U postgres -d ssfa < "$f"
done
