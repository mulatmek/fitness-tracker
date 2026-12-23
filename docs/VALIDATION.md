# Validation record

Local checks performed on 2026-12-23 using synthetic data:

| Check | Result |
|---|---|
| Python unit + PostgreSQL integration suite | 44 passed in Linux CI; 42 in the initial local run |
| Fresh migrations + repeated seed | Passed; one profile, 15 built-ins |
| Alembic schema drift check | Passed in Linux CI, including a role named fitness |
| Ruff, YAPF, Pylint, Mypy | Passed |
| Frontend TypeScript + Vite production build | Passed locally and in CI |
| ESLint | Passed |
| Vitest | 4 passed |
| Playwright desktop + phone | 2 passed in Linux CI, including editing a completed set |
| Production Docker image | Built and started successfully in Linux CI |
| Container restart | Acknowledged profile update persisted; SPA deep links and API/asset 404s passed |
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

- Local standalone Playwright could not launch Chrome inside the Mac sandbox
  (Mach bootstrap permission denied); the same desktop and phone suites passed
  in Linux CI. The in-app browser also exercised the real local application.
- Local Docker daemon access was blocked. The production image build, startup,
  API/static behavior and restart persistence all passed in Linux CI.
- A later load-smoke attempt encountered an unavailable local PostgreSQL server
  and received 503s. No successful latency/capacity claim is made from that run.
  Run a representative seeded-data performance test before a hosted release.
- Automatic retention remains disabled; production dry run, backups and scheduling
  require explicit owner approval. Tests run the destructive function only in an
  isolated, explicitly named fitness test database.
- Supabase credentials, cloud role grants, hosting/access strategy and provider
  plan/quota checks are not configured or approved by this local implementation.
  No Render service or real-data public application deployment was created.

The full executable application at commit `5ddc159` passed
[fitness-checks](https://github.com/mulatmek/fitness-tracker/actions/runs/51365182847).
This includes the corrected migration search path, configured development test
origin and completed-set editing regression. The local server and PostgreSQL
must both be running to use the localhost preview. Nothing was deployed to Render.
