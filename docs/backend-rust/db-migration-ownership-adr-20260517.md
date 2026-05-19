# DB / migration ownership ADR — 2026-05-17

Status: **truth gate established; migration ownership not transferred**

Scope: Phase 1 DB/migration ownership gate for the backend Python → Rust
migration. This ADR is an execution gate, not a schema cutover approval.

## Decision

Alembic + Python SQLAlchemy models remain the authoritative schema migration
source until a later, explicit migration-owner cutover is approved and verified.
Rust SQLx code may read/write only inside route-owner-approved or
candidate-write-scoped domains, and every Rust SQLx expansion must preserve
Python rollback compatibility.

## Current repo truth

- `backend/alembic/env.py` imports `app.db.Base` and `app.models.*`, then sets
  `target_metadata = Base.metadata`; this keeps Alembic autogenerate and
  migration execution bound to Python SQLAlchemy model metadata.
- `backend/alembic/versions/` remains the repository migration history.
- Rust crates use SQLx `PgPool` and `sqlx::query(...)` / `QueryBuilder` in
  multiple runtime and public-route helpers, but this is runtime query usage,
  not migration ownership.
- The Rust workspace currently has no committed SQLx offline metadata bundle
  (`rust/.sqlx/` or `rust/sqlx-data.json`). Therefore SQLx compilation/checks
  alone do not prove live schema compatibility or schema ownership.
- Broad public `/api`, Python FastAPI routers, Python TaskIQ/scheduler, and
  storage/artifact ownership remain outside this ADR and remain governed by the
  route-owner and Phase 5 blocker artifacts.

## Hard rules before Rust schema ownership

1. **Single migration author**: Alembic remains the only production schema
   migration author while Python is a rollback target for any production route,
   job, or storage domain.
2. **Rollback-compatible migrations only**: any schema change used by Rust must
   be additive or dual-readable/writable until the Python rollback window is
   closed.
   Destructive Rust-only schema changes are forbidden before Python retirement.
3. **SQLx drift check required**: every Rust SQLx owner expansion must run a
   drift check that proves the Rust query set still matches the Alembic-applied
   schema. Acceptable checks are:
   - `cd rust && cargo sqlx prepare --check --workspace` once SQLx offline
     metadata is committed, or
   - a live test database check that applies Alembic migrations first and then
     runs the touched Rust SQLx integration/contract tests.
4. **Route-owner coupling**: SQLx writes may become production writes only when
   the corresponding route-owner manifest row has explicit traffic owner, DB
   owner, job owner, storage owner, rollback target, `nginx_env_knob`,
   `audit_command`, `phase_gate`, and `stop_line` evidence.
5. **No implied transfer**: SQLx query compilation, a `PgPool` in Rust app
   state, or a passing Rust unit test is not schema ownership transfer.

## Required evidence for a future migration-owner cutover

A later migration-owner cutover may be proposed only after all of these are
true and linked from the route-owner manifest / verification evidence:

- Python no longer owns production public ingress for the affected domains, or
  the rollback path is proven compatible with the new schema.
- All active Python TaskIQ/scheduler/storage writers for affected tables are
  disabled or rollback-scoped.
- SQLx drift check runs in CI or an equivalent release gate.
- Migration-owner ADR status changes from `truth gate established` to
  `approved for cutover`, with approver, date, rollback plan, and affected
  tables.
- A rollback rehearsal proves Python can still operate with the resulting
  schema during the rollback window, or Python has already been retired for the
  affected production path.

## Current verification command set

```bash
python3 scripts/audit_backend_rust_db_migration_ownership_truth.py \
  --artifacts-dir .omx/artifacts/db-migration-ownership-truth-audit

cd backend && uv run --with-requirements requirements-test.txt \
  python -m pytest \
  tests/docs/test_audit_backend_rust_db_migration_ownership_truth.py \
  -q
```

Optional stronger drift checks, when toolchain/database support is available:

```bash
cd rust && cargo sqlx prepare --check --workspace
# or: apply Alembic migrations to a test database, then run touched Rust SQLx
# integration tests against that database.
```

## Explicit non-claims

This ADR and its audit do **not** prove any of the following:

- Rust schema migration ownership transfer.
- Broad public `/api` cutover.
- Any new route-family production write ownership.
- Runtime/scheduler handoff.
- Storage/artifact handoff.
- Python retirement.
- That SQLx compile alone is sufficient schema drift proof.
