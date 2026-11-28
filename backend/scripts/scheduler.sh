#!/bin/bash
# Runs the scheduled jobs (SDD 11): idempotent management commands in a simple loop.
cd /app || exit 1
tick=0
run() { "$@" || echo "JOB FAILED: $*"; }
while true; do
  run python manage.py send_pending_emails                              # every minute
  if [ $((tick % 5)) -eq 0 ]; then run python manage.py send_deadline_reminders; fi   # every 5 minutes
  hhmm=$(date +%H%M); today=$(date +%F)
  if [ "$hhmm" = "0200" ] && [ "$(cat /tmp/last_backup 2>/dev/null)" != "$today" ]; then
    run /app/scripts/backup.sh && echo "$today" > /tmp/last_backup
  fi
  if [ "$hhmm" = "0300" ] && [ "$(cat /tmp/last_cleanup 2>/dev/null)" != "$today" ]; then
    run python manage.py cleanup_retention && echo "$today" > /tmp/last_cleanup
  fi
  tick=$((tick + 1)); sleep 60
done
