# Fitness Tracker — Product & Technical Specification

**Version:** 1.0  
**Scope:** Phase 1 — Personal Fitness Tracker  
**Status:** Implementation specification based on approved requirements  
**Working title:** Fitness Tracker (branding can be changed later)  
**Language of specification:** English

---

## 1. Instructions for Codex

Build the application described in this document incrementally. This specification is the source of truth for Phase 1. Later phases are architectural considerations only; do not implement their features now.

Before changing code:
1. Inspect the repository, existing conventions, dependencies, and available development tools.
2. If starting from an empty repository, create the proposed monorepo structure.
3. Translate the milestones in Section 17 into a prioritized implementation checklist.
4. Implement one milestone at a time, including its migrations, tests, and documentation. Keep the project runnable between milestones.
5. Report completed work, test results, unresolved decisions, and any deviations from this specification. Do not silently introduce additional services, paid dependencies, or scope.
6. Use mock/seed data for demonstrations. Do not deploy real personal data to an unrestricted public URL. Ask the owner before provisioning cloud resources, running production migrations, enabling destructive retention, or making the application publicly available.

Engineering rules:
- Prefer straightforward, maintainable solutions over elaborate abstractions.
- Define typed, validated API contracts. Use explicit transaction boundaries and meaningful error handling; never swallow exceptions.
- Keep business logic independent of HTTP handlers and UI components.
- Do not duplicate calculations between components; the backend/database is authoritative for analytics.
- Commit dependency lockfiles, migrations, tests, and a practical README.
- Avoid extensive hard-coded values: centralize configuration and documented business defaults.
- Never commit credentials, environment files containing secrets, real user data, or exported backups.
- Do not add authentication to Phase 1. See the deployment privacy restriction in Section 3.

## 2. Product vision and roadmap

### 2.1 Objective

Create a mobile-first, responsive web application for everyday fitness tracking. The owner should be able to create training programs, log actual workouts quickly while training, and understand progress over both the most recent 90 days and longer periods using monthly summaries.

Primary priorities: simplicity, reliable persistence, usability during exercise, zero recurring hosting/database cost within plan quotas, and an architecture that can evolve without a rewrite.

### 2.2 Phases

| Phase | In scope | Status |
|---|---|---|
| 1 — Fitness | Training programs, exercise catalog, workout logging, progression suggestions, history, body measurements, goals, analytics, data retention and exports | Implement now |
| 2 — Nutrition | Nutrition plans adapted to future cut/lean-bulk goals, food and meal logging, nutrition history and analytics | Roadmap only; specify separately |
| 3 — Multi-user | Authentication, invitations, account ownership, revocable viewing/sharing permissions and separate personal data/programs for additional users | Roadmap only; target up to 10 concurrent users |

Phase 1 is a single-owner application with one internal profile. Phase 2 and Phase 3 must each receive their own requirements review before implementation.

### 2.3 Out of scope for Phase 1

- All login, signup, Google OAuth, password, account management and authenticated user-session flows.
- Multi-user UI, invitations, roles, public social features and data sharing.
- Nutrition and calorie tracking.
- Push/email reminders and scheduled workout notifications.
- Native apps, PWA installation, offline workout mode or offline-to-server synchronization.
- Personal progress photo uploads or video uploads.
- AI APIs, paid coaching services, wearable integrations, external gym equipment integrations.
- Microservices, Kubernetes, queues, Redis, separate frontend hosting, dedicated reverse proxy or paid infrastructure.

## 3. Phase 1 access model and privacy

**Approved product decision:** there is no application login or authentication in Phase 1. Navigate directly to onboarding on first use, and then to the dashboard. Supabase Auth is not required. There are no identity-provider credentials or password-based routes.

- Maintain a single server-selected internal profile UUID. The backend creates/loads this profile idempotently and determines the owner context for every request. Never accept an arbitrary user ID from the browser as the owner of a resource.
- Include ownership in all personal records (directly and/or via enforced parent relationships) from the beginning. This is a migration foundation for Phase 3, NOT a security boundary in unauthenticated Phase 1.
- Make the future owner resolver replaceable with authenticated identity resolution. Do not implement that identity resolution now.
- The browser communicates only with FastAPI; it never receives database credentials or a privileged Supabase key. Keep personal tables inaccessible to public/anonymous database API roles; use a restricted application database role, schema grants and least privilege. Do not claim that database-level permissions authenticate anonymous web visitors.

**Critical limitation and release gate:** without a login or a trusted network/access boundary, every visitor to a public application URL can potentially read, modify, delete or export the owner's data. HTTPS, UUIDs, robots.txt, hidden URLs, rate limiting and CORS do not make it private. The hosted unauthenticated app may be used with synthetic/demo data only by default. Real personal data should be used locally on a trusted device, or behind a separately approved infrastructure-level access restriction protecting BOTH UI and API (including direct origin access). That infrastructure approach may require external authentication, additional configuration or different hosting. Do not silently add it or claim that it is part of the approved free stack. An unrestricted real-data deployment requires the owner's explicit informed decision; do not deploy it automatically.

Apply normal secure coding protections regardless of access model: HTTPS remotely, same-origin API requests, strict payload validation, parameterized SQL, sanitized input/display, safe CSV exports, sensible input/rate limits, secrets management, and no sensitive payloads or credentials in logs. These reduce abuse, not the anonymous-access risk.

## 4. Technical architecture

### 4.1 Preferred stack

| Area | Technology |
|---|---|
| Language (backend) | Python, maintained stable version; pin project version |
| REST backend | FastAPI + Pydantic |
| Database | Supabase-hosted PostgreSQL (free plan target) |
| Database access | SQLAlchemy 2.x with a PostgreSQL driver, preferably psycopg |
| Schema migrations | Alembic |
| Frontend | React + TypeScript + Vite (SPA) |
| UI | Tailwind CSS + shadcn/ui |
| Routing | React Router |
| Server state | TanStack Query |
| Local UI state | React state/context where appropriate; no Redux initially |
| Charts | Recharts |
| Localization | react-i18next; English and Hebrew |
| Packaging | Multi-stage Docker build, one final runtime container |
| Local development | Docker Compose with local PostgreSQL |
| Hosting | One Render Free Web Service for both UI and API |
| Retention | Supabase Cron / PostgreSQL pg_cron invoking a database routine |
| CI/CD | GitHub + GitHub Actions |
| Tests | Pytest, HTTPX, Vitest, Playwright, actual PostgreSQL integration tests |
| Code quality | Ruff, Mypy, ESLint, TypeScript type checking |

Select compatible, maintained versions at implementation time; pin dependencies and commit lockfiles. Prefer ordinary synchronous SQLAlchemy sessions and FastAPI sync handlers for simplicity, or use a consistent async stack if required. Do not mix blocking database operations into async handlers.

### 4.2 Deployment topology

