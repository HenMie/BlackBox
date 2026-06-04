# RALPLAN — Backend Rust Full Replacement Execution Plan

> Execution supersession notice (2026-06-04): active execution has moved to `.omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md`. This original RALPLAN remains a historical consensus/ADR artifact. Do not use its already-completed Phase 0/current-evidence items as the active backlog; new implementation work must follow the Rust-first/Python-exit constraints in the superseding plan.

Status: consensus-approved planning artifact; **not implementation authorization**.
Mode: `$ralplan` / `$plan --consensus` deliberate mode.
Scope: `/Users/chouann/Documents/code/BlackBox` on `spike/backend-rust-planning`, observed HEAD `02fa3a61` during planning.
Context snapshot: `.omx/context/backend-rust-full-replacement-ralplan-20260521T170616Z.md`.

## 1. Requirements Summary

Goal: move BlackBox from the current Python + Rust hybrid backend to a Rust-only production backend where Rust owns:

- public HTTP ingress
- DB write paths
- job emitters, workers, and schedulers
- storage/artifact creation, discoverability, serving, and cleanup
- post-retirement rollback strategy

Hard constraints:

- Do **not** broad-flip `/api` now.
- Do **not** treat narrow Rust exceptions, candidate-write helpers, preflight helpers, or route prep as full owner transfer.
- Do **not** retire Python while it remains the broad API upstream, public router host, TaskIQ runtime, scheduler, storage/artifact owner, cleanup owner, or rollback target.
- Keep Python as explicit rollback target through Phases 0-5. Rust-only / no-Python rollback semantics start only after the Phase 6 retirement ADR.

Current evidence baseline:

- `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json` has 21/21 public route-family contracts with `cutover_ready=false`.
- `nginx.conf` broad `location /api/` still proxies to `${DEFAULT_API_UPSTREAM}`.
- `docker-compose.yml` gateway env still sets `DEFAULT_API_UPSTREAM=blackbox-api:${BACKEND_PORT:-8000}`.
- `backend/app/main.py` still mounts Python public routers.
- `backend/app/taskiq_broker.py` and `backend/app/taskiq_scheduler.py` still define Python TaskIQ broker/scheduler surfaces.
- `scripts/audit_backend_rust_phase5_completion_readiness_truth.py` keeps completion false while broad public API, auth retirement, runtime/scheduler, storage/artifact, approval/review, or Python-retirement blockers remain.

## 2. RALPLAN-DR Summary

### Principles

1. **Owner evidence + approval before traffic movement** — route-owner, job, storage, and review approvals must be explicit before any owner movement.
2. **Six-dimensional owner completeness** — `traffic`, `db_write`, `job_emitter`, `scheduler`, `storage_artifact`, and `rollback_target` must all be proven; `cutover_ready=true` is only the result, not the proof.
3. **Python rollback through Phases 0-5** — Python remains the explicit rollback target until Phase 6 retirement ADR replaces it with Rust image/database rollback strategy.
4. **Vertical slices before broad defaults** — route/runtime/storage domains move independently; broad `/api` flip is leader-only and late.
5. **No-overclaim discipline** — helper/prep/candidate-write/narrow nginx exception evidence never equals route, runtime, storage, or Python-retirement completion.

### Top Decision Drivers

1. **Data safety:** storage, restore/import, cleanup, scheduler, and DB writes can cause data loss or orphan artifacts.
2. **Operational rollback:** each owner flip needs a rehearsed rollback until Python retirement is explicitly approved.
3. **Blast-radius control:** broad `/api` and Python retirement are serial gates; most route-family parity work can be parallelized.

### Viable Options

#### Option A — Immediate broad `/api` flip to Rust

Pros:
- Fastest apparent path to Rust-only.
- Forces missing parity to surface quickly.

Cons:
- Contradicts current repo truth: all public route-family rows are still `cutover_ready=false`.
- Bypasses runtime/scheduler, storage/artifact, rollback, and approval gates.
- High risk of data loss, broken async jobs, broken restore/import, auth regressions, and unclear rollback.

Decision: **Rejected**.

#### Option B — Staged domain-owner migration, then broad `/api`, then Python retirement

