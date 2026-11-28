#!/bin/sh
# Applies migrations, loads defaults and creates the first administrator, then starts the given command.
set -e
if [ "${AUTO_MIGRATE:-1}" = "1" ]; then
  # Migration files should be committed (see README). makemigrations is a no-op when they already exist.
  python manage.py makemigrations --noinput
  python manage.py migrate --noinput
  python manage.py seed_defaults
  if [ -n "${SAMS_ADMIN_EMAIL:-}" ] && [ -n "${SAMS_ADMIN_PASSWORD:-}" ]; then
    python manage.py createadmin || true
  fi
fi
exec "$@"