```text
 Mobile browser / Desktop browser
              |
             HTTPS
              |
  +----------------------------------------+
  | Render: ONE web service / container     |
  |                                         |
  | FastAPI + Uvicorn                       |
  |   /api/v1/* -> JSON REST API            |
  |   /assets/* -> built React static files |
  |   /*        -> React SPA fallback       |
  +-------------------+---------------------+
                      | TLS PostgreSQL connection
                      v
  +-----------------------------------------+
  | Supabase PostgreSQL                      |
  |   persistent application tables          |
  |   SQL retention / aggregation functions  |
  |   pg_cron daily schedule                 |
  +-----------------------------------------+
```

The React application is compiled at build time and served by FastAPI in the same container. Frontend and backend remain separate source directories, not separate hosts. Use one repository, one build/deployment pipeline, one app service and one public origin. No Node.js production web server or reverse proxy is necessary. Use a relative API base URL (/api/v1). Register API, health and static routes before an SPA fallback; never return index.html for an unknown API route or missing asset. In local development, Vite proxies API requests to FastAPI.

Use the Render-assigned port and bind to 0.0.0.0. Keep the server filesystem disposable: all durable user data belongs in PostgreSQL. Bundled exercise assets are immutable application files. Avoid external always-on keepalive requests, paid cron services, paid disks or cross-service dependencies.

### 4.3 Backend architecture

Modular monolith:
- API/router: HTTP parsing, response serialization and dependency injection.
- Service: use cases, business rules, ownership, transaction orchestration and domain errors.
- Repository: narrowly scoped database access, filters and joins; do not create needless generic repository abstractions.
- ORM/schema: database models separated from request/response models.
- Core: configuration, database lifecycle, owner context, errors and logging.

Prefer versioned API contracts and modules such as users/profile, exercises, programs, workouts, analytics, measurements, goals, exports, retention.

### 4.4 Repository layout

```text
fitness-tracker/
├── SPEC.md
├── README.md
├── AGENTS.md                   # concise repository collaboration rules
├── .env.example
├── .gitignore
├── Dockerfile                  # Node build stage + Python runtime stage
├── compose.yml
├── render.yaml                 # optional free-service blueprint, verify support
├── .github/workflows/ci.yml
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── owner.py
│   │   │   └── errors.py
│   │   ├── modules/
│   │   │   ├── profiles/
│   │   │   ├── exercises/
│   │   │   ├── programs/
│   │   │   ├── workouts/
│   │   │   ├── analytics/
│   │   │   ├── measurements/
│   │   │   ├── goals/
│   │   │   ├── exports/
│   │   │   └── retention/
│   │   └── common/
│   └── tests/{unit,integration}/
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── app/
│   │   ├── features/
│   │   │   ├── onboarding/
│   │   │   ├── dashboard/
│   │   │   ├── exercises/
│   │   │   ├── programs/
│   │   │   ├── workouts/
│   │   │   ├── analytics/
│   │   │   ├── measurements/
│   │   │   ├── goals/
│   │   │   └── settings/
│   │   ├── components/
│   │   ├── api/
│   │   ├── hooks/
│   │   ├── types/
│   │   ├── utils/
│   │   └── i18n/{en,he}.json
│   └── tests/
├── e2e/
└── docs/                       # implementation decisions / runbooks as needed
```

Create smaller files inside each feature as appropriate (router.py, service.py, repository.py, models.py, schemas.py, tests; UI components/hooks/API). This layout is a starting point, not a reason to create empty layers.

## 5. UI and user journeys

### 5.1 UX requirements

- Mobile-first responsive web app; optimize for phone use in the gym (320–430 px widths, portrait); also support tablets and desktops.
- No horizontal scrolling on primary screens. Use sufficiently large touch targets (~44 px), clear inputs, numeric keyboards for numbers, accessible labels, focus states and keyboard navigation.
- Modern, minimal fitness-oriented visual design. Provide both dark/light modes with persistent user preferences and sensible defaults.
- Fully translated English and Hebrew UI. Set document direction to RTL or LTR based on locale; support bilingual exercise names and mixed-direction numbers/units. User-created text stays as entered.
- Use metric units only: kg, km, cm, seconds/minutes, percentage. Make units explicit; do not mix weights and distance scales.
- Use predictable navigation, accessible dialogs, meaningful loading/empty/error/success states, and confirmations for destructive actions. Do not use color alone to indicate completion.
- Do not block loading indefinitely during cold starts. Show an appropriate loading/retry state. Show connection errors and unsaved changes honestly.

### 5.2 Main screens

| Screen | Required content/actions |
|---|---|
| Onboarding | Display name, timezone, language/theme, optional starting body measurements, personal fitness goals, first program creation or skip; never ask for credentials |
| Dashboard / Home | Today's planned or next rotational workout, Resume/Start Workout, weekly activity, training frequency, duration/volume, latest recorded metrics, personal records, goal progress and compact chart |
| Programs | List active/archived programs; create, rename, edit, clone, archive, activate; weekly schedule or ordered rotation; create/save free-workout template |
| Program editor | Configure days/rotation order, exercises, target sets, rep/time/distance ranges, optional target load/rest, set types, notes |
| Exercise library | Search and filter by muscle, equipment, tracking type; exercise detail, image/video link/instructions; create/edit/archive personal exercises |
| Active workout | Session timer; editable exercises and sets; previous actual performance, prefilled values, optional progression suggestion, save indicators, manual rest timer, finish/pause/partial actions |
| Workout summary | Elapsed active time, completed exercises/sets, relevant volume, personal records and comparison against a prior comparable workout; mark incomplete when applicable |
| History | Calendar/list with session status and date filters; detailed view of retained sessions; edit/delete within retention window; older months link to summary only |
| Analytics / Progress | Exercise selector, metric selector, time intervals, comparison periods, PRs, muscle distribution, adherence, monthly history, body charts |
| Measurements | Add/edit/delete measurement entries; show history, graphs and latest values |
| Goals | Create/update/archive targets; show current progress, baseline, target, optional deadline and completion status |
| Settings | Profile, timezone, language/theme, data-retention explanation, CSV downloads, JSON backup download, data protection notice if using hosted unauthenticated mode |

Suggested phone navigation: Home, Workouts/Programs, Progress, History, Settings; link exercises, measurements and goals contextually. Use desktop navigation where useful. No login screen and no account-related navigation.

### 5.3 Primary workflow

1. Open website; complete or resume onboarding on first visit.
2. Choose a weekly or rotational workout, or start a free workout.
3. Confirm prefilled data; record actual sets one by one.
4. Optionally start a manual rest timer after a set.
5. Modify exercises/sets during the session without modifying the program.
6. Finish or save as partial; review summary and progress.
7. Later review history, edit an eligible session, and see updated analytics.

## 6. Exercise catalog

### 6.1 Catalog management

