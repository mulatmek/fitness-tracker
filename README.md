# Forma — Fitness Tracker

Personal fitness tracking with FastAPI, React/TypeScript and PostgreSQL. Phase 1
has no login. It includes programs, all seven tracking modes, persistent workout
logging, history, measurements, goals, progress reports and exports.

Repository: https://github.com/mulatmek/fitness-tracker

## Develop using your existing Poker Night database

Requires Python 3.12, uv, Node.js 22+ and your local PostgreSQL server. Fitness uses
its own `fitness` schema, including `fitness.alembic_version`. Poker's
`poker_night` schema is not changed. Backend/frontend ports are **8001/5174** so
they do not conflict with poker's **8000/5173**.

If the existing poker database is stopped, start its service from this workspace:

```sh
cd /Users/mulatmekonen/Desktop/progrmming
docker compose -f poker/docker-compose.yml up -d postgres
```

Then, from the new project folder:

```sh
cd backend
uv sync --locked
export DATABASE_URL='postgresql://poker:poker@127.0.0.1:5432/poker'
uv run alembic upgrade head
uv run python -m app.modules.service
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5174**. API documentation: http://localhost:8001/docs.
Complete onboarding, then create a program or start a free workout. Set entries
persist only after a successful save. Planned/prefilled values do not count until
the set is completed. The rest timer starts manually.

The local development URI above is the example supplied in poker's README, not
a Supabase credential. For Supabase later, set the session-pooler URI on port
5432 with `sslmode=require` in a private environment variable or ignored `.env`.
The browser never receives it. Cloud credentials have not been configured.

## Independent local Docker environment

```sh
docker compose up --build
```

Open http://localhost:8001. This uses a separate PostgreSQL volume and port 5434.
The one final application image serves both the built SPA and API. The separate
Compose `migrate` task is a local setup step; production startup does not run
unreviewed migrations. Do not use `docker compose down -v` unless you intend to
delete this local fitness database.

## Checks

For the independent Compose setup, create the test database once with
`docker compose exec postgres createdb -U fitness fitness_ci_test`.

Use a **separate PostgreSQL database** named `fitness_*_test`; never point tests at
your poker or production database. The integration fixture resets only the
`fitness` schema in this explicitly selected test database.

```sh
cd backend
export TEST_DATABASE_URL='postgresql+psycopg://fitness:fitness@localhost:5434/fitness_ci_test'
uv run pytest -q
uv run ruff check app tests
uv run yapf --diff --recursive app tests migrations
uv run pylint app
uv run mypy app
uv run python generate_types.py --check
```

```sh
cd frontend
npm run lint
npm run build
npm run test:unit
npx playwright install chromium
# Point the backend started by Playwright at the migrated/seeded test DB:
export DATABASE_URL="$TEST_DATABASE_URL"
npm run test:e2e
```

Pytest integration cases skip when TEST_DATABASE_URL is absent. CI sets it and
runs the real PostgreSQL cases. Playwright uses desktop and phone viewports and
synthetic records. See [validation](docs/VALIDATION.md) for checks actually run.

## Backups and recovery

Download JSON backups and UTF-8 CSV datasets under Settings. CSV downloads guard
user text against spreadsheet formula injection. JSON includes catalog references,
programs, retained workouts, measurements, goals, archived metric contributions
and planning expectations. It cannot recover details already deleted by retention.

To restore, use a **fresh database** with migrations and seed applied. Keep the
backup outside Git. First validate the entire import transaction without saving:

```sh
cd backend
uv run python -m app.restore /private/path/fitness-backup.json
# After reviewing its dry-run counts, apply to the same fresh target:
uv run python -m app.restore /private/path/fitness-backup.json --apply
```

Recovery validates schema version, owner, references, units and actual-set fields.
It rejects a target already containing personal data, preventing duplicate imports.
It is an operator command, not a public restore endpoint.

## Retention and deployment

Detailed finalized workouts and body measurements have a rolling **90 calendar
day** retention policy. Monthly metric contributions remain indefinitely. One
PostgreSQL function aggregates and deletes expired details in the same transaction;
active/paused workouts are exceptions and are never silently discarded.

**Automatic retention is disabled.** Review backups, tests and this read-only dry
run before authorizing an actual schedule:

```sql
SELECT fitness.archive_expired(true);
```

Only after explicit owner approval, a database operator may run
`SELECT fitness.archive_expired(false);` or schedule it with pg_cron. It uses an
explicit search path, owner-row/advisory locks and restricted execute privileges.
Archive-only contributions merge with disjoint live data using sums/counts,
extrema and timestamps. No averaging of monthly averages occurs.

The editable Phase 1 tracker has no authentication. In that mode,
anyone who can reach both UI and API can read/change/export all data. Use real
data only locally or behind an approved infrastructure access boundary. Public
source code is separate from a public real-data deployment. No paid service or
cloud resource has been provisioned.

For private hosting, build the Dockerfile, configure a restricted database role
with access only to `fitness`, apply reviewed migrations with a backup, seed,
then deploy one container on an explicitly reviewed free plan. Retain the previous
image for schema-compatible rollback. Restore to a fresh DB for recovery, never
automatically overwrite production. Recheck vendor quotas before provisioning;
sharing a Supabase project also shares its storage/connection limits with poker.

See [SPEC.md](SPEC.md) and [implementation decisions](docs/IMPLEMENTATION.md).

## Read-only public demo

The demo displays four weeks of fictional strength workouts. Dates are offsets
from today in UTC. The chart and workout list use the same response. No daily
job, personal profile, retention task or backup import is needed.

1. Use an empty, isolated PostgreSQL database. Apply [demo.sql](backend/demo.sql)
   once as the database operator. This creates only the demo schema, samples and
   reader role. Do not run the personal tracker migrations or seed command here.
2. Set a password for the reader using the interactive psql command
   `\password fitness_demo_reader`. Store the reader connection URL as
   `DATABASE_URL` in server secrets. Use TLS for remote connections. Never
   configure the operator credential on the web service.
3. Set `PUBLIC_DEMO=true`. Render's automatic `RENDER` variable also forces
   demo mode. Use the root Dockerfile, Free web instance, manual deployment
   from reviewed main, and health check `/api/v1/ready`. Verify plan, payment
   settings, shared quotas and overage behavior first. Stop if $0 is uncertain.
4. Check `/api/v1/health`, readiness, and the 7/14/28 day filters (3/6/12
   sessions). Verify a PATCH to a sample set returns 403 and owner exports
   return 404. Check that the reader cannot write and anonymous database roles
   lack schema access. Repeat the read checks after restarting.
5. Suspend public access on any privacy or cost issue. Roll back only to a
   verified read-only demo image. Older personal tracker builds expose write
   routes and must never be used for public rollback.
