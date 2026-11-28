#!/bin/bash
# Usage: restore.sh DB_DUMP MEDIA_ARCHIVE   (stop the backend first; restores into an empty database)
set -euo pipefail
export PGPASSWORD="${POSTGRES_PASSWORD:-}"
pg_restore -h "${POSTGRES_HOST:?}" -U "${POSTGRES_USER:-sams}" -d "${POSTGRES_DB:-sams}" --clean --if-exists "$1"
tar -xzf "$2" -C "$(dirname "${MEDIA_PRIVATE_ROOT:-/data/media}")"
echo "restore done; start the backend and check /api/v1/health/"