Provide a bundled seed catalog of common exercises across all supported modes, plus user-created exercises. The seed process must be deterministic/idempotent. Each exercise has a stable ID even when renamed. Search case-insensitively; include English/Hebrew names where provided. Support filters and favorites only if simple (favorites are optional).

Exercise fields:
- Name (required); optional localized display names and aliases.
- Primary muscle group and zero or more secondary muscle groups.
- Equipment type (e.g., barbell, dumbbell, machine, cable, bodyweight, resistance band, none).
- Tracking mode.
- Optional illustration, safe external video URL, execution instructions and personal notes.
- Owned by the internal profile or shared built-in catalog; archive flag.
- Optional configurable progression increment.

Use licensed/original/bundled illustrations or links where rights are clear; never scrape proprietary exercise descriptions, photos or videos. Allow a neutral placeholder. Store lightweight image references rather than personal uploads or large database blobs. Video links open externally, not through a backend URL-fetching proxy. Validate URLs and permit only safe schemes (HTTPS preferred).

Do not hard-delete exercises referenced by programs/history/summary; archive them instead. Historical exercise information must remain interpretable. Built-in records are read-only; use personal overrides/notes or clone to customize.

### 6.2 Tracking modes

| Mode | Example | Primary actual fields | Default progress metrics |
|---|---|---|---|
| WEIGHT_REPS | Bench press | external_load_kg, reps | load, reps, volume, eligible estimated 1RM |
| BODYWEIGHT_REPS | Pull-up, push-up | reps | reps; volume in repetitions, not invented kg |
| ADDED_WEIGHT_REPS | Weighted pull-up | added_load_kg, reps | added load, reps, added-load volume |
| ASSISTED_REPS | Assisted pull-up | assistance_kg, reps | lower assistance at comparable repetitions; reps |
| TIMED | Plank | duration_sec | duration |
| DISTANCE_TIME | Running, cycling | distance_km, duration_sec | distance, time at comparable distance, pace or speed |
| MOBILITY | Stretching | duration_sec and/or reps | time and/or repetitions |

All applicable sets may also record optional rest_sec, RPE (1–10), RIR (non-negative integer), notes and set type. Display only relevant fields. Support representing sets of timed/cardio/mobility exercises, including one-set sessions. Optional bodyweight at session time may be recorded for context; never infer an effective bodyweight load or combine incompatible metrics without a defined convention.

Use explicit tracking mode instead of exercise-name parsing. Validate required fields server-side; reject negative, non-finite or nonsensical numeric data. Reps are integers, weights/distances may be decimal; seconds are integers. Use configurable bounds where useful, and allow 0 kg when meaningful. Actual completed values are distinct from unconfirmed suggestions/plans. Store decimal values consistently (PostgreSQL NUMERIC, documented JSON numeric conventions).

## 7. Training programs

### 7.1 Supported variations

1. **Weekly:** assign workout templates to days of the week. Support rest days, repeat templates, multiple workouts on one day if needed, and manual deviations. Use the profile timezone for calendar boundaries.
2. **Rotational:** ordered templates A/B/C or arbitrary length/names. The next workout follows the persisted rotation cursor regardless of weekday. By default advance only on completed planned rotation session, not drafts or free workouts. A partial completion may advance only via an explicit user action. Finishing a retried request must not advance twice.
3. **Free workout:** start without a template; add/reorder/remove exercises and sets as desired. Allow saving the resulting structure as a reusable template, not its historical facts.

Allow multiple stored programs, one active program per profile by default. Switching active programs does not delete or alter history. Support creation, edit, duplication, archive, and activation. Cloning creates independent template IDs/children and does not duplicate historical sessions. Program archive keeps past reference data.

### 7.2 Template details

A program contains named ordered workout templates with optional weekly assignments or rotation position. A template contains ordered exercises and ordered planned sets. Each planned set includes type, applicable target weights, reps or rep range, duration or distance targets, optional rest target, and notes. User can set per-exercise progression increments. Support superset grouping, drop-stage linkage and explicit set order.

Starting a workout snapshots the selected template's ordered exercise and planned-set details, relevant tracking mode and label. This ensures future template edits do not change history. References to the source program/template are retained where possible for comparison and reporting.

### 7.3 Plan adherence

Record planned obligations separately from session edits so changes to current plans do not rewrite past adherence. For weekly programs, count scheduled workouts due within the interval and those fulfilled (link a completed session to its matching planned slot, at most once). Exclude future/rest days. Rotation and free workouts have no inherent calendar denominator; show N/A unless a weekly frequency target is explicitly configured for that plan, then compare qualifying completed workouts to the target. Record date-effective targets/schedules; cap percentage at 100% and separately display extra workouts. Aggregate numerator/denominator rather than averaging percentages.

## 8. Workout engine

### 8.1 Lifecycle and resume

States: ACTIVE, PAUSED, COMPLETED, PARTIAL. The owner can discard/delete a session via confirmation. Allow at most one resumable ACTIVE/PAUSED workout per owner (enforce in the database); when starting another, prompt to resume, finish partial or discard the existing one.

- Start: select planned template or free session. Set started_at, create stable session/exercise/set IDs, snapshot planned targets, and prefill editable actual fields from the last comparable completed performance per set position. Use template targets if no comparable prior session exists. Show previous values separately and the date/source. Prefilled values are NOT completed until the user explicitly marks the set completed.
- Active: allow adding, removing, replacing or reordering exercises and sets; adjusting tracking data; adding notes; viewing relevant instructions and previous performance. This does not modify the original template. An explicit separate action is required to update a template.
- Pause/resume: persist status and active time accounting. Closing/reopening the browser restores the server's saved state. Closing a tab does not automatically pause; user can explicitly pause. Track accumulated active duration via UTC timestamps so refreshing does not reset it. Handle timestamps in the backend; browser timers are display aids.
- Finish: allow completing performed work even if planned sets are incomplete, with a clear prompt to finish as partial where applicable. Exclude planned-but-unperformed sets from performance metrics. Confirm completion and show summary. A partial workout can be finalized as PARTIAL; an unfinished resumable workout is PAUSED. Only ACTIVE/PAUSED workouts can resume.
- Every successful mutation returns the latest state/version. A completed or partial session remains editable/deletable within the 90-day detailed window. Show confirmation; recalculate affected analytics/records/goals. Do not implicitly advance rotation again when history is edited.

### 8.2 Reliable per-set saving

Persist changes to PostgreSQL during the session, not just at finish. When the user confirms/completes a set, immediately save its actual values and completion state atomically. Save meaningful session/exercise edits as well. Display saving/saved/failed status. Show explicit retry; a failed network request must never be presented as saved.

Use stable client-generated UUIDs (where appropriate) or idempotency keys for repeated creates; use resource IDs and version fields for updates. Retrying a request after timeout must not create duplicate sets, duplicate sessions or duplicate finish actions. Detect stale concurrent writes with a conflict response; reload and resolve rather than silently overwriting. Store a short-lived operation/idempotency record if needed; expire it separately.

