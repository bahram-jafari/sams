#!/bin/sh
# Generates the migration files once so they can be committed (SDD 6.4). Uses SQLite; no server needed.
set -e
cd "$(dirname "$0")/.."
DJANGO_DEBUG=1 python manage.py makemigrations accounts audit courses assignments exams attendance grades notifications
DJANGO_DEBUG=1 python manage.py check
echo "Migrations created under apps/*/migrations/. Commit them."
