# SAMS – Student Academic Management System

A web application for managing courses, assignments, examination schedules, attendance, grades, dashboards and
notifications for **administrators, teachers and students**. It implements the SAMS *Software Requirements
Specification* and *Software Design Document* (both in `docs/`).

| Layer | Technology |
|---|---|
| Frontend | React 18 (Vite), Tailwind CSS, TanStack Query, React Router, Recharts |
| Backend | Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, drf-spectacular |
| Database | PostgreSQL 16 (SQLite for quick local development) |
| Tests | Pytest + pytest-django (backend), `node --test` (frontend helpers) |
| Deployment | Docker Compose: `db`, `backend` (gunicorn), `scheduler`, `web` (nginx: SPA + `/api` proxy) |

> **Read this first – verification status.** The project was written in an environment without network access, so
> packages could not be installed. What *was* run: the pure business-rule unit tests (grade calculation, attendance
> percentage, overlap rules, password policy), the frontend helper tests, a syntax/undefined-name scan of all Python,
> and a full esbuild bundle plus a server-render smoke test of the React code. What was **not** run: Django start-up,
> migrations, the API test-suite, `vite build`, the Docker images and any browser session. Expect to fix small
> problems on first run; follow "First run" below and the checklist at the end.

## Quick start with Docker

```bash
cp .env.example .env            # then edit: secret key, passwords, first administrator
docker compose up -d --build    # http://localhost:8080
```

The first start generates and applies database migrations, loads the default grade bands and creates the first
administrator from `SAMS_ADMIN_EMAIL` / `SAMS_ADMIN_PASSWORD`. Sign in; you must change the password immediately.

**Commit the migrations** (they are generated inside the container on first start):

```bash
docker compose cp backend:/app/apps ./apps-generated     # copy out the apps/*/migrations/0001_initial.py files
# or run backend/scripts/make-migrations.sh on your machine, then commit apps/*/migrations/
```

HTTPS: put `fullchain.pem` and `privkey.pem` into `deploy/certs/`, set `COOKIE_SECURE=1`, `SECURE_SSL_REDIRECT=1`,
`FRONTEND_ORIGIN=https://your.domain`, then
`docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build` (needs Docker Compose 2.24+).

## Local development (no Docker)

```bash
# Backend (SQLite)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements/dev.txt
export DJANGO_DEBUG=1
sh scripts/make-migrations.sh          # once; creates apps/*/migrations
python manage.py migrate
python manage.py seed_defaults         # default grade bands
python manage.py seed_demo             # demo users, courses, grades (development only)
python manage.py runserver             # http://localhost:8000

# Frontend
cd ../frontend
npm install
npm run dev                            # http://localhost:5173 (proxies /api to :8000)
```

Demo sign-ins (after `seed_demo`): `admin@demo.sams`, `teacher1@demo.sams`, `student1@demo.sams`,
password `Demo-Passw0rd-2026`.

## Tests

```bash
cd backend && pytest --cov=apps                       # needs the migrations from make-migrations.sh
cd backend && python -m unittest tests.test_rules -v  # pure rules, no Django needed
cd frontend && npm test
```

API tests carry `@pytest.mark.tc('TC-…')` markers matching the SRS traceability matrix.

## What is implemented

| SRS module | Backend app | Main screens |
|---|---|---|
| Authentication and user management | `accounts`, `audit` | Sign in, forgot/reset password, forced password change, profile, Users, Audit log |
| Course management | `courses` | My courses, course page (overview, students, schedule), Admin → Courses |
| Assignment management | `assignments` | Assignments, submission with receipt, marking, release |
| Examination schedule | `exams` | Examinations, editor with conflict check, Admin → Exam conflicts |
| Attendance | `attendance` | Attendance sheet, summary and CSV, student history |
| Grades | `grades` | Grading rule, grade matrix, marks entry, release, grade bands, student grades |
| Dashboard | `dashboard` | Student (with charts and table alternatives), teacher and administrator dashboards |
| Notifications | `notifications` | Inbox, unread badge (60 s polling), announcements, deadline reminders, e-mail outbox |

Highlights: role-based access (default deny) with object-level checks, JWT access token in memory plus rotating
HttpOnly refresh cookie, login lockout, forced temporary-password change, validated file uploads, exam room/student
conflict detection, optimistic concurrency (HTTP 409 `STALE_UPDATE`), audit trail for grade and attendance changes,
grade release workflow with provisional totals, and idempotent scheduled jobs.

## Project layout

```
backend/   config/ (settings, urls)   apps/{core,accounts,audit,courses,assignments,exams,attendance,grades,notifications,dashboard}
           tests/   scripts/ (entrypoint, scheduler, backup, restore, make-migrations)
frontend/  src/{api,auth,components,hooks,lib,pages}
deploy/    nginx.http.conf, nginx.tls.conf          docs/  SAMS_SRS.docx, SAMS_SDD.docx
```

Backend layering follows the SDD: views → serializers → services (business rules, transactions, audit) → models.
Pure formulas live in `apps/core/rules.py`. API documentation: `/api/v1/schema/` (OpenAPI) and `/api/v1/docs/`
(Administrators only outside `DJANGO_DEBUG`; the Swagger page loads its assets from a CDN).

## Configuration

All settings are environment variables; see `.env.example`. Policy defaults are the SRS values marked †
(lockout 5 / 15 min, access token 15 min, refresh 7 days, idle limit 30 min, attendance edit window 7 days, upload
limit 10 MB, notification retention 180 days, reminder 24 h).

## Scheduled jobs and backups

The `scheduler` container runs `scripts/scheduler.sh`: e-mail outbox every minute, deadline reminders every five
minutes, backup at 02:00, retention cleanup at 03:00. Backups (`pg_dump` + media archive, 14 kept, optional
off-host copy) land in the `backups` volume; restore with `scripts/restore.sh DB_DUMP MEDIA_ARCHIVE`. Test a restore
once before going live.

## Differences from the SDD (and why)

1. **JavaScript instead of TypeScript** on the frontend, and a small `useForm` hook instead of react-hook-form + zod
   (code could not be type-checked or installed here). Server validation is authoritative either way.
2. One `settings.py` driven by environment variables instead of base/dev/prod modules.
3. The scheduler is a shell loop (`scheduler.sh`) instead of cron – same commands, fewer moving parts.
4. Read queries sit inside services/views instead of separate `selectors.py` files in most apps; `django-filter` is
   replaced by explicit query-parameter filtering.
5. CSV exports use `?export=csv` (DRF reserves `?format=`).
6. Added endpoint `GET /exams/{id}/student-conflicts/` for the examination editor.
7. The weights-sum-to-100 rule is enforced in the service, not as a database CHECK constraint.
8. Migrations are generated at first start / by `make-migrations.sh`, not committed (see Quick start).
9. The Notification entity has `email_status` and `email_attempts`, and Examination has `published_at` (SDD CR-01/02).
10. API rate limits use the per-process cache, so with three gunicorn workers the limit is per worker.

## Known limitations and first-run checklist

- Run `make-migrations.sh`, then `python manage.py check` and `pytest`; fix anything they report.
- Frontend component tests, accessibility audit (axe), Lighthouse, load tests (Locust) and the usability test
  from SDD Section 12 are not included/executed.
- Antivirus scanning of uploads, SSO, e-mail templates and other items in SRS Section 12 are future work.
- Review `deploy/nginx.*.conf` (Content-Security-Policy) after the first browser session; Recharts needs
  `style-src-attr 'unsafe-inline'`, which is already allowed.