Use component state for pending input only; no offline mode. A reload recovers committed DB state, not necessarily unacknowledged input. Warn about pending unsaved edits on deliberate navigation if possible. Keep failed drafts visible while the page remains open. API/network errors are recoverable and do not destroy saved work.

### 8.3 Set types and rest timer

Support NORMAL, WARMUP, DROP, FAILURE; represent SUPERSET as a grouping relation across session exercises/sets, so a normal/failure/drop set can also be part of a superset. Drop sets contain multiple ordered stages with their own actual loads/reps, linked by a group identifier. Supersets group exercises and preserve real set order. Do not double count groups and constituent sets. Use a consistent definition of a counted set: each completed work stage counts once; separately expose group counts if useful. Warmups may be logged and shown but default strength progression/PR metrics exclude them; label volume inclusion consistently.

Manual rest timer only:
- Start, pause/reset, skip, and adjust duration manually.
- Show suggested rest duration per exercise/template when configured.
- Do NOT start automatically when a set is completed.
- Compute elapsed/remaining time from timestamps; optional timer persistence in session state so a refresh can recover it. No notification permission or background reminder required.

### 8.4 Progressive overload recommendations

Use deterministic rules, no paid AI or automatic changes. User approval is required before applying a suggestion to a workout; it never automatically edits the original program.

For external-load repetition-based exercises, when a target rep range exists and all comparable planned working sets at the same load reached the upper rep target in the most recent completed comparable session, suggest one configured small increment. If the rep range was met but the upper target was not achieved across sets, suggest maintaining the load. If repeatedly below minimum or effort data suggests the target is inappropriate, offer a review/maintain/lower-load suggestion rather than imposing a change. Use optional RPE/RIR as context (e.g., avoid escalating when very difficult); missing effort data must not be fabricated. Exclude warmup/drop/failure and incomplete sessions from simple automatic increase evaluation. For bodyweight, timed, running, mobility and assisted modes, show metric trends and only suggest tracking-mode-appropriate changes with a configured rule; otherwise return no recommendation. No health or safety guarantees.

The response includes recommended action, previous values, proposed values if applicable, reason, and algorithm version. Allow accept/dismiss. The suggested values are targets/prefill, not confirmed results.

## 9. Dashboard, analytics, measurements and goals

### 9.1 Analytics requirements

Detailed charts: 7, 30, 60 and 90 days, exercise selection, date/metric filters and selectable period comparison. Historical monthly graphs cover all retained summaries. Show when a period only has aggregate data and when samples are missing. Do not interpolate fictitious values or call an estimate an actual measurement.

| Metric | Definition |
|---|---|
| Training frequency | Count completed and finalized partial sessions; show status breakdown; exclude active/paused from completed count |
| Workout time | Sum persisted active duration for finalized sessions |
| Strength progress | Highest comparable working-set load, plus rep trend; for assistance show lower is better at comparable reps |
| Volume | Sum completed eligible set load × reps, grouped by exercise and tracking mode; external and added load explicitly identified; never aggregate assisted/bodyweight reps or cardio into kg volume |
| Repetition progress | Completed work-set repetitions (best comparable set and total as separate selectable metrics) |
| Time-based progress | Recorded duration, interpreted by exercise (e.g. longer plank vs faster fixed-distance run) |
| Distance/cardio | Distance, duration, pace (min/km) and/or speed only if duration and distance are positive; compare speed/time at like distances |
| PRs | Best eligible recorded value for defined metric/exercise, with its date, units and context; show new records in workout summary |
| Estimated 1RM | Epley estimate, load × (1 + reps/30), for valid weighted work sets with 2–10 reps; for 1 rep use actual load; never apply to assisted/bodyweight/cardio; label estimated, not an actual max |
| Weekly/monthly total | Calendar period in profile/reporting timezone; count and sum using metric-specific units |
| Muscle-group distribution | Completed work-set count attributed to primary muscle group (avoid double-counting secondary groups); allow a labeled secondary view if desired |
| Adherence | Section 7.3 definitions, with historical schedule snapshots and completed/expected counts |

Use finalized sessions for progress charts, records and adherence; optionally show live session totals separately. Exclude unperformed sets and normally exclude warmups from default working-set analytics. Include partial finalized sessions for actual performance/volume while labeling them; do not treat partial sessions as complete plan adherence. Show best load at known repetitions and use meaningful comparable filters. Recompute affected records when raw entries are edited/deleted; preserve records represented by archived contributions.

Display recent-vs-previous comparable workout summary: match exercise ID/tracking mode, compatible measured values and comparable work sets. If no prior data exists, clearly indicate it.

### 9.2 Body measurements

Record timestamp/date, optional kg weight, manually entered body-fat percentage, waist/chest/left-right arm/left-right leg circumference (cm), and optional notes. Use a clear convention for which measurement location is tracked; do not estimate body fat automatically. Each entry needs at least one valid numeric measurement. Multiple entries on a date are allowed; charts use a documented day-level aggregation or points. Provide create/edit/delete while detailed data exists, latest measured value, graphs and monthly first/last/average per field. No progress images in Phase 1.

### 9.3 Personal goals

Allow goals for lift load, repetitions, duration, distance/pace, workout frequency, and body metrics as user-selected numerical targets. Store metric, exercise (if applicable), direction (increase/decrease), starting baseline, target/unit, start date, optional target date and state (active/achieved/archived). Show current observed metric and progress; use baseline-relative progress when meaningful, guard zero denominators, clamp visual progress between 0 and 100%, and retain actual value. Lower-is-better goals compare accordingly. Goals use observed data, not invented estimates, and do not provide diet or medical prescriptions. Allow edit/archive. Re-evaluate on relevant edits; preserve historical achieved status with an explicit achievement date and distinguish it from current performance.

## 10. PostgreSQL data model

Use UUID primary keys for domain objects (stable across environments), foreign keys, NOT NULL where appropriate, CHECK constraints for enum/range/ordering invariants, unique constraints and indexes for query/retention paths. Use UTC timestamptz timestamps; keep a persisted local occurrence date/timezone snapshot for reporting history. Store precise metric values using NUMERIC or integer base units. Use JSONB only for limited flexible snapshots/metadata, not as a replacement for relational modeling.

Logical schema (key fields; migrations establish exact constraints/defaults):

