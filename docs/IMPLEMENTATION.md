# Phase 1 implementation checklist

The implementation follows SPEC.md. Local development is authorized. No cloud
service, public application deployment, paid resource, or automatic retention job
is authorized or enabled.

- [x] FastAPI, React/TypeScript, PostgreSQL, schema-isolated Alembic migrations
- [x] Singleton profile, onboarding, bilingual UI, theme preferences
- [x] Seeded/custom catalog, all seven tracking modes, archive/search/filter
- [x] Weekly/rotational programs, cloning, activation, templates and snapshots
- [x] Workout lifecycle, per-set saving, idempotency, versions, prefill, manual timer
- [x] History, working-set metrics, goals, measurements, CSV/JSON exports
- [x] Shared SQL metric view and transactional archive/delete function, dry run
- [ ] Release gate: all critical acceptance scenarios verified end to end
- [x] Docker production image, SPA/API routing and restart persistence verified in CI
- [ ] Real-data hosting access strategy approved
- [ ] Production retention dry run, backup and schedule explicitly approved

## Schema refinements

All tables, migration versions, views and functions live in `fitness`.
Poker's `poker_night` schema and migrations are independent. Never change its
search path, permissions, tables, roles, data or application configuration.
Secondary muscle labels and tiny immutable planned-target snapshots use JSONB;
actual session facts and set values are relational NUMERIC/integer columns.
`archive` is a normalized metric-state table (scope/metric/month/count/sum/min/max/
first/last/provenance), rather than three separate tables duplicating those states.
`frequency_targets` preserves date-effective rotational frequency expectations;
its archived-through watermark prevents double counting during retention.
`facts` defines the shared live and archival metric semantics. Assistance metrics
are scoped by repetition count; running metrics by recorded distance.

All owner HTTP operations serialize through the internal profile row. This is a
simple correctness choice for one owner. It requires a load check before claiming
future ten-user capacity. Scope-limited transactions commit before a successful
response is sent. Timers are display aids; active session timestamps are server
authoritative. Closing a browser does not pause a workout.

## Behavior and limits

Warmups are visible but excluded from working volume, records and progression.
Each completed drop stage counts once. Superset group labels do not add sets.
Body charts show individual entries, including multiple entries on a date.
Suggestions affect editable actual prefills only after acceptance, never templates.
The timer starts only on manual action and resets on a page reload.
CSV text cells are guarded against formula injection. JSON includes only retained
details, not data already deleted by retention. No offline/PWA/auth flow exists.

This checklist is an implementation inventory, not a claim that unexecuted release
gates passed. See VALIDATION.md for actual checks and outstanding limitations.

Actual weight, distance and body fields validate to three decimal places, RPE to
one, progression increments to two and goal targets to four. Excess precision
is rejected before saving, so an acknowledged value cannot silently round in
PostgreSQL. Wire measurements are JSON numbers; planned-target snapshots may
retain decimal strings. All metric calculations remain on the server/database.