Pros:
- Matches current blocker state and existing route-owner/audit corpus.
- Keeps rollback evidence explicit at each step.
- Lets route-family work parallelize while preserving serial gateway and retirement gates.
- Separates “Rust can serve” from “Rust owns”.

Cons:
- Longer hybrid period.
- More coordination overhead.
- Requires strict drift/no-overclaim audits.

Decision: **Chosen**.

#### Option C — Permanent hybrid

Pros:
- Lowest immediate migration risk.
- Avoids broad runtime replacement work.

Cons:
- Fails Rust-only backend goal.
- Keeps FastAPI/TaskIQ/scheduler in production.
- Leaves owner/rollback ambiguity unresolved.

Decision: **Rejected as final state**; acceptable only as temporary transition posture.

### Steelman Antithesis

The strongest objection to Option B is that a long staged hybrid can become more dangerous than a single rehearsed Rust-only cutover: more gateway exceptions, fallback routes, TaskIQ/storage paths, and route-owner rows can drift for longer. The synthesis is to keep Option B but add a hybrid complexity budget: every phase must update the evidence ledger, run drift audits, and define no-go stop-lines. If drift becomes unmanageable, execution should freeze feature migration and run a Rust-only parallel-stack rehearsal before adding more hybrid exceptions.

## 3. Phased Execution Plan

### Phase 0 — Truth Freeze + Approval-First Readiness Ledger

Goal: turn current blockers into an auditable execution board before any owner movement.

Likely touchpoints:

- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/phase5-decommission-blockers-20260329.md`
- `docs/backend-rust/verification-evidence.md`
- `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`
- `scripts/audit_backend_rust_*`
- `.omx/plans/backend-full-rust-replacement-current-plan-20260505.md`

Implementation steps:

1. Refresh the route-owner ledger for every route family and every owner dimension:
   - traffic owner
   - DB write owner
   - job emitter owner
   - scheduler owner
   - storage/artifact owner
   - rollback target
2. Align readiness modes with existing Rust observability labels:
   - `disabled`
   - `shadow`
   - `candidate_write`
   - `rust_owner`
3. Make approval/review status explicit before owner movement:
   - route-owner approval
   - job semantics approval
   - storage migration approval
   - shadow-review approval
4. Add or refresh no-overclaim checks:
   - exact restore trigger != restore runtime handoff
   - backup/export trigger != storage handoff
   - auth hybrid != auth retirement
   - narrow nginx exceptions != broad `/api` readiness
5. Resolve current route-owner schema/audit drift before execution begins. A `route_owner_manifest_schema_truth_ready=false` style stop-line blocks movement; it is not a harmless documentation issue.

Gate to exit:

- Approval state is explicit.
- No owner dimension is unknown.
- Readiness audits pass as truth-ledger checks while still reporting completion false where blockers remain.
- No production owner flip has occurred.

### Phase 1 — Rust Foundation, Config Parity, and Observability Substrate

Goal: make Rust capable of owning domains before traffic or runtime ownership moves.

Likely touchpoints:

- `rust/crates/api-shell/src/app.rs`
- `rust/crates/api-shell/src/observability.rs`
- Rust public/internal route modules
- Rust config/env loading
- `docker-compose.yml`
- `docker-entrypoint.sh`
- `backend/tests/fixtures/rust_parity/*`

Implementation steps:

1. Align Rust production config with Python semantics:
   - database
   - Redis
   - auth/session secrets
   - storage paths
   - provider credential validation constraints
   - upload/media limits
2. Add an owner-state endpoint or extend existing health/runtime state to report per-domain mode using `disabled/shadow/candidate_write/rust_owner`.
3. Add metrics/log dimensions for route owner mode, job owner mode, scheduler owner mode, storage owner mode, rollback mode, and Python fallback usage.
4. Keep `DEFAULT_API_UPSTREAM` unchanged.

Gate to exit:

- Rust starts with production-like config.
- Owner-state and observability tests pass.
- No route family is marked `cutover_ready=true` without six-dimensional evidence.
- Phase 0 approval-first ledger remains synced.

### Phase 2 — Runtime, Job Emitter, Worker, and Scheduler Replacement

Goal: remove Python TaskIQ as production owner domain-by-domain before storage and broad route cutover.

Likely touchpoints:

- `backend/app/taskiq_broker.py`
- `backend/app/taskiq_scheduler.py`
- Python task modules under `backend/app/services/`
- Rust queue / worker / scheduler modules
- `docker-compose.yml`
- `docker-entrypoint.sh`
- runtime/scheduler audit scripts and tests

Implementation steps:

1. Inventory every Python TaskIQ domain:
   - writeback
   - diary
   - moments
   - backup/export/restore
   - memory rebuild
   - error-log cleanup
   - admin/maintenance tasks
2. Implement Rust emitters/workers/schedulers with:
   - idempotency keys
   - retries/backoff
   - cancellation semantics
   - dead-letter handling
   - visibility timeout / lease ownership
   - progress/status closeout
3. Prove old-emitter and old-consumer shutdown per migrated domain.
4. Define in-flight rollback policy per domain: `drain`, `fail`, or `requeue`; forbid dual-completion windows.
5. Prove cron uniqueness for scheduled jobs: named lease/lock owner, observation command, and rollback behavior.
6. Keep Python as rollback target for non-retired domains.

Gate to exit:

- Each production job domain has Rust emitter, Rust worker, scheduler proof where applicable, old Python stop-writing/stop-consuming proof, and rollback drill.
- Queue depth, retry, dead-letter, and failure metrics are visible.
- No route family with Python async side effects can be `cutover_ready=true`.

### Phase 3 — Storage / Artifact / Cleanup Handoff

Goal: finish storage/artifact ownership without collapsing helper parity into handoff claims.

Likely touchpoints:

- Rust storage/media/export/backup/restore modules
- `backend/app/services/backup.py`
- `backend/app/services/backup_restore.py`
- `backend/app/services/media.py`
- `backend/app/services/rust_candidate_write.py`
- cleanup routines
- `docker-compose.yml`
- storage and cleanup audit scripts
- Phase E docs/evidence artifacts

Implementation steps:

1. Build artifact-class matrix:
   - uploads
   - generated media
   - exports
   - backups
   - restore/import artifacts
   - cleanup metadata
2. For each class, prove Rust writes and serves/discovers the artifacts.
3. Prove Python old owner stop-writing in production mode and explicit rollback re-enable behavior.
4. Prove old cleaner disablement, not just a config scaffold.
5. Implement Rust cleanup authority with:
   - owner attribution
   - path confinement
   - same-user enforcement
   - safe deletion
   - orphan detection
6. Run dedicated post-handoff cleanup rollback drill.
7. Prove Python rollback target can immediately discover/read/serve Rust-produced artifacts during rollback.
8. Capture external storage sign-off.

Gate to exit:

- `audit_backend_rust_storage_artifact_blocker_truth.py` no longer reports an open storage/artifact blocker.
- `audit_backend_rust_cleanup_handoff_missing_primitives.py` no longer reports missing primitives.
- Live drill artifacts record job IDs, filenames, owner attribution, response codes, cleanup behavior, and rollback target evidence.
- Broad `/api` remains unchanged.

### Phase 4 — Public Route-Family Migration

Goal: move public route families to Rust one family at a time after runtime/storage prerequisites are closed.

Likely touchpoints:

- `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`
- route-family fixtures under `backend/tests/fixtures/rust_parity/`
- `rust/crates/api-shell/src/public_api/*`
- Python routers in `backend/app/routers/*`
- `nginx.conf`
- route-owner manifest and verification docs

Implementation steps per route family:

1. Implement Rust route parity.
2. Add contract tests for:
   - success shape
   - auth/permission failure
   - validation failure
   - not-found behavior
   - pagination/filter behavior
   - idempotency where relevant
   - DB write side effects
   - job side effects
   - storage side effects
3. Run shadow/candidate mode where useful.
4. Update route-owner manifest only after evidence exists.
5. Mark `cutover_ready=true` only when all six owner dimensions and approval/rollback evidence are present.
6. Use narrow nginx exceptions only after route-family approval; broad `/api` is still forbidden here.

Gate to exit:

- 21/21 route family rows have evidence-backed `cutover_ready=true`.
- Every row has traffic/db/job/scheduler/storage/rollback proof or explicit `n/a` where genuinely inapplicable.
- Shadow-review and approval artifacts are present.
- Route-family e2e passes.
- Phase 5 entry review still required before broad default flip.

### Phase 5 — Controlled Broad `/api` Default Flip

Goal: after Phases 0-4 close, move broad default API ingress to Rust.

Likely touchpoints:

- `nginx.conf`
- `docker-compose.yml`
- `docker-entrypoint.sh`
- deployment profile configs
- smoke/e2e/rollback scripts
- verification evidence docs

Entry conditions:

- Phase 0 approval/review closure complete.
- Phase 1 observability substrate complete.
- Phase 2 runtime/scheduler complete.
- Phase 3 storage/artifact/cleanup complete.
- Phase 4 21/21 route families evidence-backed `cutover_ready=true`.
- Rollback drill plan approved.

Implementation steps:

1. Freeze deploy window and capture baseline:
   - HTTP 5xx
   - p95/p99 latency
   - SSE failures
   - job queue depth
   - storage/restore/import errors
2. Change rendered gateway default to Rust:
   - `DEFAULT_API_UPSTREAM` -> Rust upstream
   - broad `/api/` reaches Rust in rendered config
3. Keep Python as explicit rollback upstream during bake.
4. Run smoke, e2e, metrics checks, and rollback drill.
5. Run negative verification: prove Python is only rollback upstream, not normal ingress, not worker, not scheduler, and not hidden producer for migrated domains.

Gate to exit:

- Rendered broad `/api` routes to Rust.
- Python receives zero normal public ingress during bake except explicit rollback probes.
- Rollback to Python upstream works.
- Metrics stay within agreed thresholds.
- Negative verification shows no hidden Python production producer/consumer for migrated domains.

### Phase 6 — Python Production Retirement

Goal: remove Python from production only after Rust-only operation is proven.

Likely touchpoints:

- `backend/app/main.py`
- `backend/app/taskiq_broker.py`
- `backend/app/taskiq_scheduler.py`
- Python routers/services/tasks
- `docker-compose.yml`
- Dockerfiles / entrypoints
- CI workflows
- migration tooling
- docs and ADRs

Implementation steps:

1. Bake Rust-default traffic with Python rollback standby for the agreed window.
2. Write retirement ADR deciding:
   - no silent Python fallback
   - post-retirement rollback via previous Rust image and database/storage backup
   - migration ownership strategy
3. Remove Python backend, worker, and scheduler from production compose/profile.
4. Remove FastAPI from production ingress.
5. Transfer or archive migration ownership:
   - Rust migration tool, or
   - Alembic retained as offline historical/dev-only artifact
6. Archive or delete Python runtime code only after production references are gone.
7. Run Rust-only compose, full tests, e2e, storage, job, scheduler, and rollback-after-retirement checks.

Gate to exit:

- Rust-only production profile starts clean.
- No Python backend/worker/scheduler container is required.
- Production-path grep has no runtime references to Python surfaces outside an allowlist.
- Full health/e2e/storage/job/scheduler verification passes.
- Final readiness audit reports no blockers.

Production-path grep allowlist:

- Allowed: docs, historical migration notes, archived rollback documents, tests that intentionally assert no production Python path.
- Not allowed: production compose/profile, runtime Docker targets, gateway rendered config, active entrypoint role, service startup path, public ingress path, worker/scheduler startup path.

## 4. Acceptance Criteria

Final Rust-only completion requires all of the following:

1. 21/21 public route-family rows are `cutover_ready=true` and each row links evidence for six-dimensional owner proof.
2. Rendered gateway config routes broad `/api` to Rust.
3. Production compose/profile does not require Python backend, worker, or scheduler containers.
4. Python FastAPI is not production ingress.
5. Python TaskIQ broker/scheduler are not production job runtime.
6. Rust owns public ingress, DB writes, job emitters, workers, schedulers, storage/artifacts, cleanup, and post-retirement rollback strategy.
7. Storage drills prove Rust-created artifacts are discoverable/readable/servable and safe under rollback before Python retirement.
8. Rust-only compose starts clean and passes health checks.
9. Full backend/frontend/e2e verification passes against Rust-only backend.
10. Observability exposes route-owner state, job metrics, scheduler status, storage errors, cleanup activity, rollback mode, and unexpected Python fallback usage.
11. Final readiness audits report no open retirement blockers.

## 5. Pre-mortem

1. **Broad `/api` flipped while hidden Python side effects remain.**
   - Impact: inconsistent writes, broken jobs, broken async flows.
   - Mitigation: six-dimensional owner gates; Phase 5 negative verification.
2. **Storage handoff creates orphaned or undiscoverable artifacts.**
   - Impact: backup/restore/export/media appear successful but cannot be found, served, cleaned, or rolled back.
   - Mitigation: artifact-class matrix, Rust write proof, Python stop-writing, old-cleaner disablement, rollback discoverability, external sign-off.
3. **Python retired before rollback/migration strategy is ready.**
   - Impact: production cannot recover quickly; schema/job replay unsafe.
   - Mitigation: retirement last, bake window, retirement ADR, Rust image/database rollback strategy.
4. **Long hybrid drift exceeds safe complexity.**
   - Impact: manifest/gateway/audit/runtime truth diverges.
   - Mitigation: complexity budget, drift audits, feature freeze if owner ledger diverges.

## 6. Verification Command Matrix

Baseline for every execution slice:

```bash
pwd
git rev-parse --show-toplevel
git status --short
git diff --check
```

Rust quality gate:

```bash
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo clippy --manifest-path rust/Cargo.toml --all-targets --all-features -- -D warnings
cargo test --manifest-path rust/Cargo.toml
```

Backend docs/contracts gate:

```bash
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt pytest tests/docs -q
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt pytest tests/contracts -q
```

Phase 0 commands:

```bash
python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/phase5-completion-readiness-truth-audit
python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-gate-truth-audit
python3 scripts/audit_backend_rust_route_owner_manifest_schema_truth.py --artifacts-dir .omx/artifacts/route-owner-manifest-schema-truth-audit
python3 scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py --artifacts-dir .omx/artifacts/route-owner-artifact-readiness-truth-audit
```

Expected artifact: blocker ledger says completion is false when blockers remain, with no unknown owner dimensions.
Failure stop-line: any schema/audit drift blocks owner movement.

Phase 1 commands:

```bash
cargo test --manifest-path rust/Cargo.toml config observability -- --nocapture
python3 scripts/audit_backend_rust_observability_security_gate_truth.py --artifacts-dir .omx/artifacts/observability-security-gate-truth-audit
```

Expected artifact: Rust owner-state and observability evidence.
Failure stop-line: no route owner movement without observable owner mode.

Phase 2 commands:

```bash
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-blocker-truth-audit
python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-creation-cron-owner-truth-audit
python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-owner-truth-audit
python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-auto-fill-owner-truth-audit
```

Expected artifact: each runtime/scheduler domain has Rust owner proof, old-emitter/consumer shutdown proof, and rollback drill.
Failure stop-line: no route-family cutover if async side effects remain Python-owned.

Phase 3 commands:

```bash
python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/storage-artifact-blocker-truth-audit
python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir .omx/artifacts/cleanup-handoff-missing-primitives-audit
python3 scripts/audit_backend_rust_phase_e_g_gap_truth.py --artifacts-dir .omx/artifacts/phase-e-g-gap-truth-audit
python3 scripts/audit_backend_rust_storage_approval_readiness_truth.py --artifacts-dir .omx/artifacts/storage-approval-readiness-truth-audit
```

Expected artifact: storage/cleanup blocker closes only with Rust write proof, Python stop-writing, old-cleaner disablement, rollback discoverability, and external sign-off.
Failure stop-line: helper parity or preflight evidence alone is insufficient.

Phase 4 commands:

```bash
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-audit
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt pytest tests/contracts -q
```

Expected artifact: 21/21 route-family rows are evidence-backed `cutover_ready=true` and six-dimensional owner evidence is linked.
Failure stop-line: any Python-owned side effect keeps the route family below cutover-ready.

Phase 5 commands:

```bash
python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit
python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-gate-truth-audit
# plus rendered nginx/compose probes and live rollback drill for the deployment profile
```

Expected artifact: rendered broad `/api` routes to Rust; Python is rollback-only; rollback drill works.
Failure stop-line: revert if rollback, smoke, e2e, or metrics fail.

Phase 6 commands:

```bash
python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/phase5-completion-final-audit
python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit
rg "taskiq|uvicorn|FastAPI|backend/app/main.py|blackbox-api|blackbox-worker|blackbox-scheduler" \
  docker-compose.yml docker-entrypoint.sh Dockerfile .github scripts rust backend || true
```

Expected artifact: no production runtime references to Python surfaces outside allowlisted docs/tests/historical refs; final readiness audit reports no blockers.
Failure stop-line: any production runtime Python reference blocks retirement.

## 7. Expanded Test Plan

Unit:

- Rust route handlers: schema, auth, status codes, error envelopes.
- Rust DB repositories: write owner and transaction semantics.
- Rust job emitters/workers: idempotency, retries, cancellation, closeout.
- Rust scheduler: lease/lock, duplicate prevention, clock skew behavior.
- Rust storage: path confinement, MIME/extension checks, cleanup ownership, orphan detection.
- Python rollback/stop guards for domains not yet retired.

Integration:

- Rust app + Postgres + Redis.
- Route-family parity against fixtures.
- Job queue end-to-end execution.
- Scheduler duplicate-lock behavior.
- Storage artifact create/list/serve/delete.
- Export/backup/restore/import flows.
- Rendered nginx/gateway config assertions.
- Hybrid, Rust-default, and Rust-only compose profiles.

E2E:

- auth/session
- chat/conversation/SSE
- media upload/serve/delete
- backup/export/restore/import
- calendar/diary/moments
- provider/model/settings
- admin/system settings
- restart and rollback recovery flows

Observability:

- owner-state endpoint reports route/job/scheduler/storage/rollback modes.
- metrics expose request counts/status, latency, job queue, retry/dead-letter, scheduler runs, storage write/delete/errors, cleanup actions.
- alerts for unexpected Python fallback, storage cleanup error, queue dead letter, scheduler lock conflict, and route-owner drift.

## 8. Risks and Mitigations

| Risk | Mitigation |
| --- | --- |
| Route parity misses async side effects | Six-dimensional owner evidence required; HTTP parity alone is insufficient |
| Storage handoff overclaimed | Require Rust write proof + Python stop-writing + old-cleaner disablement + rollback discoverability + sign-off |
| Duplicate schedulers run jobs twice | Named lease/lock proof, old scheduler shutdown proof, in-flight rollback policy |
| Rollback path rots during migration | Drill rollback at every owner flip and track fallback freshness |
| Broad `/api` flip masks hidden Python paths | Phase 5 negative verification and rendered config probes |
| Python code removed too early | Production-path grep with allowlist; retirement ADR before deletion |
| CI/test matrix becomes too slow | Use phase-targeted gates per PR and full gate before broad flip/retirement |
| Long hybrid drift | Drift audits, complexity budget, and feature freeze if ledger diverges |

## 9. ADR

Decision: use staged domain-owner migration, then controlled broad `/api` default flip, then Python production retirement.

Drivers:

- Current repo is hybrid and not cutover-ready.
- Data/storage/runtime risks are high.
- Rollback needs to remain explicit until retirement.

Alternatives considered:

- Immediate broad `/api` flip: rejected because it bypasses known blockers.
- Permanent hybrid: rejected because it fails Rust-only goal.
- Staged owner migration: chosen because it matches current evidence and preserves rollback.

Why chosen:

- It preserves safety while allowing parallel route/runtime/storage slices.
- It keeps evidence and approvals in front of traffic movement.
- It makes Python retirement a final verified state, not a cleanup shortcut.

Consequences:

- Longer hybrid period and higher coordination overhead.
- Requires strict no-overclaim audits and manifest synchronization.
- Enables safer broad flip and retirement once gates close.

Follow-ups:

- Convert this plan into `$ultragoal` durable goals.
- Use `$team` for parallel execution after Phase 0 creates a grounded task board.
- Use `$ralph` only as a fallback for one blocked persistent lane.

## 10. Available-Agent-Types Roster

Use these available specialist surfaces:

- `planner` — goal sequencing and blocker ledger.
- `architect` — owner boundaries, rollback design, migration invariants.
- `explore` — repo-local file/symbol/contract mapping.
- `executor` — implementation slices.
- `debugger` — failing parity/runtime/storage tests.
- `test-engineer` — test matrix, fixture strategy, e2e paths.
- `verifier` — completion evidence and no-overclaim checks.
- `code-reviewer` — gate closure review.
- `dependency-expert` — only if runtime/storage dependency selection becomes necessary.
- `writer` — ADR/docs/evidence updates.

## 11. Follow-up Staffing Guidance

### Default `$ultragoal` path

Recommended durable goals:

1. G001 — Phase 0 truth ledger and approval-first gates.
2. G002 — Phase 1 Rust substrate/config/observability.
3. G003 — Phase 2 runtime/scheduler replacement.
4. G004 — Phase 3 storage/artifact/cleanup handoff.
5. G005 — Phase 4 route-family migration batches.
6. G006 — Phase 5 broad `/api` default flip.
7. G007 — Phase 6 Python production retirement.

Each goal must record:

- evidence artifact path
- verification commands and results
- rollback result
- no-overclaim audit result
- reviewer sign-off or explicit blocker

### `$team` path

Use Team after G001 has a grounded owner ledger and task board.

Suggested staffing:

- Phase 0: `2:executor` or `1:executor + 1:verifier`
  - lane A: owner manifest/readiness ledger
  - lane B: audit/no-overclaim verification
- Phase 2: `4:executor`
  - lane A: Rust worker runtime
  - lane B: Rust scheduler
  - lane C: Python stop/rollback guards
  - lane D: integration tests
- Phase 3: `5:executor`
  - lane A: uploads/media
  - lane B: export/backup
  - lane C: restore/import
  - lane D: cleanup authority
  - lane E: verifier/test evidence
- Phase 4: `6:executor`
  - split route families by dependency cluster
  - reserve one lane for verification behavior even if worker role is executor

Launch hint:

```bash
omx team 4:executor "Execute the approved Rust-only backend migration slice for <phase>. Preserve stop-lines, produce exact evidence, and do not broad-flip /api unless all gates are explicitly closed."
```

Team verification path:

1. Worker reports exact changed files, commands, PASS/FAIL evidence, and explicit non-claims.
2. Leader verifies git truth, task ownership, audit artifacts, and stop-lines.
3. Verifier runs phase command matrix.
4. Team shuts down only after terminal state or truthful blocker.
5. `$ultragoal` checkpoints the evidence as durable goal state.

### `$ralph` fallback

Use Ralph only for one persistent blocked lane, for example:

- one route family with repeated parity failures
- one storage rollback drill failure
- one scheduler duplicate-lock bug
- one broad `/api` preflight blocker

Do not use Ralph to bypass approval gates, broad `/api` stop-lines, storage handoff requirements, or Python retirement gates.

## 12. Consensus Review Changelog

Applied Architect feedback:

- Moved approval/review gates into Phase 0.
- Reworded rollback semantics: Python remains explicit rollback target through Phases 0-5; Rust-only rollback starts only after Phase 6 ADR.
- Strengthened runtime/scheduler gate with old-emitter shutdown, old-consumer shutdown, cron uniqueness, in-flight policy, and no dual producer/consumer.
- Strengthened storage gate with old-cleaner disablement, dedicated post-handoff cleanup rollback drill, and Python discover/read/serve proof for Rust artifacts.
- Aligned readiness mode labels with existing `disabled/shadow/candidate_write/rust_owner` labels.

Applied Critic suggestions:

- Added phase-by-phase verification command matrix.
- Added Phase 0 route-owner schema/audit drift stop-line.
- Added Phase 5 negative verification that Python is rollback-only.
- Added Phase 6 production-path grep allowlist.