| Table | Main fields / relationships |
|---|---|
| user_profiles | id, display_name, language, theme, timezone, onboarding_completed, created_at, updated_at; singleton in Phase 1 |
| muscle_groups | id, stable_key, label_en, label_he |
| exercises | id, owner_id nullable for built-ins, names, primary_muscle_id, equipment_type, tracking_mode, illustration_ref, video_url, instructions, notes, progression_increment_kg, archived_at |
| exercise_secondary_muscles | exercise_id, muscle_group_id (unique pair) |
| training_programs | id, owner_id, name, mode WEEKLY/ROTATION, rotation_cursor, active, archived_at, version, effective timestamps |
| program_workouts | id, program_id, name, position, notes |
| weekly_assignments | id, program_id, template_id, weekday, position |
| template_exercises | id, template_id, exercise_id, position, rest_sec, notes, tracking configuration, group identifier |
| template_sets | id, template_exercise_id, position, set_type, targets/ranges with relevant fields, group links |
| plan_slots | id, owner_id, program/template reference, due_date, local timezone, status, matching_session_id; immutable historical expectation except legitimate corrections; rotation target history if configured |
| workout_sessions | id, owner_id, source_program_id nullable, source_template_id nullable, workout_name_snapshot, state, started_at, activity_date, timezone_snapshot, finished_at, active_duration_sec, pause/resume bookkeeping, notes, version |
| session_exercises | id, session_id, exercise_id, name/tracking/muscle snapshots, position, group_id, notes, optional template source |
| workout_sets | id, session_exercise_id, position, set_type, group_id/drop_stage, completed, completed_at, external_load_kg, added_load_kg, assistance_kg, reps, duration_sec, distance_km, rest_sec, rpe, rir, notes, planned_targets snapshot, version |
| body_measurements | id, owner_id, measured_at, activity_date, timezone_snapshot, weight_kg, body_fat_pct, circumference fields, notes, version |
| personal_goals | id, owner_id, exercise_id nullable, metric, direction, baseline_value, target_value, unit, start_date, target_date nullable, state, achieved_at |
| personal_records | owner_id, exercise_id, metric_key, comparison_scope, best_value, unit, occurred_at, source/provenance metadata; unique per record scope |
| monthly_summaries | owner_id, month_start, completed_sessions, partial_sessions, duration_totals, adherence counts, metric-specific totals; unique per owner/month |
| monthly_exercise_summaries | owner_id, month_start, exercise_id, tracking_mode, metric_key, metric_scope, count, sum, min/max, timestamped first/last/PR context; unique per grouping |
| monthly_body_summaries | owner_id, month_start, measurement_key, count, sum, min/max, first/last values and timestamps; unique per grouping |
| retention_runs | run_id, cutoff, started_at, finished_at, counts, status (keep compact/bounded) |

Implement summary rows as archived contributions or clearly separated archived/live data, per Section 11. Add normalized tables or constraints for needed grouping (muscle counts, calendar/target snapshots) when implementation requires them. An exercise summary's tracking mode and comparison scope must keep unlike values separate. Explicitly document any schema refinement.

Key integrity requirements:
- Index workout_sessions(owner_id, activity_date), workout_sessions(owner_id, state), exercises(owner_id, archived_at), measurements(owner_id, activity_date), child foreign keys, program/order columns and monthly summary keys.
- Unique active program per owner; unique resumable workout per owner; unique set position per session exercise (use a safe transaction for reorder); unique planned matched slot.
- Child mutations verify ownership through parent records. Use foreign keys/transactional deletion for detailed children; program/exercise retirement does not delete workout history.
- Avoid cascading deletion of long-term summaries/records when raw session IDs disappear. Retain source date, exercise/metric context and value without depending on deleted raw rows.
- Use optimistic versions and atomic state transitions. Check affected row counts.
- Version migrations and seed data. Local+CI use PostgreSQL, not SQLite, to catch database-specific behavior and constraints.

## 11. Data retention, aggregation and backup

### 11.1 Retention policy (mandatory)

| Data | Retention |
|---|---|
| Detailed finalized workout sessions, session exercises, sets, notes and plan fulfillment detail | Most recent rolling 90 calendar days |
| Detailed body measurements | Most recent rolling 90 calendar days |
| Monthly training/exercise/body summaries and archived adherence contributions | Indefinitely |
| Valid personal records and goals | Indefinitely |
| Profiles, settings, catalog and programs | Indefinitely (archive rather than delete references) |
| Operational logs, idempotency entries, cron-run records | Short, bounded configurable retention |
| Phase 2 detailed nutrition data (future) | Proposed same 90-day pattern; specify metrics separately |

The system never wipes the entire database every three months. It continuously retains the latest 90 calendar days of details, and long-term monthly statistics remain available indefinitely. Use a consistent cutoff: if local today is D, retain local dates D through D−89 inclusive; archive finalized detailed rows with activity_date < D−89. This is a precise engineering default for the approved 90-day rule. Keep reporting month based on the stored local activity date at entry, independent of later timezone preference changes.

Open ACTIVE/PAUSED sessions must not be silently deleted. At age >90 days, flag for resolution and allow the owner to finalize as partial or discard; optionally cap the number of such exceptions (one resumable session). No backdated creation/edit outside the retained window in Phase 1. Clearly label exceptions, archived dates and read-only historical summaries.

### 11.2 Correct monthly aggregation

A rolling 90-day cutoff can expire half of a calendar month. Avoid recomputing an old month's summary from just remaining raw records (this loses expired contributions), and avoid adding the full raw month repeatedly (this double counts).

Recommended implementation: monthly archive-only aggregates + a live aggregation over retained rows. Query-time monthly total merges the two disjoint contributions. A full archived month needs only archived aggregates. For each metric store sufficient statistical state: counts, sums, valid minima/maxima, timestamped first/last values, PR comparison context and adherence numerator/denominator. Merge via counts/sums, min/max and timestamp comparison; weighted averages use total sum / total count. Never average averages. Keep all relevant valid comparison scopes rather than mixing loads, durations, and reps.

Archive-and-delete algorithm:
1. Schedule one daily PostgreSQL function via Supabase Cron (pg_cron). The Render app may be asleep; no separate worker is required. Use a bounded transaction/batch and a lock preventing overlapping archival runs.
2. Identify and lock expired finalized sessions, their set rows, corresponding obsolete plan slots and measurement rows, respecting concurrent edits and resource lifecycle.
3. Compute disjoint aggregate contributions from EXACTLY those selected rows; validate counts and required keys/values. Accumulate into the owner/month/metric archive tables using atomic upserts and stable scopes. Update archived PR candidates and any durable goal achievement state.
4. Delete only the contributing eligible detail rows and dependencies inside the SAME database transaction (or safe per-batch transactions). Treat an empty eligible batch as success; never depend on an app filesystem flag.
5. Commit only after all writes and validations succeed. Any failure rolls back both contribution updates and deletions. Record success/error counts and monitor cron execution. Re-running after commit finds no deleted source rows, making retries idempotent. A failed batch can be retried entirely.
6. Retained session edits/deletes change live aggregation and eligible records; archived summaries remain unaffected unless a supported administrative correction is explicitly designed later. PR queries combine archived best candidates and current detail.

