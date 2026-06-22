# Phase 3 prerequisite execution plan

Date: 2026-03-26
Status: active execution addendum
Related plan: `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Purpose

Turn the approved Rust rewrite strategy into an executable Phase 3 prerequisite
plan. This document exists because the main ralplan is strategy-complete, but
the remaining blockers are operational artifacts that need ordered delivery,
acceptance criteria, and evidence links before any Rust production-write
ownership can begin.

## Start state

- Phase 2b / 2c fixture-binding and parity work is complete.
- Rust write ownership is still disabled.
- Shared truth-source corpus is already frozen under
  `backend/tests/fixtures/rust_parity/**`.
- Remaining blockers are deploy split, control-plane ownership artifacts, and
  approval-grade ADRs.

## Scope guardrail for this addendum

- This document is an execution-order and blocker-framing artifact only.
- It is **not** an approved Phase 3 cutover design review.
- It does **not** transfer broad public `/api` ownership, approved
  route-owner / rollback-owner sign-off, storage/artifact ownership, Phase 5
  decommission status, or Python retirement.
- It still sits beneath the repo's pending route-owner / storage sign-off row
  and the executable storage/artifact blocker decomposition reflected in the
  reviewer-facing summary layers.
- Until the readiness gate below is satisfied and a later design review records
  explicit approval, every lane listed here remains prerequisite sequencing
  rather than cutover proof.

## Hard stop rules

Do not allow any Rust production-write ownership if any statement below is
true:

1. backend / worker / scheduler still require a single image restart to roll
   back one migrated domain
2. route owner, write owner, or rollback owner is ambiguous
3. Python and Rust can both enqueue the same production job domain
4. storage/artifact cleanup authority is ambiguous
5. job semantics ADR or storage migration ADR is still less than approval-ready

## Deliverables and order

### Track A — Deploy split artifacts

#### A1. Deploy unit inventory
Output:
- `docs/backend-rust/deploy-unit-inventory.md`

Must record:
- current bundled runtime evidence
- target independent deploy units
- per-unit health checks
- dependencies between API / worker / scheduler / frontend / edge

Done when:
- current and target units are explicit
- the first split-ready Python topology is written down
- rollback blast radius is described per unit

#### A2. Route-owner manifest v0
Output:
- `docs/backend-rust/route-owner-manifest-v0.md`

Must record per domain:
- route prefix or functional domain
- traffic owner
- DB write owner
- job emitter owner
- scheduler owner
- storage/artifact owner
- rollback target
- evidence link

Done when:
- every Phase 3 candidate domain has a single owner chain
- every non-Phase 3 domain is explicitly held on Python

#### A3. Shadow / mirror policy v0
Output:
- `docs/backend-rust/shadow-mirror-policy.md`

Must record:
- which requests can be mirrored safely
- which payloads are excluded
- what parity evidence is captured
- where verdicts are stored

Done when:
- chat shadow and read-only replay paths have an explicit operator policy

#### A4. Rollback drill plan
Output:
- `docs/backend-rust/rollback-drill-plan.md`

Must record:
- exact rollback trigger
- switch steps
- post-rollback proof commands
- evidence bundle location

Done when:
- one dry-run drill can be executed without rebuilding the whole stack

### Phase 4 first executable slice selection

Selected first slice: **memory_rebuild control-plane internalization**.

Why this slice first:
- bounded scope: start / active / status / cancel / estimate are clearer than backup/restore/media/admin
- existing shared truth already exists for memory_rebuild async-job status/cancel semantics
- candidate-write Rust substrate already touches `async_jobs` for `memory_rebuild` in-progress checks
- keeps write/runtime risk controlled by leaving Python `memory_rebuild_task` execution in place for now

Execution boundary for this slice:
- Rust owns internal control-plane primitives and parity contracts for memory_rebuild control endpoints
- Python remains the worker/runtime owner for `app.services.memory_rebuild:memory_rebuild_task`
- no claim of full job runtime migration or full `/api/v1/memory/rebuild/*` cutover until enqueue/execution ownership also moves

Minimum deliverables:
- Rust-side shared contract coverage for missing memory_rebuild estimate/start/request-validation shapes
- Rust internal API shell endpoints or primitives for estimate/start/active/status/cancel semantics
- Python bridge only where needed; no silent fallback
- focused verification proving the new control-plane slice without overclaiming runtime cutover

Out of scope for this slice:
- migrating the actual rebuild executor from Python TaskIQ to Rust
- backup/export/restore runtime ownership
- cron/scheduler ownership
- media/admin/long-tail CRUD cutover

### Track B — Job semantics ADR

#### B1. Python job semantics inventory
Output:
- approval-ready content inside `job-semantics-adr-template.md`

Must map at least:
- chat writeback
- memory rebuild
- moments
- diary
- backup
- export
- restore
- error cleanup

Done when:
- enqueue durability, retry, cron uniqueness, idempotency, in-flight rollback,
  and old-emitter shutdown rules are all explicit by domain

### Track C — Storage migration ADR

#### C1. Artifact inventory and ownership map
Output:
- approval-ready content inside `storage-migration-adr-template.md`

Must map at least:
- uploads
- export archives
- backup artifacts
- restore inputs
- cleanup authority

Done when:
- coexistence, rollback handling, and cleanup handoff are explicit

### Track D — Phase 3 first-slice boundary

#### D1. Allowed-domain cutover definition
Output:
- section appended to `route-owner-manifest-v0.md`

Must define the first migrated domains only:
- chat message stream write path
- token usage ledger write path
- memory writeback producer / consumer primitives

Must explicitly exclude:
- media/image pipeline
- backup/export/restore
- admin
- long-tail CRUD
- full cron runtime

Done when:
- the first write-owner handoff scope is narrower than “chat router as a whole”

## Execution sequence

1. Finish A1 deploy unit inventory
2. Finish A2 route-owner manifest v0
3. Finish B1 job semantics ADR draft
4. Finish C1 storage migration ADR draft
5. Finish A3 shadow / mirror policy
6. Finish A4 rollback drill plan
7. Re-evaluate whether a live rollback drill can be run safely
8. Only then prepare a Phase 3 cutover design review

## Definition of ready for Phase 3

Phase 3 can start only if all items below are true:

- deploy split artifacts exist and are reviewed
- route-owner manifest v0 exists and names a single owner chain per migrated
  domain
- job semantics ADR is approval-ready
- storage migration ADR is approval-ready
- auth compatibility gate remains accepted
- rollback drill plan exists
- truth-source corpus parity evidence remains green

## Current execution choice

The current execution choice is the selected Phase 4 first slice above:
**memory_rebuild control-plane internalization**.

Current completed sub-slices inside that slice:
- shared contract coverage for `estimate`
- shared contract coverage for `start` request/response validation
- shared contract coverage for `active`
- shared contract coverage for sanitized `error` mapping
- shared contract coverage for HTTP error/detail semantics
- shared contract coverage for AsyncJob payload / cancel-payload semantics
- Rust-side reusable helpers for control-plane response materialization and cancel response
- parity payload exposure now includes the memory_rebuild contract catalog for internal read-only inspection
- Rust now serves internal `estimate` / `active` / `status` control-plane handlers
- Python external read routes now delegate `estimate` / `active` / `status` to Rust internal control-plane when `RUST_RUNTIME_MODE=candidate_write`
- Python bridge now normalizes both Rust HTTP failures and transport-level timeout/request failures into stable gateway errors
- Python enqueue/cancel routes now delegate `start` payload shaping and `cancel` payload mutation to Rust helpers while AsyncJob persistence, TaskIQ enqueue, and worker runtime ownership remain in Python
- Python start route now uses a single Rust `start-orchestration` internal contract to combine character ownership validation + payload shaping before the Python-owned advisory lock / conflict check / AsyncJob create + enqueue path
- Python cancel route now delegates the cancellable payload lookup contract to Rust before mutating AsyncJob state locally, keeping cancellable-owner semantics aligned without handing over runtime ownership
- Python cancel route now performs the final `status=CANCELLED` write behind a cancellable-status predicate, narrowing the remaining race window without moving runtime ownership
- Python cancel route now uses a single Rust `cancel-orchestration` internal contract to combine lookup + payload shaping before the final Python-owned status write
- Python candidate-write cancel path no longer does a redundant preselect before calling Rust `cancel-orchestration`; only the pure-Python fallback keeps the local lookup/validation path

The next smallest useful implementation step is no longer another lookup
primitive inside this slice; that cancel lookup is now internalized. The next
useful slice is to decide whether the remaining Python-owned advisory lock /
active-conflict check / AsyncJob create + TaskIQ enqueue flow should stay in
Python or move behind an even tighter Rust internal orchestration contract
while keeping worker runtime ownership explicit. That follow-up should either:

- keep Python as the enqueue/runtime owner and document the remaining
  cross-process orchestration boundary around lock + enqueue handling, or
- introduce a narrower Rust internal contract for start/cancel pre-enqueue
  orchestration without yet claiming TaskIQ/worker runtime ownership.

Current working decision after the latest closeout:

- keep Python as the owner of advisory lock, active-conflict check, `AsyncJob`
  create, TaskIQ enqueue, and final runtime ownership for `memory_rebuild`
- do not further split those pre-enqueue steps into another Rust internal
  contract inside this slice, because that would not remove the remaining
  cross-process TOCTOU window and would make ownership easier to overclaim
- treat the current memory_rebuild control-plane/orchestration slice as
  closed, and choose the next executable slice from a broader runtime/domain
  handoff question rather than more control-plane micro-internalization

Next selected executable slice after this closeout:

- **backup/export/restore public job-status contract internalization**
- goal: freeze `/api/v1/data/jobs/{job_id}` public response semantics as a
  shared truth source and expose that contract through Rust parity payload
  without changing the Python traffic/write/storage owner chain
- still out of scope: Rust backup/export/restore internal lookup route,
  worker runtime, storage/artifact ownership, or restore/import execution

Latest closeout update:

- **backup/export/restore public job-status contract internalization** is now
  treated as closed
- fresh verification:
  - backend pytest focused+contracts suite (`64 passed`)
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`2 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `python -m py_compile ...`
  - `git diff --check`
- architect verdict: APPROVED for “public contract internalization only; no
  runtime/storage owner overclaim”
- the older backup async-job `public_fields` fixture/test/module is now
  redundant next to the stronger job-status truth source and is removed as
  duplicate host-only coverage

Next selected executable slice after this closeout:

- **backup/export/restore public job-status coverage expansion**
- goal: extend the shared truth source from the current minimal cases to the
  remaining externally visible success / in-progress permutations (for example
  `download_ready=false` on completed export with missing archive, plus
  restore/import completed public `result` payloads) while keeping Python as
  the traffic/write/storage/runtime owner
- still out of scope: Rust backup/export/restore internal lookup route,
  worker runtime, storage/artifact ownership, restore/import executor
  migration, or any production route cutover

Latest closeout update:

- **backup/export/restore public job-status coverage expansion** is now
  treated as closed
- fresh verification:
  - backend pytest focused+contracts suite (`82 passed`)
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`2 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `python -m py_compile ...`
  - `git diff --check`
- architect verdict: APPROVED for “public contract final coverage only; no
  route/runtime/storage owner overclaim”
- current shared truth source now covers:
  - export `pending/running/completed/failed`
  - restore `pending/running/completed/failed`
  - import `running/completed/failed`
  - export completed with and without on-disk archive

Next selected executable slice after this closeout:

- **backup/export/restore read-only internal lookup/materialization surface**
- goal: add a Rust internal read-only lookup/materialization path for
  backup/export/restore job status so the branch advances from “public
  contract frozen” to “public contract + internal read-path parity”, while
  keeping Python as the public route/runtime/storage owner
- still out of scope: Rust public `/api/v1/data/jobs/{job_id}` route owner,
  worker runtime, storage/artifact ownership, restore/import executor
  migration, or any production route cutover

Latest closeout update:

- **backup/export/restore read-only internal lookup/materialization surface**
  is now treated as closed
- fresh verification:
  - backend pytest focused+contracts suite (`82 passed`)
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `python -m py_compile ...`
  - `git diff --check`
- architect verdict: APPROVED for “read-only internal
  lookup/materialization only; no public route/runtime/storage owner
  overclaim”
- current branch now has:
  - Rust backup job-status lookup service limited to `export` / `restore` /
    `import`
  - Rust internal `materialize` + `lookup` routes for backup job status
  - export archive existence parity via
    `STORAGE_PATH/exports/{user_id}/{job_id}.tar.gz`
  - candidate-write config relaxed so read-only internal lookup is not blocked
    by Redis / encryption-key requirements outside live candidate-write runtime

Next selected executable slice after this closeout:

- **backup/export/restore Python public read shadow compare**
- goal: keep Python as the public `/api/v1/data/jobs/{job_id}` owner while, in
  candidate-write mode, shadow-reading Rust internal backup job status and
  explicitly failing on transport, validation, or parity mismatch instead of
  silently falling back
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore Python public read shadow compare** is now treated
  as closed
- fresh verification:
  - backend pytest focused+contracts suite (`87 passed`)
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `python -m py_compile ...`
  - `git diff --check`
- architect verdict: APPROVED for “Python public owner + Rust shadow compare
  only; no route/runtime/storage owner overclaim”
- current branch now has:
  - Python `GET /api/v1/data/jobs/{job_id}` still generating and returning the
    public truth-source response locally
  - candidate-write mode shadow-calling Rust internal backup job-status lookup
    for `export` / `restore` / `import` only
  - explicit `502` behavior on Rust transport failure, response validation
    failure, or parity mismatch; no silent fallback
  - non-backup job types skipped from this shadow compare path

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare evidence codification**
- goal: keep the existing explicit-failure behavior, but make shadow-compare
  failure reasons more structured and reviewable (reason codes and diff-ready
  evidence) so live candidate-write parity review can use operator-grade
  artifacts instead of only generic 502 text
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare evidence codification** is now
  treated as closed
- fresh verification:
  - backend focused pytest for backup shadow-compare API/unit coverage
    (`30 passed`)
  - backend focused+contracts suite (`88 passed`)
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `python -m py_compile ...`
  - `git diff --check`
- architect verdict: APPROVED for “bounded shadow-failure evidence codification
  only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - structured shadow-failure reason codes for transport / validation /
    mismatch paths
  - bounded evidence payloads with count fields, truncation flags, capped list
    sizes, and 160-char value truncation
  - centralized warning logs carrying the structured shadow detail artifact
  - focused tests covering mismatch truncation and validation truncation

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare public/internal evidence split**
- goal: keep the current structured reason-code contract, but move richer
  parity evidence to internal operator-grade logs/artifacts while shrinking the
  public 502 body to the minimum data needed for user-visible explicit failure
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare public/internal evidence split** is
  now treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - backend focused pytest for backup shadow-compare API/unit coverage
    (`30 passed`)
  - backend focused+contracts suite (`90 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “public/internal evidence split + bounded
  dedupe only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - public `502` bodies limited to `message`, `reason_code`, and aggregate
    counts / truncation flags
  - richer transport / validation / mismatch evidence carried only in internal
    logger artifacts
  - a single `_raise_backup_job_status_shadow_failure(...)` helper keeping the
    public/internal split aligned across transport, validation, and mismatch
    paths

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare operator evidence telemetry**
- goal: keep the public `502` body unchanged while stabilizing the internal
  operator evidence lane as a deliberate log/event contract (event name,
  schema version, and backup job context) instead of an ad hoc
  `extra.shadow_detail` payload
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare operator evidence telemetry** is now
  treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - backend API-only pytest for telemetry assertions (`26 passed`)
  - backend focused+contracts suite (`93 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “internal telemetry envelope only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - internal operator evidence emitted as a stable `shadow_event` envelope with
    `event_name`, `schema_version`, backup job context, `reason_code`,
    `public_detail`, and `internal_detail`
  - public `502` body unchanged from the previous public/internal evidence
    split slice
  - focused API assertions locking both the public `502` shape and the internal
    telemetry envelope for transport / validation / mismatch paths

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare telemetry contract freeze**
- goal: keep the new `shadow_event` envelope unchanged while freezing its field
  set through a more focused contract-style helper/test surface so later router
  refactors cannot silently drift the operator telemetry schema
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare telemetry contract freeze** is now
  treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - backend helper+API pytest (`29 passed`)
  - backend focused+contracts suite (`96 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “telemetry contract freeze only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - focused helper-level coverage for `_build_backup_job_status_shadow_context`
  - focused helper-level coverage freezing the exact `shadow_event` field set
    (`event_name`, `schema_version`, `user_id`, `job_id`, `job_type`,
    `reason_code`, `public_detail`, `internal_detail`)
  - the prior public `502` body and internal telemetry envelope behavior kept
    unchanged under API regression coverage

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare telemetry schema evolution guard**
- goal: keep the `shadow_event` field set and event naming stable while adding
  an explicit schema-evolution truth source so any future envelope change must
  deliberately update `schema_version` and its contract test
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare telemetry schema evolution guard** is
  now treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - backend contract+helper+API pytest (`30 passed`)
  - backend focused+contracts suite (`97 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet` (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “telemetry schema evolution guard only;
  Python remains the public route/runtime/storage owner”
- current branch now has:
  - an explicit internal telemetry truth source fixture for
    `backup_job_status_shadow_compare_failed`
  - a focused contract test requiring `event_name`, `schema_version`, and the
    ordered `required_keys` set to stay aligned with helper output
  - the prior helper-level + API-level telemetry coverage still green, so this
    slice adds schema guardrails without expanding behavior

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare internal-detail schema guard**
- goal: keep the top-level `shadow_event` envelope unchanged while adding a
  truth source for the three internal-detail families (transport, validation,
  mismatch) so future operator-only detail drift must be explicit and
  reviewable
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare internal-detail schema guard** is now
  treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - focused pytest internal-detail + top-level schema + helper + API suite
    (`33 passed`)
  - backend focused+contracts suite (`100 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet`
    (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “internal-detail schema guard only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - an explicit truth-source fixture for transport / validation / mismatch
    `internal_detail` required keys
  - a focused contract test requiring those three operator-only detail
    families to stay aligned with helper output
  - the prior top-level `shadow_event` envelope and public `502` body kept
    unchanged under helper/API regression coverage

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare nested-detail item schema guard**
- goal: keep the top-level `shadow_event` envelope and `internal_detail`
  family keys unchanged while freezing the item-level schemas inside
  `validation_errors[]` and `mismatched_fields[]` so nested operator evidence
  drift must also be explicit and reviewable
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare nested-detail item schema guard** is
  now treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - focused pytest internal-detail item + top-level schema + helper + API
    suite (`33 passed`)
  - backend focused+contracts suite (`100 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet`
    (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “nested-detail item schema guard only;
  Python remains the public route/runtime/storage owner”
- current branch now has:
  - explicit `item_required_keys` truth source entries for
    `validation_errors[]` and `mismatched_fields[]`
  - a focused contract test requiring the first nested item in each family to
    preserve the ordered key set from the fixture
  - the prior top-level `shadow_event`, family-level `internal_detail`, and
    public `502` contracts kept unchanged

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare nested-detail item semantic guard**
- goal: keep the key schemas unchanged while freezing deterministic helper
  sample values for the first `validation_errors[]` and
  `mismatched_fields[]` items so nested operator evidence content drift must
  also be explicit and reviewable
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare nested-detail item semantic guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - focused pytest internal-detail item semantics + top-level schema + helper
    + API suite (`33 passed`)
  - backend focused+contracts suite (`54 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet`
    (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “nested-detail item semantic guard only;
  Python remains the public route/runtime/storage owner”
- current branch now has:
  - explicit deterministic `expected_first_item` truth source entries for the
    validation and mismatch nested-detail families
  - focused contract assertions freezing those first-item sample values while
    keeping the existing key-schema guards intact
  - no change to public `502` body, top-level `shadow_event`, family-level
    `internal_detail`, or item-level key schema

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare truncation semantic guard**
- goal: freeze the deterministic truncation/normalization rules already in
  use for operator-only shadow evidence (long-string truncation, `<missing>`
  sentinel normalization, and capped/truncated flag semantics) without
  changing public or owner boundaries
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare truncation semantic guard** is now
  treated as closed
- fresh verification:
  - `python -m py_compile ...`
  - focused pytest truncation contracts + detail contracts + top-level
    contract + helper + API suite (`37 passed`)
  - backend focused+contracts suite (`58 passed`)
  - `backend uvx ruff check ...`
  - `cargo test -p blackbox-api-shell backup_job_status --quiet`
    (`4 passed`)
  - `cargo test -p blackbox-api-shell memory_rebuild_ --quiet` (`25 passed`)
  - `cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cargo check -p blackbox-api-shell --quiet`
  - `cargo fmt --check`
  - `cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “truncation semantic guard only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - an explicit truth-source fixture for deterministic truncation and
    normalization rules used by operator-only shadow evidence
  - focused contract coverage for long-string ellipsis behavior, `<missing>`
    sentinel normalization, and capped/truncated semantics for validation and
    mismatch evidence
  - no change to public `502` body, top-level `shadow_event`, family-level
    `internal_detail`, nested item schema, or nested item semantic samples

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare helper contract consolidation**
- goal: add a compact contract map documenting how the public truth source,
  operator telemetry envelope, internal-detail families, nested item guards,
  and truncation semantics relate to each other, without changing runtime or
  public behavior
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare helper contract consolidation** is now
  treated as closed
- fresh verification:
  - contract-map verification script passed (required sections + referenced
    files exist)
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only consolidation; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - a single contract-map document tying together the public truth source,
    top-level telemetry envelope, family-level detail guards, nested item
    guards, truncation semantics, and owner boundary rules
  - no runtime/helper/router behavior change; this slice only reduces future
    re-exploration and contract-boundary drift risk

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare contract-map drift guard**
- goal: add a small fixture-driven documentation guard so the contract-map
  layer names and referenced file list stay aligned with the already-landed
  truth-source corpus, without changing runtime or public behavior
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare contract-map drift guard** is now
  treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_backup_job_status_shadow_contract_map_contracts.py`
  - focused pytest contract-map drift guard (`2 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only drift guard; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - a fixture-driven drift guard for contract-map required section headings
  - a fixture-driven drift guard for referenced file paths
  - a fixture-driven drift guard for owner-boundary wording
  - no runtime/helper/router behavior change

Next selected executable slice after this closeout:

- **backup/export/restore shadow compare contract lane closeout**
- goal: write a clear stop line for this contract-hardening lane so future work
  knows the shadow-compare contract surface is sufficiently frozen for now and
  that further progress should move to a new capability or ownership question,
  not more micro-guards
- still out of scope: direct public route cutover to Rust, backup/export/
  restore runtime ownership, storage/artifact ownership, or restore/import
  executor migration

Latest closeout update:

- **backup/export/restore shadow compare contract lane closeout** is now
  treated as closed
- fresh verification:
  - closeout verification script passed
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only stop line; Python remains
  the public route/runtime/storage owner”
- current branch now has:
  - an explicit stop-line document marking the shadow-compare contract
    hardening lane as sufficiently frozen for the current phase
  - a clear boundary that future work should shift to new capability /
    ownership questions rather than more micro-guards in the same lane
  - no runtime/helper/router behavior change

Next selected executable slice after this closeout:

- **backup/export/restore export history public contract internalization**
- goal: freeze `GET /api/v1/data/exports` public response semantics as a shared
  truth source and expose that contract through Rust parity payload without
  changing the Python traffic/write/storage owner chain
- still out of scope: Rust public route cutover, Rust export-history lookup
  owner, runtime/storage ownership handoff, or export job execution migration

Latest closeout update:

- **backup/export/restore export history public contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_export_history_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py -k 'export_history'`
    (`4 passed, 24 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`2 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “public-read contract freeze only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - a shared export-history fixture freezing completed-export
    `download_ready=true`
  - a shared export-history fixture freezing failed-export sanitized
    `error_message`
  - a focused Python contract test proving `/api/v1/data/exports` still
    serializes those public semantics
  - a Rust parity catalog exposed via `ParityContractsPayload` without adding
    any Rust public route or lookup ownership

Next selected executable slice after this closeout:

- **backup/export/restore export history public contract coverage expansion**
- goal: extend the `GET /api/v1/data/exports` shared truth source to the next
  externally visible status / download-readiness permutations while keeping
  Python as the public route/runtime/storage owner and Rust as parity-only
  consumer
- likely additions:
  - in-progress export history remains `download_ready=false`
  - completed export history with a missing archive remains
    `download_ready=false`
- still out of scope: Rust public route cutover, Rust export-history lookup
  owner, runtime/storage ownership handoff, or export job execution migration

Latest closeout update:

- **backup/export/restore export history public contract coverage expansion**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_export_history_contracts.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`11 passed, 69 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`2 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “public-read contract coverage expansion
  only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - shared truth now explicitly covering running export history with
    `download_ready=false`
  - shared truth now explicitly covering completed export history with a
    missing archive and `download_ready=false`
  - focused backend API/unit regression coverage for those two added public
    semantics
  - a hardened Rust parity assertion path that resolves export-history cases by
    case name instead of brittle fixture index assumptions

Next selected executable slice after this closeout:

- **backup/export/restore export history read-only internal lookup/materialization surface**
- goal: add a Rust internal read-only lookup/materialization path for export
  history so this branch advances from “public contract frozen” to “public
  contract + internal read-path parity”, while keeping Python as the public
  route/runtime/storage owner
- still out of scope: Rust public route cutover, Python `/api/v1/data/exports`
  shadow compare, runtime/storage ownership handoff, or export job execution
  migration

Latest closeout update:

- **backup/export/restore export history read-only internal lookup/materialization surface**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_export_history_contracts.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`11 passed, 69 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “internal read-only lookup/materialization
  only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - Rust export-history materialize helpers aligned to the shared public truth
    source
  - Rust export-history lookup service reading `async_jobs` plus export archive
    existence without taking public route ownership
  - internal routes `/_internal/backup/export-history/materialize` and
    `/_internal/backup/export-history/lookup`
  - no change to Python public `/api/v1/data/exports` ownership or export
    runtime/storage ownership

Next selected executable slice after this closeout:

- **backup/export/restore export history Python public read shadow compare**
- goal: keep Python as the public `/api/v1/data/exports` owner while, in
  candidate-write mode, shadow-calling Rust internal export-history lookup and
  explicitly failing on transport, validation, or parity mismatch instead of
  silently falling back
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history Python public read shadow compare** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/app/services/rust_candidate_write.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_rust_candidate_write.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py tests/unit/services/test_rust_candidate_write.py -k 'export_history or export_record'`
    (`17 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py tests/unit/services/test_rust_candidate_write.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “Python still owns the public
  `/api/v1/data/exports` route; Rust is shadow-called behind the
  candidate-write gate only; no public cutover/runtime-storage handoff”
- current branch now has:
  - candidate-write shadow compare on Python public `GET /api/v1/data/exports`
  - explicit `502` behavior on Rust transport failure, response validation
    failure, or parity mismatch
  - no silent fallback when the Rust shadow read disagrees or fails
  - Python still returning the public response and still owning
    route/runtime/storage/artifact behavior

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare public/internal evidence split**
- goal: keep the public `502` body minimal while moving richer
  mismatch/validation/operator evidence into internal telemetry/log detail
  only, without changing route ownership or introducing public cutover
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare public/internal evidence split**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “public `502` body stays minimal while richer
  validation/mismatch/transport evidence stays internal-only; Python remains
  the public route/runtime/storage owner”
- current branch now has:
  - public export-history `502` payloads limited to `message`, `reason_code`,
    and aggregate count/truncation flags
  - richer validation/mismatch/transport evidence preserved in internal
    `shadow_event` operator detail
  - no change to Python public route ownership, Rust internal lookup shape, or
    runtime/storage/artifact ownership

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare telemetry contract freeze**
- goal: add a tighter helper/contract-style freeze for the top-level
  export-history `shadow_event` envelope without changing public behavior,
  ownership, or internal lookup scope
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare telemetry contract freeze**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “top-level export-history telemetry envelope
  only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - helper-level contract coverage freezing export-history `shadow_event`
    field set to `event_name`, `schema_version`, `user_id`, `reason_code`,
    `public_detail`, and `internal_detail`
  - no change to public `502` body or ownership boundaries

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare telemetry schema evolution guard**
- goal: add an explicit truth source for export-history telemetry
  `event_name`/`schema_version`/required key set so future envelope changes
  require explicit schema updates instead of silent drift
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare telemetry schema evolution guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “schema-evolution guard only; telemetry
  drift must stay explicit and Python remains the public owner”
- current branch now has:
  - truth-source fixture `backend/tests/fixtures/rust_parity/export_history_shadow_event_contracts.json`
  - focused contract guard requiring `event_name`, `schema_version`, and
    ordered event keys to stay aligned with the helper output
  - no change to public `502` body, public route ownership, or Rust lookup
    boundaries

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare internal-detail schema guard**
- goal: freeze the transport / validation / mismatch `internal_detail`
  families and their nested item key schema without changing top-level
  telemetry, public behavior, or ownership boundaries
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare internal-detail schema guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “family-level internal-detail schema only;
  Python remains the public route/runtime/storage owner”
- current branch now has:
  - truth-source fixture
    `backend/tests/fixtures/rust_parity/export_history_shadow_event_detail_contracts.json`
    freezing transport / validation / mismatch required keys
  - nested validation/mismatch item key schema frozen through focused contract
    assertions
  - no change to public `502` body, top-level telemetry envelope, or owner
    boundaries

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare nested-detail item semantic guard**
- goal: freeze deterministic representative nested-item samples for validation
  and mismatch evidence without changing higher-level schema guards or public
  behavior
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare nested-detail item semantic guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “nested detail item semantic sample only;
  higher/lower guard layers remain unchanged”
- current branch now has:
  - deterministic first-item samples frozen for `validation_errors[]` and
    `mismatched_fields[]`
  - no change to public `502` body, top-level `shadow_event`, family-level
    keys, or owner boundaries

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare truncation semantic guard**
- goal: freeze deterministic truncation / normalization / capped-truncation
  helper semantics used by operator-only shadow evidence without changing
  public or owner boundaries
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare truncation semantic guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_export_history_shadow_truncation_contracts.py backend/tests/contracts/test_export_history_shadow_event_detail_contracts.py backend/tests/contracts/test_export_history_shadow_event_contracts.py backend/tests/unit/services/test_export_history_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py -k 'export_history or export_record'`
    (`29 passed, 76 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_export_history_shadow_truncation_contracts.py tests/contracts/test_export_history_shadow_event_detail_contracts.py tests/contracts/test_export_history_shadow_event_contracts.py tests/unit/services/test_export_history_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_export_history_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell export_history --quiet`
    (`5 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “truncation semantic guard only; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - explicit truth-source coverage for `_truncate_shadow_compare_text(...)`
    ellipsis behavior and `_normalize_shadow_compare_value(_MISSING)` sentinel
    behavior
  - focused contract coverage for capped/truncated validation and mismatch
    evidence semantics
  - no change to public `502` body, top-level `shadow_event`, family-level
    `internal_detail`, nested item schema/semantic samples, or owner boundary
  - this remains an internal operator telemetry/helper semantic freeze, not a
    public API contract or ownership handoff

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare helper contract consolidation**
- goal: add a compact contract map documenting how the export-history public
  truth source, operator telemetry envelope, internal-detail families, nested
  item guards, truncation semantics, and owner boundary relate to each other,
  without changing runtime or public behavior
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare helper contract consolidation**
  is now treated as closed
- fresh verification:
  - export-history contract-map verification script passed (required sections +
    referenced files exist)
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only consolidation; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - a single contract-map document tying together the export-history public
    truth source, top-level telemetry envelope, family-level detail guards,
    nested item guards, truncation semantics, and owner boundary rules
  - no runtime/helper/router behavior change; this slice only reduces future
    re-exploration and contract-boundary drift risk
  - no drift guard claim yet; future documentation drift should be handled in a
    dedicated follow-up slice rather than overclaiming this consolidation

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare contract-map drift guard**
- goal: add a small fixture-driven documentation guard so the export-history
  contract-map layer names, referenced file list, and owner-boundary phrases
  stay aligned with the already-landed truth-source corpus, without changing
  runtime or public behavior
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare contract-map drift guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_export_history_shadow_contract_map_contracts.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_export_history_shadow_contract_map_contracts.py`
    (`2 passed`)
  - `cd backend && uvx ruff check tests/contracts/test_export_history_shadow_contract_map_contracts.py`
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only drift guard; Python
  remains the public route/runtime/storage owner”
- current branch now has:
  - a fixture-driven drift guard for export-history contract-map required
    section headings
  - a fixture-driven drift guard for referenced file paths
  - a fixture-driven drift guard for owner-boundary wording
  - no runtime/helper/router behavior change; this slice freezes documentation
    structure/phrasing only

Next selected executable slice after this closeout:

- **backup/export/restore export history shadow compare contract lane closeout**
- goal: write a clear stop line for the export-history shadow-compare
  contract-hardening lane so future work moves to a new capability or
  ownership question rather than more low-yield micro-guards
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export history shadow compare contract lane closeout**
  is now treated as closed
- fresh verification:
  - export-history closeout verification script passed
  - `git diff --check`
- architect verdict: APPROVED for “documentation-only stop-line closeout;
  Python remains the public route/runtime/storage owner”
- current branch now has:
  - an explicit stop-line document marking the export-history shadow-compare
    contract-hardening lane as sufficiently frozen for the current phase
  - no change to public `502` body, runtime/helper/router behavior, or owner
    boundaries
  - a clear boundary that future work should move to a new capability or
    ownership question rather than more low-yield micro-guards in this lane

Next selected executable slice after this closeout:

- **backup/export/restore export trigger public contract internalization**
- goal: freeze the success response semantics of Python-owned
  `POST /api/v1/data/export` as a shared truth source and surface that
  contract through the Rust parity catalog without changing Python
  route/db/job-emitter/storage ownership
- still out of scope: direct public route cutover to Rust, export runtime
  ownership, storage/artifact ownership, or export job execution migration

Latest closeout update:

- **backup/export/restore export trigger public contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_export_start_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_export_start_contracts.py tests/api/test_backup_router.py -k 'trigger_export or export_start'`
    (`2 passed, 32 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_export_start_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell export_start --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “Python-owned export success contract freeze
  + Rust parity catalog only; no route/orchestration/ownership cutover”
- current branch now has:
  - a shared fixture freezing the `POST /api/v1/data/export` success response
    shape (`job_id` / `status` / `message`)
  - a focused Python contract test asserting the public export trigger success
    response exactly matches that shared truth source
  - a Rust export-trigger contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/DB write/job-emitter/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore restore trigger public contract internalization**
- goal: freeze the success response semantics of Python-owned
  `POST /api/v1/data/restore` as a shared truth source and surface that
  contract through the Rust parity catalog without changing Python
  route/db/job-emitter/storage ownership
- still out of scope: direct public route cutover to Rust, restore runtime
  ownership, storage/artifact ownership, or restore job execution migration

Latest closeout update:

- **backup/export/restore restore trigger public contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_restore_start_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_restore_start_contracts.py tests/api/test_backup_router.py -k 'trigger_restore or restore_start'`
    (`3 passed, 31 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_restore_start_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell restore_start --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “Python-owned restore success contract freeze
  + Rust parity catalog only; no route/orchestration/ownership cutover”
- current branch now has:
  - a shared fixture freezing the `POST /api/v1/data/restore` success
    response shape (`job_id` / `status` / `message` / `warnings`)
  - a focused Python contract test asserting the public restore trigger
    success response exactly matches that shared truth source
  - a Rust restore-trigger contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/DB write/job-emitter/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore import public success contract internalization**
- goal: freeze a canonical successful response for Python-owned
  `POST /api/v1/data/import` as a shared truth source and surface that
  contract through the Rust parity catalog without changing Python
  route/db/write/runtime/storage ownership
- still out of scope: direct public route cutover to Rust, import failure-path
  coverage expansion, import runtime/storage/artifact ownership, or import
  executor migration

Latest closeout update:

- **backup/export/restore import public success contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_import_success_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_import_success_contracts.py tests/api/test_backup_router.py -k 'trigger_import or import_success'`
    (`2 passed, 33 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_import_success_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell import_success --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “canonical Python-owned import success
  contract freeze + Rust parity catalog only; no route/runtime/storage
  ownership cutover”
- current branch now has:
  - a shared fixture freezing one canonical successful
    `POST /api/v1/data/import` response
  - a focused Python contract test asserting the canonical public import
    success response matches that shared truth source
  - a Rust import-success contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/DB write/runtime/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore import public error contract internalization**
- goal: freeze the explicit public error details for Python-owned
  `POST /api/v1/data/import` validation/runtime failures as shared truth
  sources and surface those contracts through the Rust parity catalog without
  changing Python route/db/write/runtime/storage ownership
- still out of scope: direct public route cutover to Rust, import success
  variant expansion, import runtime/storage/artifact ownership, or import
  executor migration

Latest closeout update:

- **backup/export/restore import public error contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_import_error_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_import_error_contracts.py tests/api/test_backup_router.py -k 'trigger_import and (invalid or too_large or import_error)'`
    (`2 passed, 37 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_import_error_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell import_error --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “stable Python-owned import validation error
  contract freeze + Rust parity catalog only; no route/runtime/storage
  ownership cutover”
- current branch now has:
  - a shared fixture freezing only the stable public import validation errors
    (`invalid_archive` / `archive_too_large`)
  - focused Python contract tests asserting those public import validation
    errors match the shared truth source
  - a Rust import-error contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/DB write/runtime/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore restore public error contract internalization**
- goal: freeze the stable public error details for Python-owned
  `POST /api/v1/data/restore` as shared truth sources and surface those
  contracts through the Rust parity catalog without changing Python
  route/db/write/runtime/storage ownership
- still out of scope: direct public route cutover to Rust, restore success
  variant expansion, restore runtime/storage/artifact ownership, or restore
  executor migration

Latest closeout update:

- **backup/export/restore restore public error contract internalization** is
  now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_restore_error_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_restore_error_contracts.py tests/api/test_backup_router.py -k 'trigger_restore_backup_not_found or restore_error'`
    (`2 passed, 36 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_restore_error_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell restore_error --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo fmt --check`
  - `cd rust && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “stable Python-owned restore error contract
  freeze + Rust parity catalog only; no route/runtime/storage ownership
  cutover”
- current branch now has:
  - a shared fixture freezing the stable public restore error
    (`backup_not_found`)
  - a focused Python contract test asserting that public restore error matches
    the shared truth source
  - a Rust restore-error contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/DB write/runtime/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore export download missing-file public error contract internalization**
- goal: freeze the stable `404 Export file not found on disk` detail for
  Python-owned `GET /api/v1/data/export/{job_id}/download` as a shared truth
  source and surface that contract through the Rust parity catalog without
  changing Python route/runtime/storage/artifact ownership
- still out of scope: direct public route cutover to Rust, the dynamic
  not-ready helper detail (`Export not ready, status: ...`), export download
  runtime/storage/artifact ownership, or broader export history/job-status
  cutover work

Latest closeout update:

- **backup/export/restore export download missing-file public error contract internalization**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_export_download_missing_file_error_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_export_download_missing_file_error_contracts.py tests/api/test_backup_router.py -k 'download_export_missing_file or export_download_missing_file'`
    (`2 passed, 36 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_export_download_missing_file_error_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell export_download_missing_file --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “stable Python-owned export download
  missing-file public error contract freeze + Rust parity catalog only; no
  route/runtime/storage/artifact ownership cutover”
- current branch now has:
  - a shared fixture freezing only the stable `404 Export file not found on
    disk` public error
  - a focused Python contract test asserting the public missing-file export
    download error matches that shared truth source
  - a Rust export-download-missing-file contract catalog exposed through parity
    payload for drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/runtime/storage/artifact owner

Next selected executable slice after this closeout:

- **backup/export/restore export download not-ready helper contract internalization**
- goal: freeze the parameterized helper semantic for Python-owned
  `GET /api/v1/data/export/{job_id}/download` non-completed statuses as shared
  truth (`status_code=400`, detail template, and current non-completed
  statuses) and surface that contract through the Rust parity catalog without
  changing Python route/runtime/storage/artifact ownership
- still out of scope: direct public route cutover to Rust, export download
  file-serving/runtime/storage/artifact ownership, or broader export
  history/job-status cutover work

Latest closeout update:

- **backup/export/restore export download not-ready helper contract internalization**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_async_job_export_download_not_ready_contracts.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_async_job_export_download_not_ready_contracts.py tests/api/test_backup_router.py -k 'download_export_not_ready or export_download_not_ready'`
    (`5 passed, 37 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_async_job_export_download_not_ready_contracts.py tests/api/test_backup_router.py`
  - `cd rust && cargo test -p blackbox-api-shell export_download_not_ready --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “Python-owned export download not-ready
  helper semantic freeze + Rust parity catalog only; no
  route/runtime/storage/artifact ownership cutover”
- current branch now has:
  - a shared fixture freezing only the parameterized `400` not-ready helper
    semantic (`detail_template = "Export not ready, status: {status}"` plus
    current non-completed statuses)
  - focused Python contract/API tests asserting the public not-ready export
    download behavior matches that shared truth source
  - a Rust export-download-not-ready helper contract catalog exposed through
    parity payload for drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/runtime/storage/artifact owner

Next selected executable slice after this closeout:

- **backup/export/restore backup list public contract internalization**
- goal: freeze a canonical Python-owned `GET /api/v1/data/backups` response as
  a shared truth source and surface that contract through the Rust parity
  catalog without changing Python route/runtime/storage ownership
- still out of scope: direct public route cutover to Rust, backup listing
  filesystem/storage ownership handoff, backup creation/runtime ownership, or
  broader restore/export execution cutover work

Latest closeout update:

- **backup/export/restore backup list public contract internalization** is now
  treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_backup_list_contracts.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py -k 'list_backups or backup_list'`
    (`2 passed, 85 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “canonical Python-owned backup list public
  contract freeze + Rust parity catalog only; no route/runtime/storage
  ownership cutover”
- current branch now has:
  - a shared fixture freezing one canonical `GET /api/v1/data/backups`
    response
  - focused Python contract/API assertions pointing at that shared truth source
  - a Rust backup-list contract catalog exposed through parity payload for
    drift-safe internal inspection
  - no runtime/helper/router ownership change; Python remains the public
    route/runtime/storage owner

Next selected executable slice after this closeout:

- **backup/export/restore backup list read-only internal lookup/materialization surface**
- goal: add a Rust internal read-only lookup/materialization path for backup
  list so this branch advances from “public contract frozen” to “public
  contract + internal read-path parity”, while keeping Python as the public
  route/runtime/storage owner
- still out of scope: direct public route cutover to Rust, Python
  `/api/v1/data/backups` shadow compare, backup listing storage ownership
  handoff, backup creation/runtime ownership, or broader restore/export
  execution cutover work


Latest closeout update:

- **backup/export/restore backup list read-only internal lookup/materialization surface**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_backup_list_contracts.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py -k 'list_backups or backup_list'`
    (`2 passed, 85 deselected`)
  - `cd backend && uvx ruff check tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`6 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “read-only internal lookup/materialization only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - a Rust filesystem-backed `backup_list_lookup` service that reads only
    `STORAGE_PATH/backups/{user_id}` tarballs and returns sorted backup file
    contracts
  - internal read-only routes `/_internal/backup/list/materialize` and
    `/_internal/backup/list/lookup` that materialize the shared public payload
    shape without changing Python public ownership
  - focused Rust route tests covering canonical materialize output plus
    populated/empty lookup semantics
- owner boundary remains unchanged: Python is still the public
  `GET /api/v1/data/backups` route / runtime / storage owner; Rust owns only
  this internal read-only lookup/materialization surface

Next selected executable slice after this closeout:

- **backup/export/restore backup list Python public read shadow compare**

Latest closeout update:

- **backup/export/restore backup list Python public read shadow compare**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/app/services/rust_candidate_write.py backend/tests/contracts/test_backup_list_contracts.py backend/tests/api/test_backup_router.py backend/tests/unit/services/test_backup_service.py backend/tests/unit/services/test_rust_candidate_write.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py tests/unit/services/test_rust_candidate_write.py -k 'backup_list or list_backups or candidate_write_shadow_compare'`
    (`22 passed, 80 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/api/test_backup_router.py tests/unit/services/test_backup_service.py tests/unit/services/test_rust_candidate_write.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`6 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “Python public owner + Rust shadow compare only; no route/runtime/storage owner overclaim”
- current branch now has:
  - a Python backup-list candidate-write helper that calls Rust internal
    `/_internal/backup/list/lookup` and rejects non-object / transport failures
    as explicit gateway errors
  - candidate-write shadow compare on public `GET /api/v1/data/backups` that
    returns Python truth on parity match and raises explicit `502` on transport,
    validation, or payload mismatch
  - focused API/unit tests locking parity match + transport + validation +
    mismatch behavior with no silent fallback
- owner boundary remains unchanged: Python is still the public
  `GET /api/v1/data/backups` route / runtime / storage owner; Rust remains only
  the internal backup-list lookup shadow source

Next selected executable slice after this closeout:

- **backup/export/restore backup list shadow compare public/internal evidence split**
- goal: keep public `502` payload minimal while moving richer validation /
  mismatch / transport evidence into internal operator telemetry for backup list
  shadow compare, matching the established job-status/export-history pattern
- still out of scope: direct public route cutover to Rust, backup listing
  storage ownership handoff, backup creation/runtime ownership, or broader
  restore/export execution cutover work

- goal: keep Python as the public `/api/v1/data/backups` owner while allowing
  candidate-write mode to shadow-call the Rust internal backup-list lookup and
  surface explicit compare failures with no silent fallback
- still out of scope: direct public route cutover to Rust, backup listing
  storage ownership handoff, backup creation/runtime ownership, or broader
  restore/export execution cutover work

Latest closeout update:

- **backup/export/restore backup list shadow compare operator evidence telemetry**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_backup_list_shadow_event_contracts.py backend/tests/unit/services/test_backup_list_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py -k 'backup_list or list_backups or candidate_write_shadow_compare'`
    (`29 passed, 80 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`6 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “backup-list shadow compare operator telemetry only; Python remains the public route/runtime/storage owner and Rust remains only the internal lookup shadow source”
- current branch now has:
  - stable backup-list `shadow_event` envelopes carrying `event_name`, `schema_version`, `user_id`, `reason_code`, `public_detail`, and `internal_detail`
  - public `502` detail still limited to minimal failure semantics while richer transport / validation / mismatch evidence stays internal-only
  - top-level event fixture + contract/helper coverage already materially covering the envelope field set / schema guard surface

Next selected executable slice after this closeout:

- **backup/export/restore backup list shadow compare internal-detail schema guard**
- goal: freeze transport / validation / mismatch `internal_detail` families and nested item key schema without changing top-level telemetry, public behavior, or ownership boundaries
- still out of scope: direct public route cutover to Rust, backup listing storage ownership handoff, backup creation/runtime ownership, or broader restore/export execution cutover work

Latest closeout update:

- **backup/export/restore backup list shadow compare internal-detail schema guard**
  is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_backup_list_shadow_event_detail_contracts.py backend/tests/contracts/test_backup_list_shadow_event_contracts.py backend/tests/unit/services/test_backup_list_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_shadow_event_detail_contracts.py tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py -k 'backup_list or list_backups or candidate_write_shadow_compare'`
    (`32 passed, 80 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_backup_list_shadow_event_detail_contracts.py tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`6 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “family-level internal-detail schema only; Python remains the public route/runtime/storage owner”
- current branch now has:
  - truth-source fixture `backend/tests/fixtures/rust_parity/backup_list_shadow_event_detail_contracts.json` freezing transport / validation / mismatch required keys
  - focused contract tests locking each detail family required keys plus validation / mismatch nested item key schema and deterministic first-item samples
  - no change to public `502` body, top-level `shadow_event` envelope, or Python/Rust ownership boundary

Latest closeout update:

- **backup/export/restore backup list shadow compare contract lane closeout** is now treated as closed
- fresh verification:
  - backup-list contract-map verification script passed
  - backup-list closeout verification script passed
  - `python -m py_compile backend/app/routers/backup.py backend/tests/contracts/test_backup_list_shadow_contract_map_contracts.py backend/tests/contracts/test_backup_list_shadow_truncation_contracts.py backend/tests/contracts/test_backup_list_shadow_event_detail_contracts.py backend/tests/contracts/test_backup_list_shadow_event_contracts.py backend/tests/unit/services/test_backup_list_shadow_event_contract.py backend/tests/api/test_backup_router.py`
  - `cd backend && .venv/bin/pytest -W error::RuntimeWarning tests/contracts/test_backup_list_shadow_contract_map_contracts.py tests/contracts/test_backup_list_shadow_truncation_contracts.py tests/contracts/test_backup_list_shadow_event_detail_contracts.py tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py -k 'backup_list or list_backups or candidate_write_shadow_compare'`
    (`38 passed, 80 deselected`)
  - `cd backend && uvx ruff check app/routers/backup.py app/services/rust_candidate_write.py tests/contracts/test_backup_list_shadow_contract_map_contracts.py tests/contracts/test_backup_list_shadow_truncation_contracts.py tests/contracts/test_backup_list_shadow_event_detail_contracts.py tests/contracts/test_backup_list_shadow_event_contracts.py tests/unit/services/test_backup_list_shadow_event_contract.py tests/api/test_backup_router.py tests/unit/services/test_rust_candidate_write.py tests/contracts/test_backup_list_contracts.py tests/unit/services/test_backup_service.py`
  - `cd rust && cargo test -p blackbox-api-shell backup_list --quiet`
    (`6 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `(cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings) && git diff --check`
- architect verdict: APPROVED for “backup-list shadow compare contract-hardening lane closed for now; Python remains the public route/runtime/storage owner”
- current branch now has:
  - explicit contract layers covering public/internal evidence split, operator telemetry envelope, internal-detail families, nested item schema/semantic samples, truncation semantics, contract map, contract-map drift guard, and stop-line closeout
  - no change to public `502` body, top-level `shadow_event` boundary, or Python/Rust ownership chain
  - a clear stop line that future work should move to a new capability / ownership question rather than more low-yield backup-list micro-guards

Next selected executable slice after this closeout:

- **memory_rebuild runtime/control-plane owner-boundary re-evaluation**
- goal: choose the next real capability/ownership handoff after the closed backup-list contract lane, starting with the Python-owned advisory lock / active-conflict / `AsyncJob` create + TaskIQ enqueue boundary around memory rebuild and deciding whether it remains explicitly Python-owned or needs a new Rust handoff slice
- still out of scope: overclaiming full Rust `memory_rebuild` executor migration, cron ownership, media/admin cutover, or any public route cutover without a new bounded plan

Latest closeout update:

- **memory_rebuild runtime/control-plane owner-boundary re-evaluation** is now
  treated as closed
- fresh verification:
  - backend focused pytest full memory_rebuild contract slice (`66 passed`)
  - backend focused pytest owner-boundary suite (`30 passed, 6 deselected`)
  - `python -m py_compile backend/app/routers/memory.py backend/tests/api/test_memory_rebuild.py backend/tests/contracts/test_async_job_memory_rebuild_cancelled_contracts.py backend/tests/unit/services/test_rust_candidate_write.py`
  - `cd backend && uvx ruff check app/routers/memory.py tests/api/test_memory_rebuild.py tests/contracts/test_async_job_memory_rebuild_cancelled_contracts.py tests/unit/services/test_rust_candidate_write.py`
  - `cd rust && cargo test -p blackbox-api-shell memory_rebuild_ --quiet`
    (`25 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
- architect verdict: APPROVED for “memory_rebuild control-plane/orchestration
  slice closed; Python remains advisory-lock / AsyncJob / TaskIQ / runtime
  owner”
- current branch now has:
  - Rust owning only the internal `memory_rebuild` control-plane read and
    orchestration helper contracts
  - Python still owning advisory lock, active-conflict check, `AsyncJob`
    create, TaskIQ enqueue, final cancellable status write, and worker runtime
  - an explicit stop line that further work should move to a broader
    domain-scoped ownership truth-source question rather than more
    `memory_rebuild` micro-internalization

Next selected executable slice after this closeout:

- **domain-scoped runtime ownership truth source**
- goal: freeze the current hybrid candidate-write ownership into a shared truth
  source so internal runtime/parity surfaces stop overclaiming a single global
  Rust write owner and instead explicitly show which domains remain Python-owned
  (for example `memory_rebuild` runtime) versus Rust-owned narrow candidate
  domains
- still out of scope: changing any actual route owner, DB write owner, job
  emitter owner, scheduler owner, storage/artifact owner, or claiming deploy
  split / full Phase 4 runtime cutover

Latest closeout update:

- **domain-scoped runtime ownership truth source** is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_runtime_domain_ownership_contracts.py`
  - `cd backend && .venv/bin/pytest tests/contracts/test_runtime_domain_ownership_contracts.py tests/api/test_memory_rebuild.py tests/contracts/test_async_job_memory_rebuild_active_contracts.py tests/contracts/test_async_job_memory_rebuild_cancelled_contracts.py tests/contracts/test_async_job_memory_rebuild_error_contracts.py tests/contracts/test_async_job_memory_rebuild_estimate_contracts.py tests/contracts/test_async_job_memory_rebuild_http_error_contracts.py tests/contracts/test_async_job_memory_rebuild_payload_contracts.py tests/contracts/test_async_job_memory_rebuild_start_contracts.py tests/unit/services/test_rust_candidate_write.py -q`
    (`69 passed`)
  - `cd backend && uvx ruff check tests/contracts/test_runtime_domain_ownership_contracts.py`
  - `cd rust && cargo test -p blackbox-api-shell runtime_domain_ownership --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell router_serves_internal_runtime_state --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell router_serves_internal_parity_contracts --quiet`
    (`1 passed`)
  - `cd rust && cargo test -p blackbox-api-shell runtime_state_payload --quiet`
    (`2 passed`)
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
    (`1 passed`)
  - `cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “hybrid ownership truth source only; no
  actual route / DB write / job emitter / scheduler / storage owner change”
- current branch now has:
  - a shared truth-source fixture freezing the current hybrid candidate-write
    ownership surfaces
  - `/_internal/runtime-state` now reporting `write_owner = hybrid` in
    `candidate_write` mode plus explicit ownership surfaces instead of
    overclaiming a single Rust owner
  - `/_internal/parity-contracts` exposing the same domain-scoped ownership
    catalog so `memory_rebuild_control_plane = rust` and
    `memory_rebuild_runtime = python` remain explicit

Next selected executable slice after this closeout:

- **hybrid candidate domains owner-chain proof**
- goal: freeze the currently implemented candidate domains into a machine-readable
  truth source that makes traffic owner, DB write owner, job emitter owner,
  scheduler owner, rollback target, and scope notes explicit for each live
  hybrid candidate domain
- still out of scope: any new production cutover, deploy split bypass, scheduler
  migration, storage/artifact ownership handoff, or broader Phase 4 runtime
  transfer

Latest closeout update:

- **hybrid candidate domains owner-chain proof** is now treated as closed
- fresh verification:
  - `python -m py_compile backend/tests/contracts/test_hybrid_candidate_domain_owner_chain_contracts.py`
  - `cd backend && .venv/bin/pytest tests/contracts/test_hybrid_candidate_domain_owner_chain_contracts.py -q`
  - `cd backend && uvx ruff check tests/contracts/test_hybrid_candidate_domain_owner_chain_contracts.py`
  - `cd rust && cargo test -p blackbox-api-shell hybrid_candidate_domain_owner_chain --quiet`
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
  - `cd rust && cargo check -p blackbox-api-shell --quiet && cargo fmt --check && cargo clippy -p blackbox-api-shell -- -D warnings`
  - `git diff --check`
- architect verdict: APPROVED for “owner-chain proof only; no actual route / DB
  write / job emitter / scheduler / rollback owner cutover claim”
- current branch now has:
  - a shared truth-source fixture freezing the three currently implemented
    hybrid candidate domains into a machine-readable owner-chain proof
  - `/_internal/parity-contracts` exposing that owner-chain proof alongside the
    broader domain-scoped runtime ownership catalog
  - `route-owner-manifest-v0` / `README` semantics now mirrored in a testable
    artifact without promoting the current hybrid snapshot into a real cutover
- this slice remains documentation-of-current-ownership only:
  - `chat_message_stream` traffic still lands on Python while write-producing
    internals delegate to Rust
  - `token_usage_ledger` read API remains Python while write delegation goes
    through Rust candidate-write internals
  - `memory_writeback` still keeps Python as rollback target and retains the
    out-of-scope finalize / auto-fill follow-up boundary

Next selected executable slice after this closeout:

- **memory_writeback finalize owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff inside the already-live
  `memory_writeback` candidate domain by grounding whether the remaining Python
  finalize follow-up (`auto_filling` / final `done` shaping) should stay
  explicitly Python-owned or move behind a narrower Rust-owned post-execute
  slice
- still out of scope: any public route cutover, token-usage read API migration,
  broader memory admin / rebuild cutover, scheduler ownership transfer,
  storage/artifact ownership handoff, or full Phase 4 runtime completion

Latest closeout update:

- **memory_writeback finalize owner-boundary re-evaluation** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/services/rag/writeback.py backend/app/services/rust_candidate_write.py backend/tests/unit/rag/test_writeback.py`
  - `cd backend && uvx ruff check app/services/rag/writeback.py app/services/rust_candidate_write.py tests/unit/rag/test_writeback.py`
  - `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py -k 'memory_writeback_finalize_task or memory_writeback_candidate_write' -q`
    (`7 passed`)
  - `cd rust && cargo test -p blackbox-api-shell memory_writeback_finalize_payload_targets_python_finalize_task --quiet`
  - `cd rust && cargo test -p blackbox-api-shell memory_writeback_execute_payload_uses_rust_worker_task_name --quiet`
  - `git diff --check`
- architect verdict: APPROVED for “memory_writeback finalize follow-up remains
  explicitly Python-owned; Rust owns enqueue + dedicated dequeue/execute core
  only, and this slice should close with a stop line rather than overclaim a
  full memory_writeback cutover”
- current branch now has:
  - Rust worker now closes terminal skipped/error statuses directly and hands
    only the remaining `ok` / `partial_error` follow-up subset back to Python
    TaskIQ when table-fill semantics are still required
  - Python `memory_writeback_finalize_task(...)` remaining the owner of
    `auto_filling` and final result shaping for statuses that still require
    Python-side auto-fill follow-up
  - `backend/app/services/rag/writeback.py` cleaned so the candidate-write
    early return no longer leaves dead Python fallback branches below it,
    making the owner boundary explicit in code instead of half-dead dual-path
    scaffolding
- this slice remains explicit boundary clarification only:
  - no public route cutover
  - no Rust finalize-follow-up migration
  - no table-fill / auto-fill orchestration migration

Next selected executable slice after this closeout:

- **export/restore trigger owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff around the Python-owned
  `POST /api/v1/data/export` and `POST /api/v1/data/restore` trigger paths by
  grounding whether `AsyncJob` create + TaskIQ enqueue + task-runtime handoff
  should stay explicitly Python-owned while export/restore runtime and
  storage/artifact ownership remain in Python, or whether a narrower Rust
  pre-enqueue orchestration slice is warranted
- still out of scope: export/restore worker runtime migration, backup creation
  or cron ownership, storage/artifact ownership handoff, download/history/job
  status contract work, or any public route cutover

Latest closeout update:

- **export/restore trigger owner-boundary re-evaluation** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/app/services/backup.py`
  - `cd backend && uvx ruff check app/routers/backup.py app/services/backup.py tests/api/test_backup_router.py tests/contracts/test_async_job_export_start_contracts.py tests/contracts/test_async_job_restore_start_contracts.py tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest tests/api/test_backup_router.py tests/contracts/test_async_job_export_start_contracts.py tests/contracts/test_async_job_restore_start_contracts.py tests/unit/services/test_backup_service.py -k 'trigger_export or trigger_restore or export_start or restore_start or export_failure_message or public_job' -q`
    (`9 passed`)
  - `cd rust && cargo test -p blackbox-api-shell export_start --quiet`
  - `cd rust && cargo test -p blackbox-api-shell restore_start --quiet`
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
  - `git diff --check`
- architect verdict: APPROVED for “export/restore trigger paths remain
  explicitly Python-owned: Python still owns AsyncJob create, TaskIQ enqueue,
  and task-runtime handoff, while Rust holds only start-response contract
  catalogs and parity payload exposure; this slice should close with a stop
  line rather than overclaim an owner handoff”
- current branch now has:
  - explicit evidence that `trigger_export` / `trigger_restore` still create
    `AsyncJob` rows and call Python TaskIQ tasks from the Python router layer
  - explicit evidence that `export_user_task` / `restore_user_task` still own
    runtime status transitions and handoff into Python export/archive and
    restore/import machinery
  - `backend/app/services/backup.py` simplified into a compatibility re-export
    surface instead of keeping a large set of dead direct imports, while
    preserving the existing symbol contract used by router/tests
- this slice remains explicit boundary clarification only:
  - no trigger cutover to Rust
  - no worker runtime migration
  - no storage/artifact ownership handoff

Next selected executable slice after this closeout:

- **export/restore runtime-storage owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff behind the now-closed
  Python-owned trigger layer by grounding whether `export_user_task` /
  `restore_user_task` runtime ownership, archive writing/extraction, cleanup,
  and artifact visibility should remain explicitly Python-owned until the
  storage migration ADR gate is satisfied, or whether there is a narrower
  Rust-owned runtime slice that does not violate the single-owner artifact rule
- still out of scope: public route cutover, trigger-layer orchestration
  migration, backup creation / cron ownership, download/history/job-status
  contract expansion, or any artifact owner cutover without storage ADR

Latest closeout update:

- **export/restore runtime-storage owner-boundary re-evaluation** is now
  treated as closed
- fresh verification:
  - `python -m py_compile backend/app/routers/backup.py backend/app/services/backup.py`
  - `cd backend && uvx ruff check app/routers/backup.py app/services/backup.py tests/api/test_backup_router.py tests/contracts/test_async_job_export_start_contracts.py tests/contracts/test_async_job_restore_start_contracts.py tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest tests/api/test_backup_router.py tests/contracts/test_async_job_export_start_contracts.py tests/contracts/test_async_job_restore_start_contracts.py tests/unit/services/test_backup_service.py -k 'trigger_export or trigger_restore or export_start or restore_start or export_failure_message or public_job' -q`
    (`9 passed`)
  - `cd rust && cargo test -p blackbox-api-shell export_start --quiet`
  - `cd rust && cargo test -p blackbox-api-shell restore_start --quiet`
  - `cd rust && cargo test -p blackbox-api-shell parity_contracts_payload --quiet`
  - `git diff --check`
- architect verdict: APPROVED for “export/restore runtime and
  storage/artifact boundaries remain explicitly Python-owned: Python still owns
  broker-task runtime, archive write/read, uploads extraction, cleanup,
  artifact visibility, and restore/import status closeout, while the narrow
  post-import vectors-only rebuild follow-up can still be reduced separately
  without overclaiming a Rust runtime/storage owner handoff”
- current branch now has:
  - explicit evidence that `export_user_task` / `restore_user_task` still own
    runtime status transitions and are the only live runtime bridge into export
    archive / restore import execution
  - explicit evidence that archive path resolution, archive write/read, uploads
    extraction, cleanup, and artifact visibility all remain in Python helpers
    and are still tied to the storage/artifact Python owner chain
  - a later narrow follow-up may still reduce the post-import vectors-only
    rebuild enqueue loop without changing archive/storage ownership, public
    `/api/v1/data`, or restore/import status closeout ownership
  - a smaller `backup.py` compatibility surface that preserves legacy
    symbol imports for routers/tests while making its real ownership boundary
    easier to inspect
- this slice remains explicit boundary clarification only:
  - no export/restore runtime migration to Rust
  - no artifact/storage owner handoff
  - no trigger-layer or public route cutover

Next selected executable slice after this closeout:

- **backup/restore post-import vectors-only rebuild follow-up owner reduction**
- goal: move only the post-import / post-restore vectors-only rebuild enqueue
  loop and warning aggregation behind `enqueue_vector_rebuilds(...)` to a Rust
  internal helper, while keeping archive/storage ownership, public
  `/api/v1/data`, restore/import status closeout, and broader backup/export/restore
  runtime ownership explicitly Python-owned
- still out of scope: archive read/write ownership, uploads extraction, import
  or restore job closeout migration, backup cron ownership, public route
  cutover, or any storage/artifact handoff

Latest closeout update:

- **backup/restore post-import vectors-only rebuild follow-up owner reduction**
  is now treated as landed
- fresh verification:
  - `python -m py_compile backend/app/services/backup_restore.py backend/app/services/rust_candidate_write.py backend/tests/unit/services/test_backup_restore_service.py backend/tests/unit/services/test_backup_service.py backend/tests/contracts/test_runtime_domain_ownership_contracts.py`
  - `cd backend && uvx ruff check app/services/backup_restore.py app/services/rust_candidate_write.py tests/unit/services/test_backup_restore_service.py tests/unit/services/test_backup_service.py tests/contracts/test_runtime_domain_ownership_contracts.py`
  - `cd backend && .venv/bin/pytest tests/unit/services/test_backup_restore_service.py tests/unit/services/test_backup_service.py tests/contracts/test_runtime_domain_ownership_contracts.py -q`
  - `cd rust && cargo check -p blackbox-api-shell --quiet`
  - `cd rust && cargo test -p blackbox-api-shell enqueue_backup_restore_vector_rebuilds --quiet`
  - `cd rust && cargo test -p blackbox-api-shell backup_restore_vector_rebuilds --quiet`
  - `git diff --check`
- current branch now has:
  - `backend/app/services/backup_restore.py` no longer loops per character
    through Python-side candidate-write orchestration when `candidate_write` is
    enabled; it now delegates the deduplicated vectors-only rebuild enqueue and
    warning aggregation to a single Rust internal helper
  - `rust/crates/api-shell/src/candidate_write.rs` now owns the narrow
    batch enqueue semantics for this post-import / post-restore follow-up by
    reusing the existing vectors-mode `memory_rebuild_runtime` Rust anchor
  - ownership truth now records this as `backup_restore_vector_rebuild_followup`
    only; archive read/write, uploads extraction, restore/import status
    closeout, public `/api/v1/data`, and storage/artifact rollback all remain
    Python-owned
- this slice remains narrow and non-claiming:
  - no backup/export/restore runtime handoff
  - no storage/artifact ownership handoff
  - no public `/api/v1/data` cutover
  - no Python retirement

Next selected executable slice after this closeout:

- **backup creation / cron owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff around
  `backup_user_task` / `backup_cron_task` by grounding whether backup creation,
  backup artifact cleanup, and scheduler-triggered backup runtime must remain
  explicitly Python-owned until both the storage migration ADR and cron/scheduler
  gates are satisfied, or whether there is any narrower Rust-owned pre-artifact
  slice worth opening
- still out of scope: backup artifact owner cutover, scheduler owner transfer,
  public backup route cutover, export/restore runtime migration, or any storage
  owner change without ADR approval

Latest closeout update:

- **backup creation / cron owner-boundary re-evaluation** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/services/backup.py backend/app/taskiq_scheduler.py`
  - `cd backend && uvx ruff check app/services/backup.py tests/unit/services/test_backup_service.py`
  - `cd backend && .venv/bin/pytest tests/unit/services/test_backup_service.py -k 'TestCleanupOldBackups or TestCleanupOldExports or backup_date_from_filename' -q`
    (`6 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “backup creation and cron boundaries remain
  explicitly Python-owned: Python still owns broker-task runtime, backup
  artifact creation/cleanup, and scheduler wiring, so this slice should close
  with a stop line rather than overclaim a Rust backup-runtime or cron owner
  handoff”
- current branch now has:
  - explicit evidence that `backup_user_task` / `backup_cron_task` still own
    the live runtime path into backup artifact creation and cleanup
  - explicit evidence that `create_backup(...)` and `cleanup_old_backups(...)`
    still form a Python-owned backup artifact chain
  - explicit evidence that TaskIQ scheduler wiring remains attached to the
    Python broker instead of any Rust runtime lane
- this slice remains explicit boundary clarification only:
  - no backup runtime migration to Rust
  - no backup artifact owner handoff
  - no scheduler owner transfer

Later Phase E follow-up (current repo truth):

- public `POST /api/v1/data/backup` exact-match trigger can now land on Rust
- `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in
  `candidate_write` mode
- backup artifact creation/cleanup/storage owner chain and scheduler wiring
  remain Python-owned / Python-gated
- still no backup artifact owner handoff, no scheduler owner transfer, and no Phase 5 proof

Next selected executable slice after this closeout:

- **moments/diary cron owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff around the scheduled
  `moment_cron_task` and `diary_cron_task` lanes by grounding whether their
  cron evaluation, auto-post/auto-generation semantics, and scheduler-triggered
  runtime must remain explicitly Python-owned until the cron/scheduler gate is
  satisfied, or whether there is any narrower Rust-owned pre-generation slice
  worth opening
- still out of scope: full scheduler owner transfer, moments/diary public route
  cutover, auto-post generation migration, or any broader cron-runtime handoff
  without the job-semantics gate

Latest closeout update:

- **moments/diary cron owner-boundary re-evaluation** is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/services/moments.py backend/app/services/diary.py backend/app/taskiq_scheduler.py`
  - `cd backend && uvx ruff check app/services/moments.py app/services/diary.py app/taskiq_scheduler.py`
  - `git diff --check`
- architect verdict: APPROVED for "moments/diary cron boundaries remain explicitly Python-owned: Python still owns scheduled task execution, cron evaluation, auto-post/auto-generation semantics, and scheduler wiring, so this slice should close with a stop line rather than overclaim a Rust cron-runtime handoff"
- current branch now has:
  - explicit evidence that `moment_cron_task` remains a Python `@broker.task(schedule=[{"cron": "* * * * *"}])` lane that evaluates users/characters and publishes minute-driven results from Python runtime code
  - explicit evidence that `diary_cron_task` remains a Python `@broker.task(schedule=[{"cron": "* * * * *"}])` lane that owns timezone-aware fixed-time evaluation and diary auto-generation dispatch from Python runtime code
  - explicit evidence that `TaskiqScheduler` remains wired directly to the Python broker, so scheduled execution still terminates in the Python cron runtime lane rather than any Rust scheduler/runtime surface
  - explicit evidence that `route-owner-manifest-v0.md` still excludes full cron runtime and labels moments/diary cron domains as Python-owned until the cron/scheduler gate is satisfied
- this slice remains explicit boundary clarification only:
  - no moments cron runtime migration to Rust
  - no diary cron runtime migration to Rust
  - no scheduler owner transfer
  - no auto-post or auto-generation handoff

Next selected executable slice after this closeout:

- **media/image pipeline owner-boundary re-evaluation**
- goal: choose the next real owner/capability handoff around detached image jobs, generated media storage, and `/api/v1/media` runtime by grounding whether AsyncJob state transitions, `MediaAsset` persistence, `MessageMedia` linking, and upload/serve/delete storage semantics must remain explicitly Python-owned until the storage/job-semantics gates are satisfied, or whether there is any narrower Rust-owned pre-storage or contract-only slice worth opening
- still out of scope: public media route cutover, generated-image storage owner transfer, chat image execution migration, or any broader async-job/storage runtime handoff without the storage ADR and single-owner artifact proof

Latest closeout update:

- **media/image pipeline owner-boundary re-evaluation** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/services/chat.py backend/app/services/image_gen.py backend/app/routers/media.py backend/app/services/media.py backend/app/models/media.py`
  - `cd backend && uvx ruff check app/services/chat.py app/services/image_gen.py app/routers/media.py app/services/media.py tests/api/test_media_router.py tests/contracts/test_async_job_image_retry_contracts.py tests/contracts/test_chat_image_job_contracts.py`
  - `cd backend && .venv/bin/pytest tests/api/test_media_router.py tests/contracts/test_async_job_image_retry_contracts.py tests/contracts/test_chat_image_job_contracts.py -q`
  - `cd backend && .venv/bin/pytest tests/contracts/test_chat_sse_contracts.py -k 'image_job' -q`
  - `git diff --check`
- architect verdict: APPROVED for “media/image pipeline boundaries remain
  explicitly Python-owned: chat image tag job create/execute, `AsyncJob`
  state transitions, `MediaAsset`/`MessageMedia` persistence, and
  `/api/v1/media` upload/serve/delete plus local storage helpers are still
  owned by Python runtime, so this slice should close with a stop line rather
  than overclaim a Rust owner handoff”
- current branch now has:
  - explicit evidence that chat image tag handling still stays on the Python
    lane: `process_image_tags(...)` creates `AsyncJob` rows in Python,
    `candidate_write` content delegation is explicitly disabled when
    `image_jobs` exist, and Python emits `image_job` SSE events around
    `execute_image_job(...)`
  - explicit evidence that image job runtime ownership is still Python:
    `execute_image_job(...)` performs `pending/running/completed/failed`
    transitions, generated-image storage, `MediaAsset` persistence, and
    `MessageMedia` linking without any Rust handoff point
  - explicit evidence that `/api/v1/media` upload/list/serve/delete and local
    storage helpers remain fully Python-owned, including MIME validation,
    checksum/dimension derivation, path-boundary enforcement, file save/delete,
    and `FileResponse` serving
  - explicit evidence that the current API/contract/E2E tests freeze Python
    behavior and event envelopes only, not any Rust owner transfer; even the
    generated job result URL still should not be treated as a migration-ready
    frozen public contract
- this slice remains explicit boundary clarification only:
  - no image job runtime migration to Rust
  - no `MediaAsset` / `MessageMedia` owner handoff
  - no generated-image storage owner transfer
  - no public media route cutover

Next selected executable slice after this closeout:

- **chat image pre-storage trigger contract-only slice**
- goal: choose whether `image###(...)###` parsing, placeholder writeback, and
  `image_job` SSE event envelopes can be frozen as a Rust-visible
  contract-only pre-storage boundary while `AsyncJob` create/execute,
  `MediaAsset` / `MessageMedia`, and file storage remain explicitly
  Python-owned
- still out of scope: `AsyncJob` create/execute migration, provider/image
  adapter migration, `MediaAsset` storage owner transfer, media route cutover,
  or any broader generated-image artifact/runtime handoff without the storage
  ADR and single-owner artifact proof

Latest closeout update:

- **chat image pre-storage trigger contract-only slice** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/services/chat.py backend/app/services/image_gen.py backend/tests/contracts/test_chat_sse_contracts.py`
  - `cd backend && uvx ruff check app/services/chat.py app/services/image_gen.py tests/contracts/test_chat_image_job_contracts.py tests/contracts/test_chat_sse_contracts.py tests/contracts/chat_contract_test_support.py`
  - `cd backend && .venv/bin/pytest tests/contracts/test_chat_image_job_contracts.py tests/contracts/test_chat_sse_contracts.py -k 'image_job' -q`
  - `cd rust && cargo test -p blackbox-chat-shadow --test image_job_contracts --quiet`
  - `git diff --check`
- architect verdict: APPROVED for “chat image pre-storage trigger is at most a
  contract-only/shared-truth surface; once `image_jobs` exist,
  candidate-write content delegation explicitly exits, while `AsyncJob`
  create/execute, `MediaAsset`/`MessageMedia` persistence, and generated image
  storage all remain Python-owned, so this slice should close with a stop line
  rather than overclaim a Rust runtime handoff”
- current branch now has:
  - explicit evidence that `image_jobs` disable candidate-write content
    delegation: `stream_chat_response(...)` now has shared-truth regression
    coverage proving candidate-write still owns `message_start` /
    `prompt_inspect` / token-usage writes but does not own the image placeholder
    or `image_job` runtime path once image tags are present
  - explicit evidence that Python and Rust now share the same
    `chat_image_job_contracts.json` truth-source for image-job transcript,
    status vocabulary, and candidate-write stop-line expectations, while those
    tests still remain contract-only and do not execute any Rust image runtime
  - explicit evidence that the shared success payload subset is now aligned to
    the Python runtime/public media payload keys (`media_asset_id` / `url`),
    so the success-payload naming drift is now closed and retained only as a
    closeout record rather than a future executable slice
- this slice remains explicit boundary clarification only:
  - no Rust ownership of image placeholder / `image_job` runtime execution
  - no `AsyncJob` create/execute migration
  - no `MediaAsset` / `MessageMedia` owner handoff
  - no generated-image storage or public media contract handoff

Next selected executable slice after this closeout:

- **table-fill / auto-fill orchestration owner-boundary re-evaluation**
- goal: choose whether `auto_fill_if_due(...)`, `apply_fill_instructions(...)`,
  and the broader table-fill / auto-fill orchestration lane must remain
  explicitly Python-owned even after Rust `text-generate` integration, or
  whether there is any narrower bounded post-generate slice worth opening
- still out of scope: Rust text-generation primitives already inside the
  approved candidate-write lane, any table-fill public route cutover, schema /
  storage ownership handoff, scheduler ownership transfer, or a broader
  product-logic migration beyond table-fill application / auto-fill
  orchestration

Latest closeout update:

- **table-fill / auto-fill orchestration owner-boundary re-evaluation** is now
  treated as closed
- fresh verification:
  - `python -m py_compile backend/app/services/table_fill.py backend/app/services/rag/writeback.py backend/tests/unit/services/test_table_fill_autofill.py backend/tests/unit/rag/test_writeback.py`
  - `cd backend && uvx ruff check app/services/table_fill.py app/services/rag/writeback.py tests/unit/services/test_table_fill_autofill.py tests/unit/rag/test_writeback.py`
  - `cd backend && .venv/bin/pytest tests/unit/services/test_table_fill_autofill.py tests/unit/rag/test_writeback.py -k 'auto_fill_if_due or apply_fill_instructions or memory_writeback_finalize_task' -q`
    (`6 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “table-fill / auto-fill orchestration remains
  explicitly Python-owned: Rust currently owns only the generate-adjacent
  `text-generate` primitive, while Python still owns trigger gating, record
  mutation, typed-field / source-message propagation, audit logging, and the
  `memory_writeback_finalize_task(...)` follow-up, so this slice should close
  with a stop line rather than overclaim a narrower Rust handoff”
- current branch now has:
  - explicit evidence that `generate_fill_instructions(...)` only reuses Rust
    `text-generate` transport in `candidate_write` mode, while prompt
    assembly, user-context loading, response parsing, and token-usage
    recording all stay on the Python truth-source path
  - explicit evidence that `apply_fill_instructions(...)` still owns
    create/update/delete mutation semantics, typed-field extraction /
    chat-summary metadata merge, source-message propagation, and audit-log
    writes in Python
  - explicit evidence that `memory_writeback_finalize_task(...)` still owns
    Python-side `auto_filling` progress, local `auto_fill_if_due(...)`
    follow-up, and final result shaping only for the subset of execute results
    that still require Python-side table-fill semantics after the Rust execute
    core returns
  - a small owner-boundary cleanup in `table_fill.py` that moved the
    `datetime` import/annotation to module scope, removing a pre-existing
    focused `ruff` blocker without changing runtime behavior
- this slice remains explicit boundary clarification only:
  - no Rust table-fill application migration
  - no Rust auto-fill orchestration migration
  - no public table-fill / auto-fill route cutover
  - no scheduler, schema, or storage owner handoff

Next selected executable slice after this closeout:

- **long-tail CRUD owner-boundary re-evaluation**
- goal: choose whether the remaining low-value Python-only CRUD domains
  (`/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`,
  `/api/v1/prompts`, `/api/v1/prompt-schemes`,
  `/api/v1/model-presets`, `/api/v1/settings/models`) should stay explicitly
  Python-owned after the single-route `/api/v1/error-reports` create is now a
  separate exact-match Rust hybrid exception, or whether there is any narrower
  bounded Rust pre-runtime / contract-only slice worth opening
- still out of scope: admin cutover, new Rust CRUD implementations, public
  route cutover, broader remaining-domain migration, or overclaiming unrelated
  Rust helper/read-path code as long-tail CRUD ownership transfer

Latest closeout update:

- **long-tail CRUD owner-boundary re-evaluation** is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/main.py backend/app/routers/characters.py backend/app/routers/calendar.py backend/app/routers/stickers.py backend/app/routers/user_profiles.py backend/app/routers/prompts.py backend/app/routers/prompt_schemes.py backend/app/routers/model_presets.py backend/app/routers/model_config.py backend/app/routers/error_reports.py backend/app/services/character.py backend/app/services/sticker.py backend/app/services/user_profile.py backend/app/services/prompt.py backend/app/services/model_preset.py backend/app/services/model_config.py backend/app/services/error_log.py`
  - `cd backend && uvx ruff check app/main.py app/routers/characters.py app/routers/calendar.py app/routers/stickers.py app/routers/user_profiles.py app/routers/prompts.py app/routers/prompt_schemes.py app/routers/model_presets.py app/routers/model_config.py app/routers/error_reports.py app/services/character.py app/services/sticker.py app/services/user_profile.py app/services/prompt.py app/services/model_preset.py app/services/model_config.py app/services/error_log.py tests/api/test_characters_router.py tests/api/test_calendar_router.py tests/api/test_stickers_router.py tests/api/test_user_profiles_router.py tests/api/test_prompts_router.py tests/api/test_prompt_schemes_router.py tests/api/test_model_presets_router.py tests/api/test_model_config_router.py tests/api/test_error_logs_validation.py`
  - `cd backend && .venv/bin/pytest tests/api/test_characters_router.py tests/api/test_calendar_router.py tests/api/test_stickers_router.py tests/api/test_user_profiles_router.py tests/api/test_prompts_router.py tests/api/test_prompt_schemes_router.py tests/api/test_model_presets_router.py tests/api/test_model_config_router.py tests/api/test_error_logs_validation.py -q`
  - `git diff --check`
- architect verdict: APPROVED for “remaining long-tail CRUD remains explicitly
  Python-owned after exact `/api/v1/error-reports` create moved to a separate
  hybrid row: the remaining combined row still sits on a single Python traffic /
  DB write / job-emitter / storage owner chain, all remaining public routers are
  still mounted directly from Python, and the observed background-task nuance is
  the separate Python error-log cleanup task, so this slice should close with a
  stop line rather than overclaim a Rust CRUD handoff”
- current branch now has:
  - explicit evidence that `backend/app/main.py` still mounts the long-tail
    routers directly on the Python FastAPI app:
    `characters`, `calendar`, `stickers`, `prompts`,
    `prompt_schemes`, `model_presets`, and `model_config`; `error_reports`
    create is now tracked separately as an exact-match hybrid exception
  - explicit evidence that these routers/services still hold real Python
    product logic and persistence rather than thin transport shims:
    character default-scheme binding, calendar anniversary CRUD, sticker
    pack/sticker CRUD plus auto-tag/search, prompt/template/scheme CRUD plus
    render-preview/token estimation, and model preset/settings-model profile
    resolution, while error-report persistence is limited to the separate
    exact-match create exception and does not carry admin cleanup ownership
  - explicit evidence that Rust currently has no matching remaining long-tail
    public route-path handlers, and the remaining Rust hits are only unrelated
    helper/read-path code against shared tables rather than CRUD owner transfer
  - explicit evidence that the only background-task nuance in this bundle is
    Python `cleanup_error_logs_task`, which remains separate from public
    `/api/v1/error-reports` route ownership
- this slice remains explicit boundary clarification only:
  - no Rust long-tail CRUD route cutover beyond the exact error-report create exception
  - no Rust long-tail CRUD runtime migration
  - no public/admin boundary merge
  - no broader remaining-domain migration claim

Next selected executable slice after this closeout:

- **admin owner-boundary re-evaluation**
- goal: keep the newly narrowed `/api/v1/admin*` split explicit: admin
  GET/OPTIONS reads plus the narrow system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH may be gateway-routed to Rust, while residual admin writes,
  authz/audit-write side effects, non-maintenance worker/runtime, scheduler-owned maintenance tasks, and rollback ownership stay
  Python-owned while maintenance cleanup runs through Rust without overclaiming broad admin write/runtime cutover
- still out of scope: long-tail CRUD revisit, new broad Rust admin write implementations,
  admin write/runtime cutover, broader remaining-domain migration, or treating
  provider/runtime helper reads as admin ownership transfer

Latest closeout update:

- **admin owner-boundary re-evaluation** is now treated as closed
- fresh verification:
  - `python -m py_compile backend/app/main.py backend/app/routers/admin.py backend/app/routers/admin_model_presets.py backend/app/routers/admin_model_task_defaults.py backend/app/routers/admin_system_settings.py backend/app/services/admin.py backend/app/services/admin_model_task_default.py backend/app/services/error_log.py backend/app/services/system_settings.py`
  - `cd backend && uvx ruff check app/main.py app/routers/admin.py app/routers/admin_model_presets.py app/routers/admin_model_task_defaults.py app/routers/admin_system_settings.py app/services/admin.py app/services/admin_model_task_default.py app/services/error_log.py app/services/system_settings.py tests/api/test_admin_model_presets_router.py tests/api/test_admin_model_task_defaults_router.py tests/api/test_admin_system_settings_router.py`
  - `cd backend && .venv/bin/pytest tests/api/test_admin_model_presets_router.py tests/api/test_admin_model_task_defaults_router.py tests/api/test_admin_system_settings_router.py -q`
    (`18 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “`/api/v1/admin*` is Rust-owned with no mounted Python admin rollback target for the audited system-settings, stats, users, model-presets, model-task-defaults, audit-logs, error-logs, and cleanup trigger surface: admin read/write traffic for the audited surface and PATCH `/api/v1/admin/system-settings` plus PATCH `/api/v1/admin/model-task-defaults/{task_type}` use Rust gateway exceptions, `backend/app/main.py` no longer mounts the Python admin routers, non-allowed-method fallback to `DEFAULT_API_UPSTREAM` remains only for broad `/api`, and no scheduler, non-maintenance runtime, storage/artifact, admin/auth boundary, broad `/api`, or Python retirement moved, so this slice should close with a stop line rather than overclaim an admin runtime cutover”
- current branch now has:
  - explicit evidence that `backend/app/main.py` no longer mounts
    `admin`, `admin_model_presets`, `admin_model_task_defaults`, and
    `admin_system_settings`; those router files are compatibility/reference only
  - explicit evidence that these routers/services still hold real Python
    authz / audit / secret-management / settings side effects rather than thin
    transport shims: admin user management, audit-log listing, admin model
    preset encryption/decryption/validation, Python fallback for admin task-default mutation, and
    global system-settings persistence
  - explicit evidence that Rust now has gateway-routed `/api/v1/admin` GET/OPTIONS read exceptions plus PATCH `/api/v1/admin/system-settings` and PATCH `/api/v1/admin/model-task-defaults/{task_type}` as narrow assignment exceptions
    for system-settings, stats, users, model presets, model task defaults,
    audit logs, and error logs, while non-allowed-method fallback to `DEFAULT_API_UPSTREAM`
    keeps residual admin writes/runtime ownership Python-owned
  - explicit evidence that PATCH `/api/v1/admin/system-settings` plus PATCH `/api/v1/admin/model-task-defaults/{task_type}` is a narrow Rust assignment exception
  - explicit evidence that the maintenance cleanup nuance is now narrow Rust maintenance-worker ownership below scheduler handoff:
    `/api/v1/admin/error-logs/cleanup` can enqueue through the Rust cleanup
    trigger, `BLACKBOX_RUST_ROLE=maintenance-worker` owns the narrow cleanup
    execution path, and `cleanup_error_logs_task` still exists as
    the compatibility/reference fallback; Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target while non-maintenance job-runtime
    handoff evidence was not completed
  - a small bounded cleanup removing two pre-existing unused imports in
    `backend/app/routers/admin.py` and
    `backend/app/routers/admin_model_task_defaults.py`, with post-cleanup
    focused regression still green
- this slice remains explicit boundary clarification only:
  - no broad Rust admin write/runtime cutover
  - no broad Rust admin runtime transfer beyond maintenance cleanup
  - no admin/auth boundary merge
  - no broader remaining-domain migration claim

Next selected executable slice after this closeout:

- **provider credentials / validation owner-boundary re-evaluation**
- goal: choose whether the remaining Python-owned
  `/api/v1/providers/credentials` compatibility surface and shared
  `validate_api_key(...)` validation lane should stay explicitly Python-owned,
  or whether there is any narrower bounded Rust pre-runtime / contract-only
  slice worth opening without overclaiming a provider/auth cutover
- still out of scope: auth/session compatibility gate, model-preset route
  cutover, broader provider runtime migration, public route cutover, or
  treating shared runtime helper reads as provider-credentials ownership
  transfer

Latest closeout update:

- **provider credentials / validation owner-boundary re-evaluation** is now
  treated as closed
- fresh verification:
  - `python -m py_compile backend/app/main.py backend/app/routers/providers.py backend/app/services/provider_validation.py backend/tests/api/test_providers_router.py backend/tests/contracts/test_provider_validation_contracts.py`
  - `cd backend && uvx ruff check app/main.py app/routers/providers.py app/services/provider_validation.py tests/api/test_providers_router.py tests/contracts/test_provider_validation_contracts.py`
  - `cd backend && .venv/bin/pytest tests/api/test_providers_router.py tests/contracts/test_provider_validation_contracts.py -q`
    (`10 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “`/api/v1/providers/credentials` remains
  explicitly Python-owned for write/validation semantics: the compatibility
  surface now has gateway-routed Rust GET/OPTIONS list/detail read exceptions,
  but credential create/delete/validate, DB writes, validation probing, and
  custom `base_url` production semantics still sit on the Python owner chain.
  The public providers router is still mounted directly on the Python FastAPI
  app, and current Rust route hits outside read-only GET/OPTIONS remain shared
  validation parity / sidecar prep rather than any provider-credentials
  write/validation route ownership transfer, so this slice should close with a
  stop line rather than overclaim a provider/auth cutover”
- current branch now has:
  - explicit evidence that `backend/app/main.py` still mounts `providers.router`
    directly on the Python FastAPI app
  - explicit evidence that `backend/app/routers/providers.py` still holds real
    Python credential CRUD side effects rather than a thin transport shim:
    upsert/list/delete, `encrypt_api_key` / `decrypt_api_key` /
    `make_key_hint`, and `is_valid` persistence all remain in Python
  - explicit evidence that `backend/app/services/provider_validation.py` still
    owns the production validation semantics: official/custom probe selection,
    HTTPS-only enforcement, localhost/private-network blocking, embedded
    credential rejection, and `200`/`401|403`/other status mapping
  - explicit evidence that Rust currently has matching public read-only
    `GET/OPTIONS /api/v1/providers/credentials` list/detail handlers, while
    `POST /api/v1/providers/credentials`, `DELETE
    /api/v1/providers/credentials/{credential_id}`, and `POST
    /api/v1/providers/credentials/{credential_id}/validate` are still not
    gateway-routed and remain write/validation sidecar prep. The remaining Rust
    validation hits are fixture-backed parity helpers in
    `rust/crates/provider-gateway/src/validation.rs` rather than
    write/validation route ownership transfer
  - a small bounded cleanup removing one pre-existing unused import in
    `backend/app/routers/providers.py`, with post-cleanup focused regression
    still green
- this slice remains explicit boundary clarification only:
  - no Rust provider-credentials write/validation route cutover
  - no Rust provider runtime migration
  - no provider/auth boundary merge
  - no broader remaining-domain migration claim

Next selected executable slice after this closeout:

- **auth/session compatibility owner-boundary re-evaluation**
- goal: choose whether the remaining Python-owned `/api/v1/auth` compatibility
  surface should stay explicitly Python-owned until the auth compatibility gate
  is fully grounded, or whether there is any narrower bounded Rust
  contract-only / helper slice worth opening without overclaiming an auth
  cutover
- still out of scope: password-hash format migration, public auth route
  cutover, schema ownership transfer, broader admin/provider migration, or
  treating read-only compatibility notes as auth ownership transfer

Latest closeout update:

- **auth/session compatibility owner-boundary re-evaluation** is now treated as
  closed
- fresh verification:
  - `python -m py_compile backend/app/main.py backend/app/routers/auth.py backend/app/auth.py backend/app/deps.py backend/tests/api/test_auth_router.py`
  - `cd backend && uvx ruff check app/main.py app/routers/auth.py app/auth.py app/deps.py tests/api/test_auth_router.py`
  - `cd backend && .venv/bin/pytest tests/api/test_auth_router.py -q`
    (`24 passed`)
  - `cd rust && cargo test -p blackbox-auth --quiet`
    (`9 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “`/api/v1/auth` remains explicitly
  Python-owned: the auth surfaces still sit on a single Python traffic / DB
  write / compatibility owner chain, all public auth routers are still mounted
  directly from the Python FastAPI app, and current Rust hits are only helper /
  parity primitives rather than any auth route ownership transfer, so this
  slice should close with a stop line rather than overclaim an auth cutover”
- current branch now has:
  - explicit evidence that `backend/app/main.py` still mounts `auth.router`
    directly on the Python FastAPI app
  - explicit evidence that `backend/app/routers/auth.py`, `backend/app/auth.py`,
    and `backend/app/deps.py` still hold real Python auth side effects rather
    than thin transport shims: registration gate, register/login/refresh/me/
    update_me, last-online writes, bcrypt hash/verify, JWT issue/decode, Redis
    `NX` refresh replay protection, and RESTORING/admin gating
  - explicit evidence that `docs/backend-rust/auth-compat-gate-notes.md` and
    the approved `ralplan` still treat JWT/bcrypt/AES-GCM/refresh replay as
    pre-write compatibility gates, not route ownership transfer proof
  - explicit evidence that `rust/crates/auth/src/{jwt,password,crypto}.rs`
    currently provide helper/parity truth only: JWT claim contract, refresh
    replay key prefix, bcrypt compatibility, AES-GCM decrypt roundtrip, and
    key-hint masking
- this slice remains explicit boundary clarification only:
  - no Rust public auth route cutover
  - no password-hash format migration
  - no schema ownership transfer
  - no broader admin/provider/runtime migration claim

Next selected executable slice after this closeout:

- **auth/session contract-only parity guardrails**
- goal: freeze the currently legitimate Rust auth helper/parity lane as
  explicit contract-only guardrails (JWT claim contract, refresh replay key
  prefix, bcrypt compatibility, AES-GCM decrypt/key-hint shared truth) so
  future work cannot overclaim it as public auth route ownership
- still out of scope: public auth route cutover, password-hash format
  migration, Redis refresh replay runtime handoff, schema ownership transfer,
  or broader domain migration

Latest closeout update:

- **auth/session contract-only parity guardrails** is now treated as closed
- fresh verification:
  - `cd rust && cargo test -p blackbox-auth --quiet`
    (`9 passed`)
  - `git diff --check`
- architect verdict: APPROVED for “this slice can close as documentation/test
  guardrails only; current evidence supports shared-truth + helper-test
  boundaries, not a new implementation slice”
- current branch now has:
  - explicit evidence that `auth_compat_contracts.json` freezes JWT required
    claims, refresh replay key prefix, bcrypt prefixes, AES-GCM roundtrip, and
    key-hint masking as shared truth
  - explicit evidence that `rust/crates/auth/src/{jwt,password,crypto}.rs`
    remain helper/parity primitives plus fixture-backed tests rather than
    public auth route/runtime ownership
  - explicit evidence that `auth-compat-gate-notes.md`, the approved `ralplan`,
    and the guardrails PRD/test spec all continue to describe this lane as
    pre-write guardrails rather than route cutover proof
- this slice remains contract-only guardrails only:
  - no public auth route cutover
  - no Redis refresh replay runtime handoff
  - no password-hash format migration
  - no new implementation lane

Phase 4 owner-boundary planning is now complete.

Latest rollback-drill evidence update:

- **chat_message_stream narrow live rollback drill** is now treated as recorded
- artifact:
  `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md` plus
  `.omx/artifacts/backend-rust-chat-message-stream-rollback-drill-20260328T185915Z/`
- gateway-only `--no-deps blackbox-gateway` control-plane rollback/restore
  changed only the gateway container id; `blackbox-api`,
  `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
- Rust baseline, Python rollback, and Rust restore all returned `200
  application/json` for `message-start`, `message-content`, and
  `chat-finalize`, with real `messages` updates and final
  `token_usage_ledger` writes under both owners
- explicit stop line: this drill covers only the narrow internal
  `chat_message_stream` write-producing endpoints and does not prove public
  `/api/v1/conversations` SSE ownership transfer, full stream-ordering parity,
  approved route-owner artifact status, or Phase 5 Python retirement

- **memory_writeback narrow live rollback drill** is now treated as recorded
- artifact:
  `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` plus
  `.omx/artifacts/backend-rust-memory-writeback-rollback-drill-20260328T171512Z/`
- gateway-only `--no-deps blackbox-gateway` control-plane flip/rollback
  changed only the gateway container id; `blackbox-api`,
  `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
- Python baseline, Rust flip, and Python rollback all returned the same narrow
  probe surface for `store`, `progress`, `embed`, `execute`, and `compress`
- enqueue proof flipped from Python `taskiq` /
  `app.services.rag.writeback:memory_writeback_task` to Rust
  `rust-memory-writeback` / `rust.memory_writeback.execute`
- explicit stop line: Rust still re-enqueues
  `app.services.rag.writeback:memory_writeback_finalize_task` on Python
  `taskiq` for the remaining auto-fill/result-shaping subset, so this drill
  does not prove full memory_writeback runtime
  ownership transfer, broad public `/api` cutover, storage/artifact handoff,
  approved route-owner artifact status, or Phase 5 Python retirement

- **token_usage_ledger narrow live rollback drill** is now treated as recorded
- artifact:
  `docs/backend-rust/token-usage-rollback-drill-20260328.md` plus
  `.omx/artifacts/backend-rust-token-usage-rollback-drill-20260328T183145Z/`
- gateway-only `--no-deps blackbox-gateway` control-plane rollback/restore
  changed only the gateway container id; `blackbox-api`,
  `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
- Rust baseline, Python rollback, and Rust restore all returned `200
  application/json` and wrote real `token_usage_ledger` rows for the recorded
  drill models
- explicit stop line: this drill covers only the narrow internal
  `token_usage_ledger` candidate-write lane and does not prove public
  `/api/v1/usage/tokens` ownership transfer, broader chat ownership transfer,
  approved route-owner artifact status, or Phase 5 Python retirement


Latest G054 closeout update:

- **memory-writeback due-case finalize runtime promotion** is now treated as the current narrow owner truth.
- memory-writeback due-case finalize is Rust-owned through the Rust memory-writeback worker; `memory_writeback_finalize_task(...)` is opt-in rollback compatibility, not the default production closeout path.
- broader table-fill / auto-fill orchestration remains explicitly outside this slice: `apply_fill_instructions(...)` still owns broad Python table-fill mutation semantics for public Python fallback paths and memory_rebuild table_fill/all remains outside the Rust due-case finalize lane.
- no Rust table-fill application migration
- no broad Rust auto-fill orchestration migration outside memory-writeback due cases
- no public table-fill / auto-fill route cutover
- no scheduler, schema, or storage owner handoff
- no Phase 5 decommission or Python retirement
