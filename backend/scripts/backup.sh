#!/bin/bash
# Daily backup (DR-BAK-001 to 003): database dump + media archive, rotation, optional off-host copy.
set -euo pipefail
DIR=${BACKUP_DIR:-/data/backups}; KEEP=${BACKUP_KEEP_DAYS:-14}; STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "$DIR"
export PGPASSWORD="${POSTGRES_PASSWORD:-}"
pg_dump -h "${POSTGRES_HOST:?}" -U "${POSTGRES_USER:-sams}" -Fc "${POSTGRES_DB:-sams}" > "$DIR/db-$STAMP.dump"
tar -czf "$DIR/media-$STAMP.tar.gz" -C "$(dirname "${MEDIA_PRIVATE_ROOT:-/data/media}")" "$(basename "${MEDIA_PRIVATE_ROOT:-/data/media}")"
chmod 600 "$DIR"/*-"$STAMP".*
ls -1t "$DIR"/db-*.dump 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f
ls -1t "$DIR"/media-*.tar.gz 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f
if [ -n "${BACKUP_OFFSITE_PATH:-}" ] && [ -d "$BACKUP_OFFSITE_PATH" ]; then cp "$DIR/db-$STAMP.dump" "$DIR/media-$STAMP.tar.gz" "$BACKUP_OFFSITE_PATH"/; fi
echo "backup $STAMP done"