Implement aggregation semantics once: shared SQL functions/views or well-tested repository queries that match archival calculations. Include a manual dry-run showing cutoff, eligible counts, affected months and expected summary changes; keep destructive job disabled until migration and retention tests pass and owner approves. Document how to enable/inspect/run the job and how to catch up after a paused database. Database functions must use explicit search paths, least privilege and controlled execute grants.

Detailed metrics and plan slots should be exported before retirement if wanted. Old fine-grained history cannot be reconstructed from monthly summaries. Explain this in UI. Archived summaries are not a substitute for a backup. PostgreSQL may reuse freed space internally rather than immediately shrinking the physical database; monitor actual usage. Avoid unnecessary VACUUM FULL or table rewrites.

### 11.3 Export and data recovery

- CSV exports: separate UTF-8 datasets for workouts/sets, measurements, monthly summaries, records and goals; optional program/catalog exports. Include stable IDs, dates, units, status, and a calendar range filter where relevant. Prevent spreadsheet formula injection for user-entered text. A ZIP of CSVs may be convenient, but single dataset downloads are sufficient.
- JSON backup: downloadable versioned JSON containing all currently available owner data: profile/preferences, custom exercise details, templates/programs, retained raw records, archived contributions, records, goals and an export/schema version and UTC timestamp. Include built-in references and needed metadata. It cannot include raw data already removed by retention. Generate a consistent database snapshot; do not write durable backup files to the app host.
- Document a tested local/admin recovery process for supported backup schema versions, validating ownership, references, units, planned vs performed data, and avoiding duplicate imports. A self-service destructive restore UI is not required. Use a fresh database or explicit reviewed procedure, with a dry-run/validation step. Do not auto-restore a backup over live data.
- Encourage owner to download backups regularly and before migration/retention activation. Free-tier vendor automatic backups/PITR are not assumed; never describe manual exports as managed database backups.

## 12. REST API contract

Base path: /api/v1. Use JSON for normal requests. POST create returns 201, GET/PATCH returns 200, DELETE returns 204. Use 400 for invalid domain operations, 404 for missing resources, 409 for conflicts/stale versions, 422 for schema validation, 503 for unavailable infrastructure. Keep stable, structured errors (code, message, optional field/details and request_id); no stack traces. Define request/response models and OpenAPI docs. All personal endpoints resolve the server-selected internal owner context.

| Method | Path relative to /api/v1 | Purpose |
|---|---|---|
| GET/PATCH | /profile | Read/update profile and preferences |
| POST | /onboarding/complete | Complete validated onboarding |
| GET/POST | /exercises | List/search/filter; create custom exercise |
| GET/PATCH/DELETE | /exercises/{exercise_id} | Detail/update/archive custom catalog entry |
| GET/POST | /programs | List/create programs with nested template payload |
| GET/PATCH/DELETE | /programs/{program_id} | Detail/update/archive program |
| POST | /programs/{program_id}/clone | Clone program |
| POST | /programs/{program_id}/activate | Activate selected program |
| GET | /programs/next-workout | Today's/next scheduled workout |
| POST | /workouts | Create planned or free session |
| GET | /workouts/active | Current resumable session, or null |
| GET | /workouts/history | Paginated detailed history |
| GET/PATCH/DELETE | /workouts/{session_id} | Read/update eligible history or discard/delete |
| POST | /workouts/{session_id}/exercises | Add actual session exercise |
| PATCH/DELETE | /workouts/{session_id}/exercises/{session_exercise_id} | Edit/reorder/replace/remove |
| POST | /workouts/{session_id}/exercises/{session_exercise_id}/sets | Create or upsert a stable-id set |
| PATCH/DELETE | /workouts/{session_id}/sets/{set_id} | Edit/reorder/complete/remove set |
| POST | /workouts/{session_id}/pause | Persist pause |
| POST | /workouts/{session_id}/resume | Resume saved workout |
| POST | /workouts/{session_id}/finish | Finalize COMPLETED or PARTIAL idempotently |
| GET | /workouts/{session_id}/summary | Workout totals and previous comparison |
| GET | /workouts/{session_id}/recommendations | Explain non-binding progression suggestions |
| POST | /workouts/{session_id}/save-template | Save free session structure as template |
| GET | /analytics/dashboard | Summary cards and next-workout data |
| GET | /analytics/progress | Exercise/metric/date filtered data |
| GET | /analytics/monthly | Long-term monthly aggregates |
| GET | /analytics/records | Valid personal records |
| GET | /analytics/adherence | Planned vs completed, period filtered |
| GET | /analytics/muscles | Distribution by primary muscle group |
| GET/POST | /measurements | List/add body measurements |
| PATCH/DELETE | /measurements/{measurement_id} | Edit/delete retained measurement |
| GET/POST | /goals | List/create goals |
| PATCH/DELETE | /goals/{goal_id} | Update/archive goal |
| GET | /exports/csv?dataset=workouts | Download selected dataset |
| GET | /exports/json | Download complete retained backup |
| GET | /health | Liveness without exposing sensitive details |
| GET | /ready | Database connectivity/readiness (not a frequent keepalive) |

The exact route shapes may be refined consistently before implementation; update OpenAPI, frontend API client and documentation together. Let the backend return timestamps in ISO 8601 with timezone. Lists use bounded pagination (default 25, max 100), stable ordering, filters and consistent response envelopes; analytics use bounded date ranges or paginated months.

### Example: start workout
`POST /api/v1/workouts`

```json
{
  "client_request_id": "05b7df85-5942-4b9c-bf28-69b63c319857",
  "mode": "TEMPLATE",
  "template_id": "bff17f18-88c1-45e6-9d43-8f28d8546db0"
}
```
Return session ID, state, version, started_at, snapshotted exercises/sets, previous performance, and optional suggestions. FREE mode has no template_id. Duplicate client_request_id returns the original outcome, not a new session.

### Example: save completed set
`PATCH /api/v1/workouts/{session_id}/sets/{set_id}`

```json
{
  "expected_version": 2,
  "completed": true,
  "external_load_kg": 62.5,
  "reps": 10,
  "rpe": 8,
  "rest_sec": 90,
  "notes": ""
}
```
Return validated actual fields, completed_at, version and updated saving state. All nested resources are checked against the session and profile. Persist in a transaction. Repeating an identical accepted operation has no additional effect; stale incompatible changes return 409.

### Example: finish and chart query
`POST /api/v1/workouts/{session_id}/finish`

```json
{
  "client_request_id": "1bac7e60-4920-4076-a11b-5aa4c28d138e",
  "status": "COMPLETED",
  "expected_version": 9
}
```
GET /api/v1/analytics/progress?exercise_id={id}&metric=max_load_kg&days=90  
Return metric identifier, explicit unit, comparison scope, timezone, granularity, points with dates/values/sample counts, and retained-data coverage. Disclose missing values with null/absent points rather than zero. Monthly data should include archived/live coverage.

## 13. Frontend implementation details

