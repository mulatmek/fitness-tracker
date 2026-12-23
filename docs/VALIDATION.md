# Validation record

Local checks performed on 2026-12-23 using synthetic data:

| Check | Result |
|---|---|
| Python unit + PostgreSQL integration suite | 42 passed on isolated PostgreSQL |
| Fresh migrations + repeated seed | Passed; one profile, 15 built-ins |
| Alembic schema drift check | No new upgrade operations |
| Ruff, YAPF, Pylint, Mypy | Passed |
| Frontend TypeScript + Vite production build | Passed |
| ESLint | Passed |
| Vitest | 4 passed |
| npm dependency audit during install | No known vulnerabilities reported |
| OpenAPI-derived wire types | Generated and checked |
| In-app browser smoke | Onboarding, navigation, manual exercise selection, completed set save, reload persistence, partial finalization and summary |
| Locale/theme/phone layout | Hebrew RTL/dark and English LTR/light verified at 390 px; no horizontal overflow on checked screens |
| Shared local database | Fitness migrated into its own schema; poker schema unchanged |

Database tests cover every tracking mode, singleton/idempotent seeding, read-only
built-ins, duplicate request replay, stale conflicts, one resumable workout,
pause/resume, rotation completion exactly once, independent clones, workout
delete/recalculation, goals/measurements, retention cutoff/merge/idempotence,
archive/delete transaction rollback after a simulated failure, schedule-effective
dates, historical frequency targets and recovery dry-run/duplicate-import refusal.

## Remaining release gates

- Standalone Playwright could not launch Chrome inside the Mac sandbox (Mach
  bootstrap permission denied). An in-app-browser smoke check exercised the real
  application as an alternative. Desktop and phone Playwright suites are committed
  for Linux CI; a local launch failure is not reported as a passing automated run.
- Docker daemon access was unavailable to this session. The production-image
  build is included in CI. A local Docker build has not been claimed as passed.
- A later load-smoke attempt encountered an unavailable local PostgreSQL server
  and received 503s. No successful latency/capacity claim is made from that run.
  Run a representative seeded-data performance test before a hosted release.
- Automatic retention remains disabled; production dry run, backups and scheduling
  require explicit owner approval. Tests run the destructive function only in an
  isolated, explicitly named fitness test database.
- Supabase credentials, cloud role grants, hosting/access strategy and provider
  plan/quota checks are not configured or approved by this local implementation.
  No Render service or real-data public application deployment was created.

The initial Linux CI run also passed all 42 application tests. Its following
schema inspection check exposed a default-schema filtering issue specific to a
database role named fitness. A regression test and filter correction are included
in the next revision. Check the latest GitHub Actions result before releasing.
The localhost server and PostgreSQL must remain running to use the preview.