- Use reusable screen layouts, forms, exercise picker, editable set row, rest timer, chart card and loading/error/empty states rather than duplicating screen logic.
- Keep TanStack Query keys scoped by feature/resource/filter; invalidate after successful mutation (workout, history, analytics, records, goal, etc.). Set sensible stale times; avoid frequent background polling that defeats cold starts.
- Prefer generated types from OpenAPI or a well-maintained typed client; no hand-maintained incompatible payload shapes.
- Validate forms on the frontend for usability while enforcing all rules on backend. Use numeric units, touch-friendly controls, optional set details collapsed by default.
- Provide clear completion and partial states. Avoid counting prefills and failed saves in totals.
- UI state such as active route/timer display may remain local; persisted session state and preferences are server-owned.
- Ensure dialogs/buttons/inputs/charts and translated labels work in RTL. Localize calendar names, timestamps, decimals and messages; avoid back-end English strings as the only UI translations. Use accessible chart summaries/tables for key values.

## 14. Non-functional requirements

| Requirement | Target |
|---|---|
| Cost | Target zero recurring fees within explicit provider quotas; no paid resources without owner approval |
| Users | One internal owner in Phase 1; design and load-test ordinary workloads for eventual 10 concurrent clients/users (separate accounts in Phase 3) |
| Availability | Accept cold starts and free-tier interruptions; no SLA or always-on requirement |
| Responsiveness | Warm-server target p95 <1 s for normal small API reads/writes in a representative environment; chart query target <2 s; measure, do not guarantee network/host latency |
| Reliability | Acknowledged data survives process restart/redeploy; completed mutations transactional and retry-safe |
| Capacity | Example: 10 clients × 5 sessions/week × 30 sets/session × 13 weeks ≈19,500 retained set rows, plus sessions/metadata/indexes; validate actual storage with PostgreSQL rather than promising a limit |
| Maintainability | Feature modules, typed interfaces, centralized configuration, migrations, clear docs and tests |
| Accessibility | Keyboard/touch usability, adequate contrast, labeled controls, accessible charts and visible statuses |
| Observability | Structured request logs, request ID, sanitized timings/errors, health and DB readiness, retention status/counts; avoid logging personal metrics/notes |
| Privacy | Section 3 release boundary; no real-data public deployment on the assumption that the app is private |

Use a small bounded DB connection pool appropriate to the free instance (e.g. pool_size=3–5, limited overflow; tune against actual provider/worker limits). Use one Uvicorn worker initially and indexed queries; no need to scale processes horizontally for the target. Test realistic data volumes and report measured performance, errors, and resource usage. Avoid N+1 queries and unbounded history endpoints.

## 15. Testing and quality gates

Use isolated test PostgreSQL instances and deterministic fixtures/clock injection. CI must fail on test, lint, type-check, migration or build failure. Never run destructive test jobs on the production DB.

| Layer | Required coverage |
|---|---|
| Pytest unit | Tracking validators, set definitions, progression rules, lifecycle/rotation, volume/estimated 1RM/pace, goal direction, adherence, cutoff and aggregation |
| Pytest HTTPX/database integration | Actual API and PostgreSQL schema, owner-context rules, transactions, idempotency, stale conflicts, snapshots, seed repeatability, edit/delete recalculation, pagination, CSV/JSON exports |
| Frontend Vitest | Form/tracking-field selection, translations/RTL, chart state and empty values, save status, timer calculations |
| Playwright | Desktop and phone viewport, main flows including onboarding, all training modes, start/resume/finish, set edit/retry, history, goals, charts, theme/locale, export |
| Migration and data lifecycle | Fresh install, supported upgrade, archive transaction rollback, rerun, partial-month overlap, no detail loss before summary commit, multiple months, time boundaries, PR retention |
| Security checks | No exposed DB secrets, no public DB role access to data, safe validation/escaping, owner-context restrictions, no misleading UI claims of private authenticated access |
| Performance | Representative local or controlled deployment smoke/load test with up to 10 concurrent clients, verified resource limits and latency; use mock data |

Critical acceptance scenarios:
1. Fresh database starts once and creates exactly one internal profile; reload does not duplicate it. First visit onboarding works without login.
2. Create weekly and rotation programs, archive/clone them, start a free session. Schedule changes do not modify historical snapshots.
3. Record examples of every tracking mode and set type, including drop stages and grouped supersets. UI only displays relevant fields; invalid combinations fail validation.
4. Confirm a set, reload, restart backend process and recover the saved data. A network failure shows unsaved state; retry after lost response does not duplicate the set.
5. Manual rest timer does not auto-start; paused workouts can resume; partial sessions remain visible; completion and rotation advance once only.
6. A recommendation is explained and cannot modify load/template without acceptance. Unsupported modes yield no invalid numeric recommendations.
7. Editing/deleting retained workouts changes analytics and PRs appropriately; deleted maximum falls back to another valid record or archived maximum.
8. Retention test with records on both sides of 90-day cutoff, multiple months, year/timezone boundaries, and an open draft. Simulate aggregation failure: no corresponding raw detail deleted. Run twice: summaries identical after first success. Test partial month live + archived merge and exact weighted average and PR preservation.
9. History/calendar shows retained details; old reports show monthly aggregate coverage rather than fabricated raw sessions. Export accounts for already expired data.
10. Body measurements and goals calculate/display correct units, missing values, and increase/decrease directions.
11. Hebrew RTL and English LTR both readable on phone; theme persists, inputs are accessible and main flows fit viewport.
12. One single Docker image serves SPA deep links and API; unavailable API routes return API errors rather than SPA HTML. Data persists through redeploy. Public demo contains only synthetic data unless Section 3 restriction is resolved.

Prefer meaningful assertions over a coverage number alone; report uncovered critical flows. Target ≥80% coverage of domain/business-rule code where practical, with explicitly tested high-risk cases.

## 16. Deployment and cost controls

### 16.1 Local setup

Document prerequisites, exact install/build/test commands, a Docker Compose app+PostgreSQL workflow, migration and seed commands, and example data generation. Provide .env.example with placeholders such as APP_ENV, DATABASE_URL, LOG_LEVEL, default locale/timezone (profile-selected), RETENTION_ENABLED=false for non-production, and explicitly separate development/test database URLs. Use TLS DB connections remotely. Local PostgreSQL has a named volume; no local DB file in the hosted container.

### 16.2 CI/CD and releases

- Pull requests: Ruff/Mypy/Pytest (with isolated PostgreSQL), frontend lint/typecheck/Vitest, build, Playwright smoke tests and migration checks.
- Main branch: deploy only after successful gates. Use a supported Render deploy mechanism (e.g., protected deploy hook stored as a secret; disable uncontrolled autodeploy if necessary).
- Build a multi-stage Docker image: npm ci + Vite build then copy static output into a slim Python runtime with pinned dependencies. Non-root runtime when supported; no unnecessary build tools.
- Run production migrations in a controlled release step with a DB migration lock and reviewed backup. Because free hosting may lack one-off release job features, use a documented operator/CI migration step with protected credentials or a carefully controlled idempotent startup migration strategy. Do not automatically run destructive schema changes on every boot. Verify migration compatibility and plan rollback.
- Configure health check, database connection/reconnect behavior, production logging, and test on synthetic data first.
- Do not enable retention automatically until its tests and dry run pass, backups are available, and owner authorizes the schedule.
- Provide runbook: deploy, restart, rollback app image (schema-compatible), DB migration recovery, database unpause, manual retention catch-up, backup export/recovery, provider quota monitoring. No use of paid service to circumvent free limitations without approval.

### 16.3 Free-tier feasibility and limitations

Official provider documentation reviewed 2026-12-23:
- Render free web service is intended for hobby/testing use, may restart, and sleeps after 15 minutes of inactivity. Wake-up is roughly a minute. Its 750 included instance hours per workspace per month can support one service's runtime, subject to other usage. Its local filesystem is ephemeral. Bandwidth/build quotas and possible suspension/overage apply; use the dashboard, avoid enabling paid add-ons and configure available spend safeguards. Render's free PostgreSQL offering expires after 30 days, so it is NOT the chosen database.
- Supabase free database allowance is 500 MB per project; free projects may pause after about one week of inactivity. Automatic backups/PITR are not included in the free plan. Manual reactivation/catch-up may be needed; do not promise uninterrupted availability or uninterrupted Cron execution in a paused project.
- Supabase Cron runs PostgreSQL jobs using pg_cron, including database functions; this fits the database-side retention design, independent of Render sleeping while the database is available. Verify extension availability and operational limits in the selected project before enabling it.

These are point-in-time plan conditions, not a contractual guarantee of free usage or performance. Recheck immediately before provisioning. Monitor database/index size, outbound bandwidth, compute/build usage and cron health. If nearing limits, optimize data, queries and images; present options to the owner rather than automatically upgrading. Never purge long-term summaries simply to meet a quota without approval.

Official references:
- Render free services: https://render.com/docs/free
- Supabase pricing and quotas: https://supabase.com/pricing
- Supabase Cron: https://supabase.com/docs/guides/cron

## 17. Implementation milestones for Codex

Each milestone requires runnable software, relevant tests passing, and updated documentation. Do not attempt Phase 2/3 alongside Phase 1. Integrate both frontend and backend incrementally instead of postponing user flows until the end.

| Milestone | Implementation | Exit criteria |
|---|---|---|
| 1. Foundation | Monorepo, FastAPI, React, Compose, PostgreSQL, Alembic, core config/errors, singleton profile, route/test scaffolding, CI, single-container build | Local app and API run; DB migration/seed repeatable; onboarding route works; no auth |
| 2. Exercise library | Tracking model, validation, built-in seed, custom catalog CRUD, mobile search/filter/details | Every tracking mode represented; built-in read-only; custom create/archive and validation tested |
| 3. Program editor | Weekly/rotation/free workflows, templates/sets, clone/archive/activate, snapshots, plan tracking | Programs editable and reusable; correct next workout and historical independence |
| 4. Workout engine | Session lifecycle, edit/reorder exercises/sets, previous prefill, manual timer, automatic save, resume, progression, summary | Mobile end-to-end workout, network retry and restart persistence verified |
| 5. Progress and goals | Metrics/queries, dashboard/history, body measurements, PRs, charts and adherence, goals | Correct values from seeded scenarios, edit/delete updates, comparison and time filters |
| 6. Data lifecycle | Monthly aggregation, retention routine/tests, CSV and JSON export, recovery runbook | Retention transaction, rollback, idempotence, boundary and partial-month tests pass; dry-run reviewed |
| 7. UX completion | Onboarding and settings, Hebrew/English RTL/LTR, light/dark, accessible responsive polish | All major pages in both languages/themes, mobile/desktop E2E smoke passes |
| 8. Release readiness | Docker/CI/CD, constraints review, quota/performance test, access-risk gate, documentation | Synthetic demo deployable to one free host; DB persistence and backup verified; no unapproved public real-data access or costs |

### Definition of done

- Every approved feature in Sections 5–11 implemented and demonstrated with synthetic data.
- All critical acceptance scenarios pass with documented results.
- No unresolved integrity bug, duplicate-write path, inaccurate analytics calculation, or retention-loss failure.
- Single-host build verified; external persistent PostgreSQL configured; no auth routes, accounts, PWA, reminders or nutrition/multi-user features added.
- README covers local startup and reproduction, testing, migrations, seed data, export/recovery, hosting constraints and privacy caveat.
- Owner confirms external deployment/access strategy and any destructive production operation before enabling it.

## 18. Future extension points (not current implementation tasks)

Phase 2: add separate nutrition, meal plan/log and nutrition-history modules; associate every record with the internal owner. Reuse dashboard, metrics filters, retention concepts, unit system and localization. Determine food data source, nutrition features, goals and guidance requirements through a new specification; no prescriptive nutrition targets in Phase 1.

Phase 3: introduce authentication and map verified identity to existing profiles (including migration of Phase 1 data); add invitations and scoped, revocable viewer/owner authorization. All access checks must become identity-aware and deny by default. Other users can create their own private programs and data. Sharing must not imply editing rights. Migrate from singleton profile creation to verified account provisioning; replace the owner resolver, remove any public demo-only access assumptions, test cross-tenant isolation and sharing revocation. Validate capacity for up to 10 concurrent users. Do not implement premature multi-tenancy or anonymous shared records now.

## 19. Decisions and open implementation choices

Approved: Phase 1 single-user fitness tracking, single hosting service, persistent external free database, free hosting target, browser-based responsive UI, no authentication at all, all tracking modes/fields, weekly/rotation/free workouts, manual rest timer, prior performance prefill, approval-based recommendations, per-set saving, partial/resume behavior, 90-day raw detail + indefinite monthly summaries, analytics/body metrics/goals, editable retained history, CSV and JSON backup, bilingual English/Hebrew, light/dark themes, metric display, and no PWA, offline mode or reminders.

Engineering defaults chosen for this specification (review if the owner wants alternatives): working app name, exact module/file/API names, one active program and one resumable session, 90 calendar days cutoff, weekly adherence semantics, partial-session counting, conservative progression rules, warmup exclusions, Epley estimated 1RM eligibility, archive/live aggregation technique, provisional performance thresholds and manual admin JSON recovery rather than a restore UI. These are implementation defaults, not separate owner-approved business promises. Document meaningful deviations and ask before changing a material behavior.

Unresolved before real-data cloud release: acceptable infrastructure restriction or explicit informed acceptance of public exposure with no login; actual provider quotas/cost settings and availability at provisioning; final branding and any future-phase requirements. Proceed with local/synthetic Phase 1 development without waiting for those decisions, but respect the release gate.

**End of specification.**
