# Backend Rust migration docs index

## Current mainline runtime status

The main branch now treats Rust as the default backend runtime:

- `make dev` starts the Rust API, Rust workers, frontend, PostgreSQL, and Redis.
- `docker-compose.yml` routes the broad `/api` gateway default to
  `blackbox-rust-api:${RUST_API_PORT:-8080}`.
- `.env.example` and `.env.dev.example` default Python runtime emitters/workers
  to disabled and keep Python rollback gates separate.
- Python remains in the repository for Alembic migrations, tests, audit
  materializers, compatibility/reference modules, and explicit rollback targets
  such as `make dev-backend`, `make dev-worker`, and `make dev-scheduler`.
- Do not reintroduce Python `uvicorn` or TaskIQ into the default dev/prod
  runtime path without a new approved rollback/runtime decision.

Date: 2026-03-25
Worker: worker-3
Scope: deploy split, verification gates, evidence, and ADR scaffolding for
`.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Documents

- `deploy-split-review.md` — current topology evidence,
  gate checklist, and review verdict
- `phase3-prereq-execution-plan.md` — ordered execution
  addendum for deploy split, ADRs, rollback, and Phase 3 readiness
- `deploy-unit-inventory.md` — current bundled runtime
  topology, target split units, and rollback blast-radius inventory
- `route-owner-manifest-v0.md` — first explicit traffic/write
  ownership map for Phase 3 candidate and non-candidate domains
- `control-plane-rollback-runbook.md` — approval-ready draft route-owner,
  rollback-owner, shadow/mirror, and emitter-shutdown runbook
- `job-semantics-adr-template.md` — approval-ready draft ADR for
  queue/runtime semantics before any Rust job ownership
- `storage-migration-adr-template.md` — approval-ready draft ADR for
  storage/artifact ownership handoff
- `db-migration-ownership-adr-20260517.md` — Phase 1 DB/migration ownership truth gate; keeps Alembic/Python model as schema truth until SQLx drift checks, rollback-compatible migration policy, and explicit migration-owner approval exist
- `storage-mixed-old-new-artifact-drill-20260331.md` — recorded repo-backed
  mixed old/new artifact compatibility drill for backup/export/restore storage
  paths; does not approve owner transfer
- `shadow-mirror-policy.md` — approval-ready shadow / mirror
  policy, exclusions, redaction rules, and verdict storage
- `rollback-drill-plan.md` — approval-ready dry-run rollback
  drill, trigger conditions, switch steps, and evidence bundle
- `rollback-drill-dry-run-template.md` — generated dry-run
  evidence-bundle template for the current first rollback-drill target
- `memory-writeback-rollback-drill-20260328.md` — recorded live
  gateway-only rollback drill for the narrow memory writeback candidate lane
- `chat-message-stream-rollback-drill-20260328.md` — recorded live
  gateway-only rollback drill for the narrow chat message stream candidate lane
- `token-usage-rollback-drill-20260328.md` — recorded live
  gateway-only rollback drill for the narrow token usage ledger candidate lane
- `route-owner-switch-dry-run-template.md` — generated narrow
  route-owner switch scaffold for the current candidate domains
- `route-owner-switch-live-exercise-20260328.md` — summary of the recorded
  live exercise status for the current draft narrow route-owner switch scaffold
- `first-live-shadow-sample-set-packet-20260328.md` — reviewer-facing packet
  for the first shadow-safe sample-set review; approver review still pending
- `phase5-decommission-blockers-20260329.md` — exact repo-side blocker matrix
  for truthful Phase 5 stop-lines and Python-retirement non-claims
- `memory-rebuild-runtime-phase-c-blockers-20260331.md` — repo-backed narrow C1
  record for the vectors-only `memory_rebuild_runtime` lane, kept as the
  memory-runtime sub-slice beneath the wider Phase C boundary
- `memory-route-family-contract-truth-20260507.md` — repo-backed memory route-family contract truth pack for the `/api/v1/memory` public route-family retirement lane; keeps retrieve contracts, table-fill error materializers, vectors-only runtime, internal control-plane helpers, gateway-routed Rust vector/table-scheme/table-fill-scheme handlers, table-scheme CRUD/default materialization, table-fill generate/apply, writeback status/progress, record CRUD/search/AI-update, and the exact vector-clear DELETE Rust-owned with no mounted Python memory rollback target
- `phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md` — repo-backed Phase D runtime-prep record for the still-Python-owned `table_fill` / `all` lane, kept as the prep-only boundary beneath the memory route-family contract truth pack
- `remaining-flow-ralplan-20260331.md` — tracked repo copy of the remaining-flow
  ralplan truth source for full replacement sequencing and non-claims
- `remaining-flow-prd-execution.md` — tracked repo copy of the remaining-flow
  execution PRD truth source
- `remaining-flow-test-spec-execution.md` — tracked repo copy of the
  remaining-flow execution test-spec truth source
- `phase-e-storage-artifact-handoff-execution-board-20260411.md` — tracked
  repo copy of the current Phase E storage/artifact execution board, kept as
  planning/evidence-prep truth only and not as owner-handoff proof
- `phase-c-read-internalization-20260411.md` — repo-backed full Phase C
  read/control-plane internalization record covering the landed C1/C2/C3
  internal parity slices without claiming public route ownership transfer
- `backup-job-status-shadow-compare-closeout.md` — repo-backed stop line
  freezing the current backup/export/restore job-status shadow lane as
  internal-control-plane only, not public `/api/v1/data` owner transfer
- `export-history-shadow-compare-closeout.md` — repo-backed stop line freezing
  the current export-history shadow lane as internal-control-plane only, not
  public `/api/v1/data` owner transfer
- `backup-list-shadow-compare-closeout.md` — repo-backed stop line freezing the
  current backup-list shadow lane as internal-control-plane only, not public
  `/api/v1/data` owner transfer
- `route-owner-approval-packet-20260328.md` — reviewer-facing packet that
  aggregates current approval-ready artifacts, recorded drills, and remaining
  sign-off blockers
- `auth-compat-gate-notes.md` — accepted auth compatibility pre-write gate
  notes and required parity evidence
- `public-auth-gateway-verification.md` — operator/manual checklist for the
  current Rust-owned auth route-family with no Python auth rollback target
- `public-backup-read-gateway-verification.md` — operator/manual checklist for
  the narrow backup public-read/download/status GET-family gateway boundary,
  including the no mounted Python `/api/v1/data` public ingress rollback target
- `backup-creation-cron-live-candidate-start-20260523.md` — recorded live candidate-start evidence for the Rust backup cron path in the refreshed `blackbox-rust-drill` stack; proves the current candidate_write backup-start path can return pending jobs, but not cron ownership handoff
- `backup-creation-cron-live-duplicate-suppression-20260523.md` — recorded live duplicate-suppression evidence for the Rust backup-cron scheduler lease in the refreshed `blackbox-rust-drill` stack; proves a second owner claim on the same key is suppressed, but not old-emitter shutdown, no-dual-scheduler handoff, or scheduler ownership transfer
- `moments-diary-cron-live-duplicate-suppression-20260523.md` — recorded live duplicate-suppression evidence for the Rust moments/diary cron scheduler leases in the refreshed `blackbox-rust-drill` stack; proves a second owner claim on the same key is suppressed for each domain, but not old-emitter shutdown, no-dual-scheduler handoff, or scheduler ownership transfer
- `python-cron-stop-writing-live-20260523.md` — recorded live stop-writing evidence for Python backup/moments/diary cron gates in the refreshed `blackbox-rust-drill` API container; proves each task short-circuits with its `python_*_cron_disabled` reason when the gate is false, but not scheduler/worker ownership transfer or no-dual-scheduler handoff
- `scheduler-handoff-evaluator-live-reachability-20260523.md` — recorded live reachability evidence for `/_internal/candidate-write/scheduler/handoff/evaluate` after refreshing the `blackbox-rust-drill` Rust API image/container; proves the evaluator is callable and still blocks on missing old-emitter shutdown plus no-dual-scheduler evidence, but not scheduler/worker ownership transfer
- `verification-evidence.md` — exact commands run in this lane and what they proved
- `deploy-unit-restart-drill-20260331.md` — repo-backed live Gate B.5 drill
  proving each current runtime unit can be restarted with a
  `--no-deps --force-recreate` compose action without changing sibling runtime
  unit container ids; also records the compose-safe env rewrite needed because
  `.env.dev` is host-oriented
- `published-release-image-audit-20260401.md` — repo-backed Gate B.5 preflight
  audit showing that recent GitHub release tags/workflows exist for the
  audited set, that the split-runtime publication shape applies to the
  auth-lane trio, and that the published per-unit manifests are inspectable
  for the truthful split-runtime baseline/rollback pair `v0.2.9` →
  `v0.2.11`

## Current execution status

- Phase 1 foundation is in place under `rust/**` with:
  - `runtime-kernel`
  - `auth`
  - `provider-gateway`
  - `memory-rag`
  - `api-shell`
- Shared Python-side truth-source assets now exist under:
  - `backend/tests/contracts/**`
  - `backend/tests/fixtures/rust_parity/**`
- Rust now consumes that shared corpus directly in:
  - `rust/crates/runtime-kernel/src/contracts.rs`
  - `rust/crates/provider-gateway/src/model_policy.rs`
  - `rust/crates/provider-gateway/src/validation.rs`
  - `rust/crates/auth/src/{jwt,password,crypto}.rs`
  - `rust/crates/memory-rag/src/lib.rs`
  - `rust/crates/api-shell/src/app.rs`
  - `rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs`
  - `rust/crates/api-shell/src/memory_route_family_contracts.rs`
- Rust `api-shell` now exposes `GET /runtime/state` as a public operational
  endpoint alongside the retained `GET /_internal/runtime-state`; both return
  the current runtime mode, write owner, candidate domains, owner surfaces, and
  route-family readiness flags without changing broad `/api` ownership.
  The adjacent `GET /runtime/metrics` endpoint reports owner-mode and
  route-family readiness counts from the same `observability` module.
- Rust `api-shell` config now maps Python-compatible auth, provider, storage,
  Redis, and database env inputs through one tested config object, including
  `postgresql+asyncpg://` normalization for `sqlx`, HS256 auth TTLs,
  `BCRYPT_COST`, AES-256-GCM `ENCRYPTION_KEY` shape, and
  `OPENAI_COMPAT_LITELLM_ENABLED`.
- Fresh verification on this worktree confirms the truth-source binding is live:
  - `cargo test --manifest-path rust/Cargo.toml` passes
  - `cargo check --manifest-path rust/Cargo.toml --all-targets` passes
  - `cargo clippy --manifest-path rust/Cargo.toml
    --all-targets --all-features -- -D warnings` passes
  - `uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3
  --with-requirements requirements-test.txt pytest
  tests/contracts -q` passes
  - `uvx ruff check tests/contracts` passes
  - `cargo fmt --manifest-path rust/Cargo.toml --all --check` passes
  - `markdownlint` passes for the backend-rust docs set

## Phase 1.1 truth-source binding verdict

### Result

Phase 1.1 is no longer just the next iteration proposal. The fixture-backed
truth-source binding has landed in this branch at `d918ec2` and is verified in
both Rust and Python test harnesses.

### What is now covered

1. Rust-side fixture-backed verification for provider validation semantics.

2. Rust-side fixture-backed verification for AsyncJob status vocabulary.

3. Rust-side fixture-backed verification for chat SSE event names and memory
   recall step names.
4. Rust-side fixture-backed verification for auth compatibility semantics
   (JWT shape, bcrypt, AES-GCM, refresh replay key).
5. Rust-side verification for memory retrieve contract semantics
   (required filters, distance operator contract, formatting prefix).
6. Rust-side verification for provider model policy / adapter routing semantics
   (normalized base_url and adapter selection truth-source).
7. A read-only `memory-rag` parity primitive crate now exists and stays
   DB-owner-neutral and contract-first.
8. No new production traffic ownership, no deploy split bypass, no storage/job
   ownership changes were introduced in this increment.

## Current truthful boundary

The older “next planned increment is Phase 2a — Chat SSE shadow” boundary has
been superseded by the current execution addendum on this branch.

The repo's current verified state is now:

1. Phase 1 / 1.1 truth-source binding is complete.
2. The approved narrow Phase 3 candidate-write slice is materially implemented.
3. `/api/v1/auth` is now a Rust-owned route-family at the gateway, and the Python auth rollback target is retired.
4. Phase 4 owner-boundary planning is complete.
5. Phase 5 decommission is still blocked.

The remaining production-write / decommission hard gates are now:

1. keep the deploy split gate hard for any broader route-owner expansion;
2. explicitly review and approve the Rust-owned auth route-family/no-Python-rollback scope before
   treating it as precedent for broader public route-family migration;
3. approve the job semantics, storage migration, and route-owner /
   rollback-owner artifacts before any broader Rust production-write handoff;
4. record a rollback drill with real operator evidence before any ownership
   transfer beyond the currently narrow candidate-write lanes;
5. keep broad public `/api/` route ownership, storage/artifact ownership, and
   Python retirement blocked until those approval and rehearsal gates are
   satisfied.
6. treat the current narrow switch/drill evidence plus the Rust-owned auth evidence
   as route-family-specific confidence only, not as approval for broader
   route-owner expansion or broad public `/api` cutover.
7. keep `phase5-decommission-blockers-20260329.md` aligned with repo truth so
   future reviews name exact Python-owned files and open approval gates instead
   of overclaiming Phase 5 completion.

## Current execution addendum

G048 broad public `/api` default cutover: `nginx.conf` still routes broad `location /api/` through `DEFAULT_API_UPSTREAM`, and `docker-entrypoint.sh`, `docker-compose.yml`, `.env.example`, and `.env.dev.example` now default `DEFAULT_API_UPSTREAM` to the Rust API. `backend/app/main.py` remains without mounted public routers, and `audit_backend_rust_broad_public_api_blocker_truth.py` keeps `nginx.conf`, `docker-entrypoint.sh`, `docker-compose.yml`, `.env.example`, `.env.dev.example`, `backend/app/main.py`, `route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`, `public-backup-read-gateway-verification.md`, the Phase 5 matrix, and verification evidence synchronized so the broad public `/api` Rust-default stop-line stays executable. Phase F broad cutover is now `phase_f_broad_cutover_ready=true` for public ingress only; F3 broad `/api` owner flip is now leader-allowed for the default gateway upstream only; `broad_public_api_cutover_ready=true`, `phase_f_broad_cutover_ready=true`, and `leader_only_f3_cutover_allowed_now=true` do not prove restore/import runtime closeout, storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, Phase 5 decommission, or Python retirement. storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked.


G048 audit index: `audit_backend_rust_broad_public_api_blocker_truth.py` binds `nginx.conf`, `docker-entrypoint.sh`, `docker-compose.yml`, `.env.example`, `.env.dev.example`, `backend/app/main.py`, `route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`, and `public-backup-read-gateway-verification.md`; DEFAULT_API_UPSTREAM now defaults to Rust, and the broad public `/api` Rust-default stop-line stays executable.

G048 public route-family matrix truth: `public_route_family_contracts.rs`, `public_route_family_migration_contracts.json`, and `audit_backend_rust_public_route_family_matrix_truth.py` keep the public route-family migration matrix executable after broad public `/api` default cutover. broad public `/api` now lands on Rust through `DEFAULT_API_UPSTREAM`, while route-family exact/regex exceptions remain executable beneath the Rust default. The matrix still records that auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, characters, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin, media metadata-list/upload/file-serving/delete, moments/diary public HTTP, and public `/api/v1/data` read/status/download plus exact backup/export/restore/import ingress route families are Rust-owned without mounted Python rollback targets; all public `/api/v1/data` ingress routes now use exact Rust gateway routes with no mounted Python `/api/v1/data` public ingress rollback target. restore/import runtime closeout beyond those routes, scheduler/runtime, storage/artifact handoff, approval/review closure, and Python retirement remain nonclaims.

G048 public route-family matrix truth audit is **not** restore/import runtime closeout, **not** route-family owner transfer, **not** storage/artifact ownership handoff, **not** runtime/scheduler handoff, **not** approval/review closure, and **not** Python retirement.

G048 Phase 5 readiness index: `audit_backend_rust_phase5_completion_readiness_truth.py`, `audit_backend_rust_phase5_blocker_truth.py`, and `audit_backend_rust_phase_e_g_gap_truth.py` keep `phase_e_g_current_partial_progress`, `remaining_flow_plan_current_partial_progress`, `phase5_completion_truth_ready=true`, `phase_e_g_current_partial_progress_ready=true`, `remaining_flow_plan_truth_ready=true`, `full_replacement_current_plan_partial_progress_ready=true`, `full_replacement_current_plan_truth_ready=true`, `broad_api_readiness_current_partial_progress_ready=true`, `broad_api_readiness_gate_truth_ready=true`, `phase_f_broad_cutover_ready=true`, `leader_only_f3_cutover_allowed_now=true`, `phase_e_g_gap_closure_still_blocked=true`, and storage_artifact_partial_progress / restore_artifact_partial_prerequisites_ready=true visible as approval-first planning truth only and bounded runtime/storage/route-family prep context only. The repo can answer the simple “is Phase 5 actually complete?” question with executable blocker truth only: no. Broad public `/api` ingress now defaults to Rust and there is no mounted public Python router rollback target, runtime/scheduler ownership is source-bound ready, but storage/artifact ownership, approval/review closure, Rust-only production verification, and Python retirement still blocked.

G048 Python retirement index: `audit_backend_rust_python_retirement_blocker_truth.py` keeps broad public `/api` ingress now defaults to Rust, no mounted public Python router rollback target, runtime/scheduler, storage/artifact, approval/review, Phase 5 completion-readiness, phase_e_g_current_partial_progress, remaining_flow_plan_current_partial_progress, phase5_completion_truth_ready=true, phase_e_g_current_partial_progress_ready=true, remaining_flow_plan_truth_ready=true, full_replacement_current_plan_partial_progress_ready=true, full_replacement_current_plan_truth_ready=true, broad_api_readiness_current_partial_progress_ready=true, broad_api_readiness_gate_truth_ready=true, phase_f_broad_cutover_ready=true, leader_only_f3_cutover_allowed_now=true, phase_e_g_gap_closure_still_blocked=true, storage_artifact_partial_progress, restore_artifact_partial_prerequisites_ready=true, approval-first planning truth only, bounded runtime/storage/route-family prep context only, and Python retirement stays executable as blocked-by-current-repo-truth.

The Phase 5 completion readiness truth audit is **not** Phase 5 decommission, **not** restore/import runtime closeout, **not** public Python router rollback restoration, **not** storage/artifact ownership handoff, **not** Rust-only production verification, and **not** Python retirement; runtime/scheduler handoff is source-bound ready for the runtime lane only.


G038 media route-family retirement refresh: media metadata-list/upload/file-serving/delete now routes to Rust with no mounted Python media rollback target; `backend/app/main.py` no longer imports or includes `media.router`, and `backend/app/routers/media.py` is compatibility/reference only. Generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, broad `/api`, scheduler/worker/runtime handoff, approval/review closure, Phase 5 decommission, and Python retirement remain explicit nonclaims.

G047 public data ingress retirement refresh: `public_route_family_contracts.rs`, `public_route_family_migration_contracts.json`, and `audit_backend_rust_public_route_family_matrix_truth.py` keep the remaining public route-family migration matrix executable: auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, characters, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin, media metadata-list/upload/file-serving/delete, moments/diary public HTTP, and public `/api/v1/data` read/status/download plus exact backup/export/restore/import ingress route families are Rust-owned without mounted Python rollback targets; all public `/api/v1/data` ingress routes now use exact Rust gateway routes with no mounted Python `/api/v1/data` public ingress rollback target, while restore/import runtime closeout beyond those routes, scheduler/runtime, storage/artifact handoff, broad `/api`, approval/review closure, and Python retirement remain nonclaims. media now has gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list, POST/OPTIONS /api/v1/media/upload multipart upload, and UUID GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete exceptions in `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`. Rust route-scoped user upload/delete writes file and MediaAsset rows while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api remain outside this slice. moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target while cron generation, TaskIQ worker execution, and moments AI-reply worker ownership remain Python-owned residuals; moments/diary now have direct Rust public HTTP route registration in `rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs`.

G043 memory route-family retirement refresh: `audit_backend_rust_memory_route_family_contract_truth.py`, `memory_route_family_contracts.rs`, `memory_route_family_contracts.json`, `rust/crates/api-shell/src/public_api/memory.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, `backend/tests/contracts/test_memory_route_family_contracts.py`, `backend/tests/docs/test_audit_backend_rust_memory_route_family_contract_truth.py`, `route-owner-manifest-v0.md`, `verification-evidence.md`, and `phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md` keep the `/api/v1/memory` public route-family retirement executable. Memory public route-family retirement keeps vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, and best-effort structured-memory embedding side effects Rust-owned with no mounted Python memory rollback target while auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, broad `/api`, storage/artifact handoff, approval/review closure, and Python retirement remain nonclaims.

G032 admin route-family retirement refresh: auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, characters, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, and admin route families are Rust-owned without mounted Python rollback targets; media metadata-list/upload/file-serving/delete is Rust-owned with no mounted Python media rollback target, while backup public-read GETs, exact export trigger/download, exact backup trigger, exact restore trigger, and exact import trigger remain rollback-scoped hybrid exceptions. provider/model/prompt/settings residual write routes, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, and admin scheduler plus non-maintenance worker/runtime transfer remain blocked while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target. auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, moments/diary scheduler/runtime ownership, remaining simple CRUD, and admin scheduler plus non-maintenance worker/runtime transfer remain blocked while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target. admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, cleanup trigger POST, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now Rust-owned with no mounted Python admin rollback target for system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail in `rust/crates/api-shell/src/public_api/admin.rs` and `rust/crates/api-shell/src/public_api/mod.rs`.

The repo now also carries an execution-level addendum for the next branch of
work:

1. `phase3-prereq-execution-plan.md` defines the ordered deliverables required
   before any Rust production-write ownership.
2. `deploy-unit-inventory.md` is the first concrete artifact in that sequence
   and anchors deploy split work to current repo truth.
3. job semantics + storage migration ADRs are now expanded from templates into
   approval-ready drafts grounded in current Python runtime/storage evidence.
3a. `db-migration-ownership-adr-20260517.md` and `audit_backend_rust_db_migration_ownership_truth.py` now make Phase 1 DB/migration ownership explicit: Alembic/Python model remains schema truth, Rust SQLx direct queries require drift checks, and rollback-compatible migration policy is required before any Rust schema-owner claim.
3b. `audit_backend_rust_restore_no_dual_consumer_truth.py` now indexes the
   restore trigger/worker default guard after G062: `RUST_RESTORE_EXECUTOR_ENABLED`
   defaults on for candidate_write restore triggers, `PYTHON_RESTORE_WORKER_ENABLED`
   defaults off as opt-in rollback compatibility, the Python `restore_user_task`
   old-consumer path remains explicit, and the default-disabled old-consumer
   guard has unit-level evidence that it short-circuits before DB/restore work.
   Any future storage/artifact handoff must still prove live queue drain,
   no-dual-consumer observation, rollback after Rust effects, external sign-off,
   and route-owner manifest storage flip before owner transfer. The restore
   no-dual-consumer truth audit records Rust restore-worker default runtime only;
   it is **not** restore/import storage-artifact owner transfer, **not**
   backup/export/restore emitter shutdown, **not** scheduler handoff, **not**
   Python retirement, and **not** live queue-drain/no-dual proof for an already
   running deployment.

3g032. G032 retires the mounted Python admin rollback target: `backend/app/main.py` no longer imports or mounts `backend/app/routers/admin.py`, `backend/app/routers/admin_model_presets.py`, `backend/app/routers/admin_model_task_defaults.py`, or `backend/app/routers/admin_system_settings.py`; `/api/v1/admin*` system-settings, stats, users, model-presets, model-task-defaults, audit-logs, error-logs, and cleanup trigger routes are Rust-owned through the existing nginx exact/regex exceptions. The Python admin router files are compatibility/reference only. This is no mounted Python admin rollback target evidence, **not** broad Rust admin write/runtime cutover, **not** broad Rust admin runtime transfer beyond maintenance cleanup, **not** scheduler ownership transfer, **not** non-maintenance worker/runtime transfer, **not** admin/auth boundary merge, **not** storage/artifact handoff, **not** Phase 5 decommission, and **not** Python retirement.

3c. `audit_backend_rust_restore_handoff_evidence_truth.py` now makes the
   restore handoff evidence proof-gate explicit through
   `restore_handoff_evidence.rs`, `worker_handoff_evidence.rs`, and
   `worker_owner_flip_guard.rs` for the `restore_executor` domain. It records
   runnable restore worker unit evidence through `blackbox-rust-restore-worker`,
   the `rust-restore-worker-runtime` Docker target, entrypoint role mapping, and
   `run_restore_worker`, but this is not live old-consumer shutdown proof,
   queue-drain proof, or owner transfer. It records
   that future restore owner transfer still requires live old-consumer shutdown
   proof, queue drain/no-dual-consumer observation, restore status closeout
   parity, in-flight rollback policy, rollback-target evidence, stage-and-swap
   parity, import/restore closeout handoff, uploads extraction owner transfer,
   rollback after Rust restore effects, external storage sign-off, and
   route-owner manifest storage flip evidence. Current gates keep restore
   runtime handoff false, storage/artifact handoff false, and Python retirement
   false. The handoff proof-gate also now indexes
   `restore_stage_swap_parity_truth_ready` with
   `stage_and_swap_parity_plan_ready=true` while preserving
   `stage_and_swap_parity_ready=false`; this links the stage/swap proof packet
   into the larger restore handoff decision without claiming live owner
   transfer.
3d. `run_backend_rust_restore_handoff_runtime_probe.py` now records live
   Docker/Redis observation for the selected compose project before any restore
   owner-transfer claim. The latest local `blackbox-rust-drill` entrypoint-probe
   run used a locally wrapped Rust API image labelled
   `io.blackbox.runtime-unit=rust-restore-worker`, `RUST_RUNTIME_MODE=candidate_write`,
   `RUST_RESTORE_EXECUTOR_ENABLED=true`, and `PYTHON_RESTORE_WORKER_ENABLED=false`;
   it observed `restore_worker_container_ready=true`,
   `python_old_restore_consumer_shutdown_proof_ready=true`,
   `queue_drain_no_dual_consumer_observation_ready=true`, and
   `restore_executor_live_handoff_ready=true` for that selected drill stack. This
   is still a live probe only: it is not restore/import execution, not
   status-closeout parity, not rollback-after-Rust-effects evidence, not
   storage/artifact ownership handoff, not broad public `/api` cutover, not a
   published official restore-worker image proof, and not Python retirement.
3d-a. `run_backend_rust_restore_worker_repo_target_probe.py` and
   `audit_backend_rust_restore_worker_repo_target_probe_truth.py` now record
   the sharper repo-target proof boundary for restore worker runtime promotion.
   The repo shape is present: `Dockerfile` declares `rust-restore-worker-runtime`,
   `docker-compose.yml` builds `blackbox-rust-restore-worker` from
   `${BLACKBOX_RUST_RESTORE_WORKER_BUILD_TARGET:-rust-restore-worker-runtime}`,
   and the entrypoint maps `BLACKBOX_RUNTIME_ROLE=rust-restore-worker` to
   `BLACKBOX_RUST_ROLE=restore-worker`. The executable runner is
   `python3 scripts/run_backend_rust_restore_worker_repo_target_probe.py --artifacts-dir .omx/artifacts/restore-worker-repo-target-live-probe`,
   which expands the proof into repo-target build, tmp-drill stack image
   selection, compose start, and restore handoff runtime probe, with an
   explicit Rust builder registry metadata preflight. The latest repo-native
   image proof attempt still ran `docker manifest inspect rust:1.90-slim` before
   `docker build --build-arg RUST_BUILDER_IMAGE=rust:1.90-slim --target rust-restore-worker-runtime -t local/blackbox-rust-restore-worker:repo-target-probe .`
   and then prepared the drill override with
   `blackbox-rust-restore-worker=local/blackbox-rust-restore-worker:repo-target-probe`,
   but the build/live drill stopped before Docker build because Docker could not
   resolve `rust:1.90-slim` metadata from `registry-1.docker.io` and returned
   `Client.Timeout exceeded while awaiting headers`. Current repo truth is therefore
   `rust_builder_registry_metadata_ready=false`,
   `repo_target_build_ready=false` and
   `official_restore_worker_image_proof_ready=false`. The existing Rust
   materializer/probe pair `restore_worker_repo_target_readiness.rs` and
   `restore_worker_repo_target_readiness_probe.rs` is now bound by the audit as
   `restore_worker_repo_target_readiness_ready=true`, but that is Rust
   proof-shape evidence only; this blocker record is not restore runtime
   handoff, not storage/artifact handoff, not broad public `/api` cutover, and
   not Python retirement.
3d-b. `materialize_backend_rust_phase_e_current_packets.py` now recreates the
   ignored fixed current evidence inputs consumed by restore/media/storage
   audits: `.omx/artifacts/restore-handoff-current/summary.json` and
   `.omx/artifacts/media-current/summary.json`. It binds fresh restore
   handoff, restore live-probe, media-owner, broad-API, public route-family,
   route-owner schema, and storage-artifact blocker source summaries into
   evidence-ref packets only. The materialized packets can make
   `restore_handoff_evidence_current_ready=true` and `media_current_ready=true`,
   but they explicitly preserve the stop-lines: not restore/import execution,
   not restore runtime handoff, not media generated-image/runtime handoff,
   not media auto-tag/Vision side-effect ownership, not broad storage/artifact ownership handoff, not broad `/api` cutover, and not
   Python retirement.
3e. `audit_backend_rust_restore_closeout_plan_parity_truth.py` now makes the
   restore closeout plan parity proof-gate explicit. It ties Rust
   `restore_closeout_plan.rs`, the internal candidate-write closeout-plan route,
   Python `_validate_candidate_restore_closeout_plan`, Python
   `_apply_restore_job_closeout`, and the focused Rust/Python tests into one
   evidence packet. This proves only
   `restore_status_closeout_parity_plan_ready=true`: Rust can preview the
   completed/failed AsyncJob closeout shape plus restoring-to-active user status
   reset, the Rust restore runtime completion path now uses that same
   `restore_closeout_plan.rs` planner before updating AsyncJob/user status, and
   Python validates identity/status/result/error shape before using that
   candidate plan or falling back to Python closeout. It deliberately keeps
   `restore_status_closeout_parity_ready=false`; this is not live
   restore/import status closeout handoff, not restore runtime ownership
   handoff, not storage/artifact handoff, not broad public `/api`
   cutover, and not Python retirement.
3f. `audit_backend_rust_restore_rollback_policy_truth.py` now makes the restore
   rollback policy proof-gate explicit. It ties the
   `restore_trigger_to_python_taskiq` and `restore_artifact_execute` runtime
   contracts, `worker_owner_flip_guard.rs`, `restore_handoff_evidence.rs`, and
   the restore trigger gateway rollback runbook into one evidence packet. This
   proves only `restore_in_flight_rollback_policy_plan_ready=true`: current
   contracts keep Python as rollback target, require drain/dead-letter behavior
   before Rust restore executor adoption, and preserve route-specific gateway
   rollback without broad `/api` cutover. It also records
   `restore_after_effects_input_evidence_ready=true`: the restore execute
   response and closeout path now preserve upload-stage effect inputs for a
   future rollback-after-Rust-effects drill. It deliberately keeps
   `restore_in_flight_rollback_policy_ready=false` and
   `rollback_after_rust_restore_effects_ready=false`; this is not live
   rollback-after-Rust-effects evidence, not restore runtime ownership handoff,
   not storage/artifact handoff, and not Python retirement.
3g. `audit_backend_rust_restore_stage_swap_parity_truth.py` now makes the
   restore stage-and-swap parity proof-gate explicit. It ties Rust
   `stage_restore_upload_files`, the internal candidate-write
   `restore/upload-stage` and `restore/import-upload-stage` adapters, Python
   `_candidate_restore_upload_stage_or_false`, Python
   `_candidate_import_upload_stage_or_false`, and the focused Rust/Python tests
   into one evidence packet. This proves only
   `stage_and_swap_parity_plan_ready=true`: Rust validates archive readability,
   `data.json`, and upload entry safety before touching scratch/uploads dirs,
   stages under request-scoped scratch dirs, swaps through backup dirs, echoes
   `user_id`/`filename`, and Python revalidates response shape, identity,
   staged file set, replacement flag, and staged-file visibility before
   skipping fallback upload extraction. The Rust restore runtime execute
   response now echoes `staged_upload_files` plus
   `replaced_existing_uploads` from that same `stage_restore_upload_files`
   result so later rollback-after-effects drills can point at concrete restore
   upload effects instead of inferring them from worker completion. It deliberately keeps
   `stage_and_swap_parity_ready=false` and
   `uploads_extraction_owner_transfer_ready=false`; this is not live uploads
   extraction owner transfer, not restore runtime ownership handoff, not
   storage/artifact ownership handoff, and not Python retirement.
3h. `audit_backend_rust_restore_after_effects_rollback_acceptance.py` now makes
   the restore after-effects rollback acceptance proof shape explicit. It
   records the required future evidence ids
   `official_restore_worker_image_proof`,
   `rust_restore_execution_effects_packet`,
   `same_effects_python_rollback_visibility`,
   `no_dual_consumer_or_duplicate_closeout_after_rollback`,
   `external_storage_signoff_for_restore_transfer`, and
   `route_owner_manifest_restore_storage_flip`; current repo truth keeps
   `rollback_after_rust_restore_effects_ready=false` and
   `uploads_extraction_owner_transfer_ready=false`. The matching
   proof-shape audit scripts/tests are indexed, and the coverage now requires
   their required dependency terms so stale sub-audits cannot satisfy the top
   level. Current packets can mark narrow prerequisite rows ready:
   `official_restore_worker_image_proof` and
   `rust_restore_execution_effects_packet` from
   `.omx/artifacts/restore-execution-effects-live-packet-current/summary.json`,
   `same_effects_python_rollback_visibility` from
   `.omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json`,
   and `no_dual_consumer_or_duplicate_closeout_after_rollback` from
   `.omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json`.
   The official-image row is scoped to current live restore-worker
   image/process proof from the execution packet, not repo-target
   build/registry proof. `external_storage_signoff_for_restore_transfer` and
   `route_owner_manifest_restore_storage_flip` remain missing, and the current
   packets are partial prerequisites only: this proof shape is not restore runtime handoff, not
   storage/artifact ownership handoff, not broad `/api` cutover, and not
   Python retirement.
3i. `audit_backend_rust_restore_execution_effects_packet_truth.py` now makes
   the restore execution effects packet proof shape explicit before the live
   drill exists. It verifies that the restore worker envelope carries
   `user_id/job_id/filename`, the Rust execute response now also carries
   `user_id`, `filename`, `staged_upload_files`,
   `replaced_existing_uploads`, `queued_rebuild_jobs`, warnings, and
   error/status fields, and the closeout path serializes the same execution
   result/error payload. This proves only
   `rust_restore_execution_effects_packet_shape_ready=true`; it deliberately
   keeps `rust_restore_execution_effects_packet_ready=false` until a live
   packet exists; that shape proof remains not live Rust restore execution, not
   rollback-after-effects evidence, not restore runtime handoff, not
   storage/artifact handoff, not broad public `/api` cutover, and not Python
   retirement.
   `materialize_backend_rust_restore_execution_effects_live_packet.py` can bind
   an observed live restore-worker closeout into
   `.omx/artifacts/restore-execution-effects-live-packet-current/summary.json`
   for that audit. The current scratch packet records a manual
   `rust.restore.execute` envelope against the rebuilt local restore-worker
   image and therefore can set
   `rust_restore_execution_effects_packet_ready=true` for the execution-effects
   packet only. It explicitly does not prove public restore-trigger enqueue
   routing, broad `/api` restore routing, rollback-after-effects readiness,
   uploads extraction owner transfer, restore runtime handoff,
   storage/artifact handoff, or Python retirement.
3j. `audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py`
   now makes the same-effects Python rollback visibility proof shape explicit.
   It verifies that Python visibility checks re-use the same user upload root,
   reject path escapes, require the same staged file set, and construct/consume
   the future visibility packet against the same `user_id`, `job_id`, `filename`,
   `staged_upload_files`, `replaced_existing_uploads`, and
   `queued_rebuild_jobs` recorded by restore execution. The future packet must
   also report `python_visible_upload_paths` matching those staged files with no
   fallback re-extraction or orphan upload observation, while keeping the
   route-specific restore-trigger rollback framed as Python runtime/storage
   ownership. This proves only
   `same_effects_python_rollback_visibility_shape_ready=true`; it deliberately
   keeps `same_effects_python_rollback_visibility_ready=false` and remains not
   rollback-after-effects evidence, not uploads extraction owner transfer, not
   restore runtime handoff, not storage/artifact handoff, not broad `/api`
   restore routing, and not Python retirement.
   `materialize_backend_rust_restore_same_effects_visibility_packet.py` can now
   bind the current restore execution-effects packet into
   `.omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json`
   by checking that the staged upload paths from the same
   `user_id/job_id/filename` are visible under the Python rollback upload root.
   The current packet sets
   `same_effects_python_rollback_visibility_ready=true` for that narrow
   same-effects visibility gate only and inherits the current manual
   restore-execution packet's
   `official_restore_worker_image_proof_ready=true` plus
   `rust_restore_execution_effects_packet_ready=true`. It explicitly remains
   source-limited to a manual `rust.restore.execute` envelope and does not prove
   public restore-trigger enqueue routing, broad `/api` restore routing,
   final rollback-after-effects acceptance, uploads extraction owner transfer,
   restore runtime handoff, storage/artifact handoff, or Python retirement.
3k. `audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py` now
   makes the no-dual / duplicate-closeout after rollback proof shape explicit.
   It ties `worker_owner_flip_guard.rs`, `worker_handoff_evidence.rs`,
   `restore_handoff_evidence.rs`, `candidate_write.rs`,
   `restore_closeout_plan.rs`, the no-dual guard audit, the rollback-policy
   audit, the same-effects Python rollback visibility packet, and the
   after-effects acceptance shape into one future live observation contract:
   queue drain/no-dual-consumer observation must survive rollback for the same
   restore identity and same visible upload effects, and exactly one AsyncJob
   closeout writer/count must be proven for that `job_id`. This proves only
   `no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready=true`;
   it deliberately keeps
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false`,
   `queue_drain_no_dual_consumer_observation_ready=false`, and
   `restore_executor_live_handoff_ready=false`. This is not live
   rollback-after-effects evidence, not restore runtime handoff, not
   storage/artifact handoff, not broad `/api` restore routing, and not Python
   retirement.
   `run_backend_rust_restore_exact_route_rollback_event.py` can now render the
   current gateway config into the scratch gateway, temporarily roll only exact
   `/api/v1/data/restore` from Rust to Python, verify broad `/api/` still points
   at the Python default upstream, reload nginx, and restore the scratch gateway
   config. `materialize_backend_rust_restore_no_dual_closeout_observation_packet.py`
   then binds that rollback event with the current restore execution-effects
   packet, same-effects visibility packet, runtime no-dual probe, and AsyncJob
   closeout row into
   `.omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json`.
   The current packet flips only
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`,
   `queue_drain_no_dual_consumer_observation_ready=true`, and
   `restore_executor_live_handoff_ready=true`; it still keeps
   `rollback_after_rust_restore_effects_ready=false`,
   `restore_runtime_handoff_ready=false`,
   `storage_artifact_handoff_ready=false`, and `python_retirement_ready=false`.
3l. `audit_backend_rust_restore_external_storage_signoff_truth.py` now makes
   the restore external storage sign-off proof shape explicit. It ties the
   restore row in `storage_artifact_handoff_contracts.json`,
   `restore_handoff_evidence.rs`, `storage-migration-adr-template.md`,
   `route-owner-approval-packet-20260328.md`, the after-effects acceptance
   audit, the restore execution effects packet, the same-effects Python
   rollback visibility packet, and the no-dual / duplicate-closeout proof shape
   into one future approver-verdict contract: the sign-off must name the
   restore/upload extraction transfer boundary, accepted artifact classes,
   accepted upload effect paths, restore execution effects packet ref,
   same-effects Python rollback visibility packet ref, no-dual/duplicate-
   closeout observation ref, fallback/orphan observations, remaining
   preconditions, and the route-owner manifest flip reference. This proves only
   `external_storage_signoff_for_restore_transfer_shape_ready=true`; it
   can also report partial current dependency rows ready from the current
   execution-effects, same-effects visibility, and no-dual closeout packets:
   `partial_restore_signoff_dependency_rows_ready=true` with
   `rust_restore_execution_effects_packet_ready=true`,
   `same_effects_python_rollback_visibility_ready=true`, and
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`. These
   rows are partial prerequisites only and deliberately keep
   `external_storage_signoff_for_restore_transfer_ready=false`,
   `external_storage_signoff_verdict_ready=false`, and
   `route_owner_manifest_restore_storage_flip_ready=false`. This is not
   external approver sign-off, not rollback-after-effects evidence, not
   restore runtime handoff, not storage/artifact handoff, not broad `/api`
   cutover, and not Python retirement.
3m. `audit_backend_rust_restore_manifest_storage_flip_truth.py` now makes the
   route-owner manifest restore storage flip proof shape explicit. It verifies
   that the current route-owner manifest still keeps exact restore trigger
   storage/artifact ownership, restore/import writes, and backup/export/restore
   storage handoff as Python-owned until the restore after-effects,
   external-signoff, and manifest-flip gates close. The external-signoff
   dependency is now inherited as the same restore execution effects packet,
   same-effects Python rollback visibility packet, no-dual observation,
   accepted upload effect paths, and fallback/orphan observations that the
   approver accepted. It also defines the future manifest update fields: route
   family, all owner dimensions, rollback target, accepted evidence refs,
   those proof refs/observations, approval ref, audit command, and stop line. This
   also binds the Rust materialized proof-shape sources
   `restore_manifest_storage_flip_readiness.rs` and
   `restore_manifest_storage_flip_readiness_probe.rs`, proving
   `restore_manifest_storage_flip_readiness_ready=true`. This proves only
   `route_owner_manifest_restore_storage_flip_shape_ready=true`;
   it can also report partial current dependency rows ready from the same
   current packets:
   `partial_restore_signoff_dependency_rows_ready=true` with
   `rust_restore_execution_effects_packet_ready=true`,
   `same_effects_python_rollback_visibility_ready=true`, and
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`. These
   rows are partial prerequisites only and deliberately keep
   `route_owner_manifest_restore_storage_flip_ready=false`,
   `storage_artifact_handoff_ready=false`, and
   `broad_public_api_cutover_ready=false`. This is not route-owner manifest
   storage flip, not storage/artifact handoff, not broad `/api` cutover, and
   not Python retirement.
4. `control-plane-rollback-runbook.md`, `shadow-mirror-policy.md`, and
   `rollback-drill-plan.md` now fill the remaining Phase 3 control-plane
   artifact gaps called out by the execution addendum.
5. `scripts/render_backend_rust_rollback_drill_bundle.py` +
   `rollback-drill-dry-run-template.md` now make the current rollback-drill
   evidence bundle shape executable and regenerable for the approved narrow
   candidate domains, while still stopping short of claiming that a real drill
   has been recorded.
6. `scripts/render_backend_rust_route_owner_switch_bundle.py` +
   `route-owner-switch-dry-run-template.md` now make the current narrow
   route-owner switch artifact executable and regenerable without claiming a
   broader public `/api` cutover.
7. `route-owner-switch-live-exercise-20260328.md` now records that the
   current draft narrow candidate-write switch scaffold has been exercised live
   across `chat_message_stream`, `token_usage_ledger`, and
   `memory_writeback`, while still stopping short of any approved cutover
   claim.
8. `route-owner-approval-packet-20260328.md` now aggregates the current
   manifest, approval-ready drafts, accepted auth gate, recorded rollback
   drills, and live switch-scaffold exercise into one reviewer-facing packet,
   while still marking sign-off as pending.
9. `first-live-shadow-sample-set-packet-20260328.md` now collects the first
   shadow-safe sample-set review packet, tied to the governing policy,
   reviewed fixture corpora, and current narrow-lane boundary evidence, while
   still marking approver review as pending.
10. `audit_backend_rust_phase_a_signoff_scaffolds.py` now audits those pending
    Phase A sign-off scaffolds directly across
    `route-owner-approval-packet-20260328.md`,
    `first-live-shadow-sample-set-packet-20260328.md`,
    `job-semantics-adr-template.md`, and
    `storage-migration-adr-template.md` so branch summaries cannot silently
    describe them as approved, still marking sign-off as pending, still
    marking approver review as pending, and does not convert Phase A artifacts
    into approved cutover proof.
11. Python candidate-write client consumes domain-scoped service upstreams
   (`CHAT_API_UPSTREAM`, `TOKEN_USAGE_API_UPSTREAM`, and
   `MEMORY_WRITEBACK_API_UPSTREAM`) only for private service-to-service calls.
   Every candidate-write call carries `BLACKBOX_INTERNAL_SERVICE_TOKEN`, and
   Rust rejects the entire `/_internal/candidate-write/*` family when that
   credential is missing or invalid. The public gateway independently returns
   404 for that prefix and has no proxy exceptions. `BACKUP_READ_API_UPSTREAM`
   continues to scope the separately reviewed backup read routes, while
   `RUST_CANDIDATE_WRITE_BASE_URL` remains the private generic fallback. The
   Python app no longer mounts `internal_candidate_write.router`; the router
   file remains compatibility/reference code only.
12. The shared runtime ownership truth-source still records that backup
   public-read shadow compare remains a Rust **internal control-plane only**
   surface, while the shipped gateway now also routes the narrow public
   `/api/v1/data` backup public-read/download/status GET family (`/backups`,
   `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`) to Rust.
   Restore/import runtime closeout, scheduler/runtime, storage/artifact
   ownership, and broad rollback authority remain Python-owned below those
   exact public ingress rows.
13. `storage-mixed-old-new-artifact-drill-20260331.md` now records that Python
    backup discovery, export visibility, and upload extraction still work
    against Rust-compatible artifact layout under the current Python-owned
    storage contract, while still stopping short of any storage/artifact owner
    transfer claim.
14. `memory-writeback-rollback-drill-20260328.md` now records one live
  gateway-only rollback drill for the narrow `memory_writeback`
  candidate-write lane, including no-deps gateway flip/rollback evidence,
  probe parity, and queue-emitter proof, while still stopping short of any
  broad public `/api`, storage/artifact, or Phase 5 claim.
15. `chat-message-stream-rollback-drill-20260328.md` now records one live
  gateway-only rollback drill for the narrow `chat_message_stream`
  candidate-write lane, including no-deps gateway rollback/restore evidence
  plus assistant-message persistence proof, while still stopping short of any
  public `/api/v1/conversations` cutover or broader SSE-ownership claim.
16. `token-usage-rollback-drill-20260328.md` now records one live gateway-only
  rollback drill for the narrow `token_usage_ledger` candidate-write lane,
  including no-deps gateway flip/rollback evidence plus Python/Rust ledger
  write proof, while still stopping short of any broad public `/api`,
   storage/artifact, or Phase 5 claim.
17. `deploy-unit-restart-drill-20260331.md`
  now records one repo-local live deploy-split drill showing every current
  runtime unit (`blackbox-api`, `blackbox-worker`, `blackbox-scheduler`,
  `blackbox-frontend`, `blackbox-rust-api`,
  `blackbox-rust-memory-writeback-worker`, `blackbox-gateway`) can be
  force-recreated with `docker compose --env-file <effective-env> up -d
  --no-deps --force-recreate <service>` while sibling runtime services and
  dependency services keep their container ids. The same artifact also records
  that `.env.dev` had to be rewritten to compose-safe service hosts for
  containerized DB/Redis connectivity, without mutating the user’s local
  working env file.
17. `public-auth-gateway-verification.md` now records the current
   register → login → refresh → GET/PATCH `/me` manual checklist through the
   nginx gateway, while `backend/tests/integration/test_rust_public_auth_contract.py`
   and `e2e/tests/auth-gateway.spec.ts` provide opt-in automation around the
   same auth hybrid lane.
17a. `audit_backend_rust_auth_hybrid_truth.py` now audits `nginx.conf`,
   `docker-entrypoint.sh`, `route-owner-manifest-v0.md`,
   `public-auth-gateway-verification.md`,
   `control-plane-rollback-runbook.md`, `auth-compat-gate-notes.md`, and the
   superseded auth owner-boundary / current guardrail plan docs under
   `.omx/plans/` so the narrow auth route-family hybrid stays grounded as a
   rollback-safe exception rather than drifting back into Python-only auth
   assumptions, broad public cutover, or Python retirement claims.
18. `route-owner-approval-packet-20260328.md` and
   `phase5-decommission-blockers-20260329.md` now explicitly treat auth as a
   gateway default → Rust hybrid route-family that still keeps Python rollback
   dependency, rather than as a future Python-only handoff.
19. `audit_backend_rust_auth_review_evidence.py` now makes the reviewer-facing
   auth packet/blocker audit executable, so README-level migration summaries
   point back to a repo-backed check instead of narrating auth closeout from
   prose alone.
19a. `public-backup-read-gateway-verification.md` now records the current
   login → GET `/api/v1/data/backups` → GET `/api/v1/data/exports` → GET
   `/api/v1/data/jobs/{job_id}` operator checklist through the nginx gateway,
   while `backend/tests/integration/test_rust_public_backup_read_contract.py`
   provides opt-in automation around the same narrow read-only hybrid lane.
19b. `audit_backend_rust_backup_public_read_hybrid_truth.py` now audits
   `nginx.conf`, `docker-entrypoint.sh`, `route-owner-manifest-v0.md`,
   `public-backup-read-gateway-verification.md`,
   `control-plane-rollback-runbook.md`, and the opt-in backup public-read smoke
   test so the narrow backup public-read/download/status GET family stays
   grounded as a no-mounted-public-ingress route-family exception rather than drifting into
   backup/export/restore write handoff outside exact public ingress rows,
   restore/import runtime closeout, storage/artifact transfer, or Python
   retirement claims.
19c. `route-owner-approval-packet-20260328.md` now records the current backup
   public-read GET-family hybrid as a separate reviewer-facing closeout item so
   approval narratives can freeze `BACKUP_READ_API_UPSTREAM` / rollback scope
   without drifting into write/runtime/storage or broad public `/api` claims.
19d. `audit_backend_rust_backup_public_read_review_evidence.py` now audits the
   reviewer-facing backup public-read packet/blocker/README/verification chain
   so summary layers keep that narrow GET-family hybrid frozen as review
   evidence only, not write/runtime/storage handoff, broad public `/api`
   cutover, or Python retirement.
19e. `backup-public-read-live-rollback-drill-20260406.md` now records a real
   gateway-only Rust → Python rollback and Rust restore for the narrow backup
   public-read GET-family hybrid, with container-id evidence and repeated GET
   probes that stay explicitly beneath write/download/storage and Phase 5
   stop-lines. That recorded drill is grounded in the dedicated
   `blackbox-backup-read-rollback-drill` artifact-local compose stack using
   `compose-effective-baseline.env` / `compose-effective-rollback.env`, distinct
   from the current `blackbox-rust-drill` tmp cleanup probe.
19f. `audit_backend_rust_backup_public_read_live_rollback.py` now audits that
   recorded gateway-only rollback/restore evidence across the route-owner
   packet, Phase 5 blocker matrix, operator checklist, README, and verification
   map so summary layers keep it framed as route-family-specific rollback proof
   only.
19g. `audit_backend_rust_broad_public_api_blocker_truth.py` now audits
   `nginx.conf`, `docker-entrypoint.sh`, `backend/app/main.py`,
   `route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`,
   `public-backup-read-gateway-verification.md`, and the Phase 5 blocker
   matrix so the broad public `/api` Python-default stop-line stays
   executable, with auth and backup public-read still framed as narrow hybrid
   exceptions only rather than broad cutover progress.
19h. `audit_backend_rust_auth_retirement_blocker_truth.py` now audits
   `phase5-decommission-blockers-20260329.md`,
   `audit_backend_rust_auth_hybrid_truth.py`,
   `audit_backend_rust_auth_review_evidence.py`, and the README /
   verification summary layers so the top-level auth-retirement stop-line
   stays executable as Rust-owned auth route-family + retired Python auth
   rollback target + reviewer-facing evidence only, rather than drifting into
   broad public `/api` cutover, live approver sign-off, or retirement claims.
20. `audit_backend_rust_phase_a_signoff_scaffolds.py` now audits the pending
   Phase A sign-off metadata across the route-owner packet, first shadow review
   packet, and job/storage ADRs — including the storage row’s
   cleanup-authority live field evidence, both cleanup-authority audits, the
   same-stack degraded-at-probe truth plus the later repaired live
   boot/repair context, the fresh healthy-at-probe refresh, the current
   shared-storage visibility evidence, and the still-pending
   cleaner-handoff gating — so summary layers cannot silently drift into
   approved-state narration.
21. `audit_backend_rust_phase5_blocker_truth.py` now audits the top-level
   `phase5-decommission-blockers-20260329.md` matrix against the executable
   auth review, auth-retirement blocker, Phase A sign-off,
   `audit_backend_rust_storage_artifact_blocker_truth.py` storage/artifact
   blocker decomposition, and
   `audit_backend_rust_gate_b5_release_proof.py` Gate B.5 release-proof guards,
   and can also surface `phase5_current_partial_progress` with
   `phase5_completion_truth_ready=true`,
   `phase_e_g_current_partial_progress_ready=true`,
   `remaining_flow_plan_current_partial_progress_ready=true`,
   `full_replacement_current_plan_partial_progress_ready=true`,
   `full_replacement_current_plan_truth_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`,
   `leader_only_f3_cutover_still_blocked=true`, and
   `phase_e_g_gap_closure_still_blocked=true` as approval-first planning truth
   only plus bounded
   runtime/storage/route-family prep context only,
   including the same-stack repaired cleanup live boot/repair operational
   context plus the fresh healthy-at-probe refresh and the current
   shared-storage visibility evidence that still sit beneath the
   storage/artifact blocker chain as operational context only rather than
   handoff proof, so Phase 5 blocker summaries cannot collapse back into vague
   pending prose while broad public `/api` cutover, storage/artifact ownership
   handoff, and Python retirement still blocked.
22. `audit_backend_rust_backup_shadow_closeouts.py` now audits
   `backup-job-status-shadow-compare-closeout.md`,
   `export-history-shadow-compare-closeout.md`, and
   `backup-list-shadow-compare-closeout.md` so those backup public-read shadow
   closeouts stay frozen as Rust internal-control-plane-only stop lines rather
   than being re-narrated as public `/api/v1/data` owner transfer or
   storage/runtime handoff.
   This audit is **not** public `/api/v1/data` owner transfer.
23. `audit_backend_rust_memory_rebuild_phase_c_truth.py` now audits the
   narrow C1 memory-runtime truth record
   `memory-rebuild-runtime-phase-c-blockers-20260331.md` against
   `route-owner-approval-packet-20260328.md`,
   `job-semantics-adr-template.md`, and
   `phase5-decommission-blockers-20260329.md` so summary layers stay beneath
   the executable storage/artifact blocker decomposition instead of drifting
   back into either “full blocker” prose or full-domain handoff overclaim.
   This audit is **not** full public `/api/v1/memory` route-family cutover,
   **not** full `memory_rebuild_runtime` domain handoff, **not**
   storage/artifact ownership handoff, and **not** Python retirement.
23a. `phase-c-read-internalization-20260411.md` now freezes the full landed
   Phase C read/control-plane truth: C1 stays narrow for vectors-only memory
   runtime, while C2/C3 add fixture-backed provider/model-preset/prompt /
   settings-model / character / conversation / message-history internal parity
   contracts in Rust `api-shell` without claiming public route transfer.
24. `audit_backend_rust_backup_shadow_owner_truth.py` now audits
   `route-owner-manifest-v0.md`, `deploy-split-review.md`,
   `deploy-unit-inventory.md`, and `phase5-decommission-blockers-20260329.md`
   so the backup public-read shadow lane stays grounded as Rust internal
   control-plane beneath the exact Rust public `/api/v1/data` ingress rows
   and executable storage/artifact blocker decomposition, without drifting into
   restore/import runtime closeout, storage/artifact handoff, broad `/api`
   completion, or Phase 5 decommission claims.
25. `audit_backend_rust_storage_compatibility_truth.py` now audits
   `storage-mixed-old-new-artifact-drill-20260331.md`,
   `storage-migration-adr-template.md`,
   `route-owner-approval-packet-20260328.md`,
   `storage_compatibility_readiness.rs`,
   `storage_compatibility_readiness_probe.rs`, and
   `phase5-decommission-blockers-20260329.md`; the audit requires
   `storage_compatibility_rust_readiness_ready=true` so the recorded mixed
   old/new storage drill stays grounded as compatibility-only Rust-materialized
   support for the current Python-owned storage chain rather than drifting into
   cleanup-handoff, external storage sign-off, route-owner manifest storage
   flip, artifact owner transfer, or decommission claims.
26. `audit_backend_rust_cleanup_authority_truth.py` now audits
   `backend/app/services/backup.py`,
   `backend/app/services/backup_catalog.py`,
   `storage-migration-adr-template.md`,
   `storage-mixed-old-new-artifact-drill-20260331.md`,
   `route-owner-approval-packet-20260328.md`,
   `phase5-decommission-blockers-20260329.md`,
   `control-plane-rollback-runbook.md`, and
   `rollback-drill-dry-run-template.md` so cleanup authority stays grounded as
   Python-only with rollback-side singularity checks; the Rust cleanup
   retention execute response now exposes removed-path confinement,
   same-user scope enforcement, and outside-scope skip-count evidence for
   future cleanup-authority proof packets, while old-cleaner disablement
   remains a still-missing future proof rather than a completed storage
   handoff.
26a. `audit_backend_rust_cleanup_handoff_feasibility_truth.py` now audits
   `backend/app/config.py`,
   `backend/app/services/backup.py`,
   `backend/app/services/backup_catalog.py`,
   `rust/crates/api-shell/src/cleanup_plan.rs`,
   `rust/crates/api-shell/src/candidate_write.rs`,
   `cleanup_handoff_feasibility_readiness.rs`,
   `cleanup_handoff_feasibility_readiness_probe.rs`,
   `cleanup_handoff_current_summary_probe.rs`,
   `storage-migration-adr-template.md`,
   `storage-mixed-old-new-artifact-drill-20260331.md`,
   `route-owner-manifest-v0.md`, and
   `phase5-decommission-blockers-20260329.md` so the repo explicitly records
   that an operator-controlled `PYTHON_STORAGE_CLEANUP_ENABLED` scaffold still
   exists with default `True`, and `RUST_STORAGE_CLEANUP_OWNER_ENABLED` now
   exists with default `False` as a standalone cleanup owner switch; unit tests
   lock that Python cleanup only stops when that Rust-owner switch is enabled in
   `candidate_write` mode, and that the disabled path still lets
   `backup_user_task`, `backup_cron_task`, and `export_user_task` succeed with
   zero cleaned artifacts without calling the old cleaner, while Rust cleanup
   candidate collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives
   and export cleanup to `{job_id}.tar.gz` UUID archives, while restore staging
   scratch dirs and generated-image upload candidates remain covered, and Rust candidate backup/export/restore-stage/generated-image
   retention execution is candidate_write-gated prep with per-cleanup executable
   safety observations whose observation says it does not prove DB metadata
   orphan absence, but no cleanup-handoff runner is recorded yet. The Rust
   cleanup handoff evaluator now requires
   per-artifact old-cleanup disablement plus no-duplicate-deletion/orphan
   evidence; aggregate cleanup-disablement prose alone cannot pass the gate. The
   Rust cleanup-handoff feasibility readiness materializer/probe now bind that
   blocked-state packet as `cleanup_handoff_feasibility_rust_readiness_ready=true`
   while keeping cleanup authority handoff, old Python cleanup disablement,
   storage/artifact handoff, route-owner manifest storage flip, external
   signoff, rollback after real handoff, broad `/api` cutover, Phase 5
   decommission, and Python retirement false. The
   optional Rust cleanup-owner candidate scaffold remains preparation-only
   context rather than live docker inspect evidence, the optional resolved compose
   storage visibility remains scaffold-only compose shape rather than live
   docker inspect evidence, and therefore there is still no truthful live
   cleanup-handoff proof runner. The cleanup handoff current summary probe
   materializes typed prerequisite evidence and compact JSON for audit capture
   only; even when all downstream reference options are supplied it does not
   prove live cleanup handoff and keeps storage/artifact handoff, broad `/api`,
   and Python retirement false.
26b. `audit_backend_rust_cleanup_handoff_missing_primitives.py` now audits
   `storage-migration-adr-template.md`,
   `storage-mixed-old-new-artifact-drill-20260331.md`,
   `cleanup-authority-live-field-evidence-20260407.md`,
   `route-owner-approval-packet-20260328.md`,
   `phase5-decommission-blockers-20260329.md`,
   `prepare_backend_rust_tmp_drill_stack.py`, and
   `verification-evidence.md`; it now also binds
   `cleanup_missing_primitives_readiness_probe.rs` and requires
   `cleanup_missing_primitives_readiness_probe_ready=true` as Rust
   blocker-shape evidence only, so the repo explicitly records that the
   current `blackbox-rust-drill` tmp stack still does **not** truthfully
   support a cleanup-handoff proof runner. The new optional Rust cleanup-owner
   candidate mount scaffold and optional resolved compose storage visibility
   remain preparation-only context and scaffold-only compose shape rather than
   live owner-switch or docker inspect proof; generated-image rollback
   visibility prepare evidence is recorded as prep-only delete-request
   materialization rather than post-handoff rollback visibility proof, and so
   the exact five missing primitives plus ready-now next steps stay executable
   and non-overclaiming. This is not cleanup handoff, not storage handoff, and
   not Python retirement.
27. `audit_backend_rust_media_owner_truth.py` now audits
   `backend/app/services/chat.py`,
   `backend/app/services/image_gen.py`,
   `backend/app/routers/media.py`,
   `backend/app/services/media.py`,
   `backend/app/models/media.py`,
   `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`,
   `route-owner-manifest-v0.md`, and
   `phase5-decommission-blockers-20260329.md` so the media/image pipeline
   stays grounded as generated-image/runtime plus storage residual truth, while the
   `/api/v1/media` public route-family row is `route_family_retired_python_rollback` with `cutover_ready=false`
   and gateway-routed Rust media metadata-list/upload/file-serving/delete is now a no-mounted-Python-rollback route family with pending broad route-owner, job-semantics, storage-migration, and shadow-review approvals, with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust
   candidate_write metadata guard + storage-path materialization plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, and the generated-image candidate_write MessageMedia-link prep branch plus generated-image link-failure rollback of the just-created Rust upload composite asset/file called out as prep only, rather than
   drifting into image-job runtime handoff, generated-image storage owner
   transfer, route-family-complete public media cutover for generated-image/runtime paths, or decommission claims. Rust rollback prep
   now also includes generated-image rollback visibility prepare
   evidence that materializes the just-created asset/file delete request while
   still not proving post-handoff rollback visibility or media owner transfer.
   The Rust upload
   composite prep now also has checksum/content SHA-256 matching plus paired PNG/JPEG/GIF/WebP dimension metadata consistency and a declared common image/pdf/video/audio MIME unknown-signature guard
   for common PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload claims while non-common types remain
   Python-libmagic-gated before production/candidate_write Rust upload composites.
28. `audit_backend_rust_export_restore_owner_truth.py` now audits
   `backend/app/services/backup.py`,
   `backend/app/services/backup_catalog.py`,
   `backend/app/services/backup_restore.py`, and
   `phase5-decommission-blockers-20260329.md` so export/restore runtime,
   archive/storage visibility, and restore/import closeout stay grounded as
   Python-owned truth rather than drifting into runtime handoff, storage owner
   transfer, `/api/v1/data` cutover, or decommission claims. Focused
   restore_user_task closeout regressions now pin completed/failed AsyncJob
   closeout as Python-owned before any future restore runtime transfer.
28a. Phase D backup/export/restore runtime prep also stays narrow in shared
   integration docs: `backend/app/routers/backup.py::trigger_export` still
   creates the public `AsyncJob` and enqueues Python `export_user_task`,
   `backend/app/services/backup.py::export_user_task` still owns the
   running/completed/failed export job transitions plus archive write path, and
   `backend/app/services/backup_restore.py` still owns restore/import status
   closeout while only the landed `backup_restore_vector_rebuild_followup`
   anchor is Rust-internal. Shared D2 sync here is therefore **not** export or
   restore runtime handoff, **not** storage/artifact handoff, and **not**
   public `/api` cutover.
28b. `audit_backend_rust_backup_restore_followup_truth.py` now audits
   `backend/app/services/backup_restore.py`,
   `backend/app/services/rust_candidate_write.py`,
   `rust/crates/api-shell/src/runtime_domain_ownership.rs`,
   `route-owner-manifest-v0.md`,
   `phase3-prereq-execution-plan.md`, and
   `phase5-decommission-blockers-20260329.md` so the landed
   `backup_restore_vector_rebuild_followup` anchor stays grounded as Rust
   internal follow-up only while archive/storage ownership, restore/import
   status closeout, public `/api/v1/data`, and storage/artifact rollback
   remain Python-owned rather than drifting into backup/export/restore runtime,
   storage, or decommission claims.
28c. `audit_backend_rust_backup_public_helper_truth.py` now audits
   `backend/app/routers/backup.py`,
   `backend/app/services/rust_candidate_write.py`,
   `rust/crates/api-shell/src/app.rs`,
   `rust/crates/api-shell/src/public_api/backup.rs`,
   `rust/crates/api-shell/src/public_api/mod.rs`,
   `rust/crates/api-shell/src/async_job_export_start.rs`,
   `rust/crates/api-shell/src/async_job_restore_start.rs`,
   `rust/crates/api-shell/src/async_job_import_success.rs`,
   `rust/crates/api-shell/src/async_job_import_error.rs`,
   `rust/crates/api-shell/src/async_job_export_download_not_ready.rs`,
   `rust/crates/api-shell/src/async_job_export_download_missing_file.rs`,
   `rust/crates/api-shell/src/async_job_restore_error.rs`, and
   `phase5-decommission-blockers-20260329.md` so the backup public helper
   family stays grounded as exact response materializers plus unrouted public-read
   handlers behind Python-owned `/api/v1/data` routes rather than drifting into
   route-owner, runtime, file-serving, storage, or decommission claims.
28a. `audit_backend_rust_backup_creation_cron_owner_truth.py` now audits
   `backend/app/services/backup.py`,
   `backend/app/services/backup_catalog.py`,
   `backend/app/config.py`,
   `backend/app/taskiq_scheduler.py`,
   `rust/crates/api-shell/src/backup_cron_schedule.rs`,
   `rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`,
   `route-owner-manifest-v0.md`,
   `phase5-decommission-blockers-20260329.md`, and
   `phase3-prereq-execution-plan.md` so backup creation / cron stays grounded
   as a split producer/runtime boundary: exact-match public backup trigger plus
   candidate_write cron producer delegation can land on Rust, with the cron
   branch now validating the Rust start response identity before reporting
   success, the default-on `PYTHON_BACKUP_CRON_ENABLED` gate providing an
   explicit future old-emitter stop-writing control surface, and the Rust backup
   cron schedule plan is Phase 2 prep only rather than scheduler integration,
   artifact handoff, or Python retirement; the lease-gated dispatch helper only
   allows candidate dispatch after an acquired scheduler lease decision, and
   backup artifact creation/cleanup/storage owner chain and scheduler wiring
   remain Python-owned / Python-gated rather than drifting into backup artifact
   handoff, scheduler ownership transfer, old-emitter shutdown proof, or Phase 5
   decommission claims. The scheduler owner-flip guard adds an explicit Phase 2
   decision gate for backup/moments/diary cron domains that requires
   job-semantics approval, live scheduler uniqueness proof, old-emitter shutdown
   proof, no-dual-scheduler evidence, rollback behavior, in-flight duplicate
   policy, and Python rollback target verification before any serial scheduler
   owner flip; it is not production scheduler integration or scheduler handoff
   proof.
   This repo-facing audit now also requires the persistent gated Rust backup-cron
   scheduler runtime unit, but it remains runtime-unit readiness below scheduler
   owner transfer, not old-emitter shutdown or no-dual-scheduler production proof.
28b. `audit_backend_rust_moments_diary_cron_owner_truth.py` now audits
   `backend/app/services/moments.py`,
   `backend/app/services/diary.py`,
   `backend/app/config.py`,
   `backend/app/taskiq_scheduler.py`,
   `rust/crates/api-shell/src/moments_diary_cron_schedule.rs`,
   `rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`,
   `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`,
   `route-owner-manifest-v0.md`, and
   `phase3-prereq-execution-plan.md` so moments/diary cron stays grounded as
   Python-owned scheduled execution, cron evaluation, and auto-post/auto-generation
   truth; manual HTTP diary/moments generation now routes through Rust-owned POST/OPTIONS gateway exceptions, while the `/api/v1/moments + /api/v1/diary` public route-family row stays `public_http_route_family_retired_python_rollback` and `cutover_ready=false`
   with pending route-owner, job-semantics, and shadow-review approvals, with default-on `PYTHON_MOMENTS_CRON_ENABLED` and
   `PYTHON_DIARY_CRON_ENABLED` gates providing explicit future old-emitter
   stop-writing control surfaces, and with the Rust moments/diary cron schedule
   plan remaining Phase 2 prep only rather than cron-runtime handoff, scheduler
   owner transfer, auto-post/auto-generation handoff, or Phase 5 decommission
   claims; `PYTHON_MOMENTS_WORKER_ENABLED` and
   `PYTHON_DIARY_WORKER_ENABLED` provide default-on future stop-consuming control
   surfaces for Python moments publish/AI-reply and diary generation workers
   without proving worker shutdown; the lease-gated dispatch helper only allows
   candidate dispatch after an acquired scheduler lease decision, and the
   candidate scheduler preview now also materializes Rust worker-message,
   worker-envelope, reliable-queue message, and reliable-queue enqueue command-shape previews without enqueueing
   workers, executing workers, or writing moments/diary records. The separate
   `moments-diary-cron-scheduler-enqueue-once` role remains gated behind
   `candidate_write` mode, explicit `PYTHON_MOMENTS_CRON_ENABLED=false`,
   explicit `PYTHON_DIARY_CRON_ENABLED=false`, and explicit
   `RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true`; it enqueues only
   lease-gated reliable-queue messages to the configured Rust moments/diary
   queues and does not execute workers, call LLMs, write
   `AIMoment`/`AIDiaryEntry` rows, prove Python worker or scheduler shutdown,
   prove no-dual-consumer/no-dual-scheduler production state, transfer
   scheduler/runtime ownership, broaden `/api`, or retire Python. The separate
   `moments-diary-cron-scheduler-duplicate-probe` role is candidate_write-only
   and requires explicit `PYTHON_MOMENTS_CRON_ENABLED=false`, explicit
   `PYTHON_DIARY_CRON_ENABLED=false`, and explicit
   `RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED=true`; it acquires each
   Rust moments/diary scheduler lock once and immediately probes the same lock
   for Redis duplicate suppression without reading candidates, enqueueing
   workers, calling LLMs, writing `AIMoment`/`AIDiaryEntry` rows, proving
   Python TaskIQ scheduler shutdown, proving no-dual-scheduler production
   state, transferring scheduler/runtime ownership, broadening `/api`, or
   retiring Python. The separate
   `moments-diary-worker-claim-once` role is also candidate_write-only and
   requires explicit `PYTHON_MOMENTS_WORKER_ENABLED=false`, explicit
   `PYTHON_DIARY_WORKER_ENABLED=false`, and explicit
   `RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=true`; it requeues expired
   processing payloads and claims at most one ready payload per configured
   Rust moments/diary reliable queue for claim-cycle inspection only, without
   ack/retry/dead-letter, LLM calls, `AIMoment`/`AIMomentInteraction`/
   `AIDiaryEntry` writes, Python worker shutdown proof, no-dual-consumer
   production proof, scheduler/runtime ownership transfer, broadening `/api`,
   or Python retirement. The separate `maintenance-error-log-cleanup-worker-claim-once` role is candidate_write-only and requires explicit `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false` plus explicit `RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true`; it requeues expired processing payloads and claims at most one ready Rust maintenance error-log cleanup envelope for inspection only, without executing SQL deletes, ack/retry/dead-letter mutation, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad `/api` cutover, or Python retirement. The separate `maintenance-error-log-cleanup-worker-dispose-once` role is candidate_write-only and requires explicit `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false` plus explicit `RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true`; it requeues expired processing payloads, claims at most one ready Rust maintenance error-log cleanup envelope, and records a deterministic execution-unavailable failure through retry/dead-letter mutation without executing SQL deletes and without success ack, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad `/api` cutover, or Python retirement. The paired `moments-diary-worker-dispose-once` role
   remains a candidate_write-only disposition drill gated by explicit
   `PYTHON_MOMENTS_WORKER_ENABLED=false`, explicit
   `PYTHON_DIARY_WORKER_ENABLED=false`, and explicit
   `RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=true`; it records only a
   deterministic execution-unavailable failure through retry/dead-letter
   mutation without success ack, LLM calls, `AIMoment`/`AIMomentInteraction`/
   `AIDiaryEntry` writes, Python worker shutdown proof, no-dual-consumer
   production proof, scheduler/runtime ownership transfer, broadening `/api`,
   or Python retirement. The scheduler
   owner-flip guard adds an explicit Phase 2 decision gate for backup/moments/diary
   cron domains that requires job-semantics approval, live scheduler uniqueness
   proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback
   behavior, in-flight duplicate policy, and Python rollback target verification
   before any serial scheduler owner flip; it is not production scheduler
   integration or scheduler handoff proof.
28b1. Phase D cron-domain prep remains prep-only in shared integration docs:
   `job-semantics-adr-template.md` already freezes the minute-scheduled
   duplicate-avoidance semantics for backup/moments/diary cron and requires
   any future Rust takeover proof to name the lease/lock owner, observation
   command, and rollback behavior before a serial owner flip is reviewed. This
   shared sync work is therefore **not** a cron-domain owner flip, **not** a
   scheduler handoff, and **not** additional Phase 5 progress.
28c. `audit_backend_rust_table_fill_auto_fill_owner_truth.py` now audits
   `backend/app/services/table_fill.py`,
   `backend/app/services/rag/writeback.py`,
   `backend/tests/unit/services/test_table_fill_autofill.py`,
   `backend/tests/unit/rag/test_writeback.py`,
   `route-owner-manifest-v0.md`,
   `memory-rebuild-runtime-phase-c-blockers-20260331.md`,
   `phase5-decommission-blockers-20260329.md`, and
   `phase3-prereq-execution-plan.md` so table-fill / auto-fill orchestration
   stays grounded as Python-owned trigger, apply, and finalize-follow-up truth
   rather than drifting into Rust application/orchestration migration, public
   route cutover, or schema/storage handoff claims.
28c1. `audit_backend_rust_runtime_scheduler_blocker_truth.py` now audits
   `phase5-decommission-blockers-20260329.md`,
   `audit_backend_rust_memory_rebuild_phase_c_truth.py`,
   `audit_backend_rust_backup_creation_cron_owner_truth.py`,
   `audit_backend_rust_moments_diary_cron_owner_truth.py`,
   `audit_backend_rust_table_fill_auto_fill_owner_truth.py`, and the README /
   verification summary layers so the job-runtime/scheduler blocker wording
   stays synchronized as aggregated still-Python-owned runtime/scheduler
   stop-line guidance rather than drifting into full runtime/scheduler
   handoff, direct live broker/scheduler/worker ownership proof, Phase 5
   decommission, or Python retirement claims.
28d. `audit_backend_rust_long_tail_crud_owner_truth.py` now audits
   `backend/app/main.py`,
   `backend/app/routers/characters.py`,
   `backend/app/routers/calendar.py`,
   `backend/app/routers/stickers.py`,
   `backend/app/routers/user_profiles.py`,
   `backend/app/routers/prompts.py`,
   `backend/app/routers/prompt_schemes.py`,
   `backend/app/routers/model_presets.py`,
   `backend/app/routers/model_config.py`,
   `backend/app/routers/error_reports.py`,
   `backend/app/services/character.py`,
   `backend/app/services/sticker.py`,
   `backend/app/services/user_profile.py`,
   `backend/app/services/prompt.py`,
   `backend/app/services/model_preset.py`,
   `backend/app/services/model_config.py`,
   `backend/app/services/error_log.py`,
   `route-owner-manifest-v0.md`, and
   `phase3-prereq-execution-plan.md` so long-tail CRUD stays grounded as
   current Rust-owned public route-family retirement truth with no mounted
   Python rollback targets for characters, calendar, stickers, user-profiles,
   provider/model/prompt/settings, and exact error-report create, rather than
   drifting into storage/artifact, cron/runtime, approval, Phase 5, or Python
   retirement claims.
28e. `audit_backend_rust_admin_owner_truth.py` now audits
   `backend/app/main.py`,
   `backend/app/config.py`,
   `backend/app/routers/admin.py`,
   `backend/app/routers/admin_model_presets.py`,
   `backend/app/routers/admin_model_task_defaults.py`,
   `backend/app/routers/admin_system_settings.py`,
   `backend/app/services/admin.py`,
   `backend/app/services/admin_model_task_default.py`,
   `backend/app/services/error_log.py`,
   `backend/app/services/system_settings.py`,
   `backend/tests/api/test_admin_model_presets_router.py`,
   `backend/tests/api/test_admin_model_task_defaults_router.py`,
   `backend/tests/api/test_admin_system_settings_router.py`,
   `route-owner-manifest-v0.md`, and
   `phase3-prereq-execution-plan.md` plus `nginx.conf` so admin GET/OPTIONS
   reads plus the task-default assignment PATCH stay grounded as rollback-scoped Rust gateway exceptions while residual admin
   writes, broad authz/audit-write side effects, secret-management, residual settings writes,
   rollback cleanup fallback and non-maintenance runtime ownership remain Python-owned, and
   `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` only provides a default-on
   future stop-writing control surface for the Python admin cleanup emitter
   rather than proof of emitter shutdown, rather than
   drifting into Rust admin write/runtime handoff, admin/auth boundary merge,
   or broader remaining-domain migration claims.
28f. `audit_backend_rust_provider_credentials_owner_truth.py` now audits
   `backend/app/main.py`,
   `backend/app/routers/providers.py`,
   `backend/app/services/provider_validation.py`,
   `backend/tests/api/test_providers_router.py`,
   `backend/tests/contracts/test_provider_validation_contracts.py`,
   `backend/tests/fixtures/rust_parity/provider_validation_contracts.json`,
   `rust/crates/provider-gateway/src/validation.rs`,
   `route-owner-manifest-v0.md`, and
   `phase3-prereq-execution-plan.md` so provider credentials / validation stay
   grounded as a Python-owned compatibility, CRUD, and safety-validation stop
   line rather than drifting into Rust provider handoff, provider/auth boundary
   merge, or broader remaining-domain migration claims.
29. `audit_backend_rust_storage_approval_readiness_truth.py` now audits
   `storage-migration-adr-template.md`,
   `route-owner-approval-packet-20260328.md`,
   `cleanup-authority-live-field-evidence-20260407.md`,
   `audit_backend_rust_cleanup_authority_truth.py`,
   `audit_backend_rust_cleanup_authority_live_evidence.py`, and
   `phase5-decommission-blockers-20260329.md`; it also binds the Rust
   approval-chain materializer/probe pair `storage_approval_readiness.rs` and
   `storage_approval_readiness_probe.rs` so
   `storage_approval_rust_readiness_ready=true` becomes an executable stop line.
   Storage migration stays grounded as approval-ready plus approver-pending
   state while the reviewer-facing cleanup-authority stop line plus recorded
   live worker-backed cleanup execution both stay explicitly Python-owned,
   rather than drifting into owner handoff, completed cleanup proof, broad
   `/api` cutover, or decommission claims.
29a. `cleanup-authority-live-field-evidence-20260407.md` now records a live
   worker-container probe proving `cleanup_old_backups` /
   `cleanup_old_exports` still execute from Python `app.services.backup_catalog`
   against mounted storage, while still stopping short of
   cleaner-handoff / old-cleaner-disablement proof completion,
   storage/artifact ownership handoff, or decommission claims.
29b. `audit_backend_rust_cleanup_authority_live_evidence.py` now audits that
   recorded field evidence across the storage ADR, route-owner packet, Phase 5
   blocker matrix, README, and verification map so summary layers keep it
   framed as present-state Python ownership only rather than as handoff proof.
29c. The cleanup-authority live field evidence now records current Python
   worker-backed cleanup execution, but it remains present-state Python
   ownership only rather than cleaner-handoff / old-cleaner-disablement proof,
   storage/artifact ownership handoff, or decommission proof.
   That recorded probe is specific to the current `blackbox-rust-drill` tmp
   compose stack, whose worker bind-mounts
   `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.
   The same tmp stack previously recorded degraded siblings during the original
   probe:
   `blackbox-rust-drill-postgres-1` kept restarting with
   `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
   and `blackbox-rust-drill-blackbox-api-1` kept restarting with
   `socket.gaierror: [Errno -2] Name or service not known` in the current log
   tail, so the probe is not broad stack-health or cleanup-handoff proof.
29d. A later same-stack repair attempt now also lives under
   `.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`: it
   re-materialized `/tmp/blackbox-rust-drill.env` plus
   `/tmp/blackbox-rust-drill.override.yml`, kept the helper summary itself at
   setup/materialization-only stop lines, and then recorded the same tmp stack
   converging back to healthy postgres/API service state with
   `Running database migrations...` and `/health` 200. That repaired live
   boot/repair evidence is still not cleanup-handoff, not storage/artifact
   handoff, and not Phase 5 proof.
29e. A fresh same-stack refresh now also lives under
   `.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`:
   it reran the cleanup probe while `blackbox-rust-drill-postgres-1` and
   `blackbox-rust-drill-blackbox-api-1` were both `running` with docker
   inspect health `healthy`; postgres logs still retained the historical
   `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
   while the current API tail no longer showed
   `socket.gaierror: [Errno -2] Name or service not known`. That fresher
   same-stack operational context is still not cleanup-handoff, not
   storage/artifact handoff, and not Phase 5 proof.
29f. A newer live remount refresh now lives under
   `docs/backend-rust/cleanup-authority-live-field-evidence-20260523.md`:
   the live `blackbox-rust-drill` Python storage-visible services, candidate
   Rust cleanup-owner services, Rust public artifact-serving service, and Rust
   export/backup artifact workers were recreated or verified from the generated
   drill override, now all mount `/app/backend/storage` from
   `/tmp/blackbox-rust-drill/storage`, and now report healthy runtime state.
   That remains operational context / mount evidence only, not cleanup-handoff,
   not artifact-write proof, not Python stop-writing proof, not rollback
   discoverability after a real handoff, and not storage ownership transfer.
   That same refresh records the current Python storage-visible services
   `blackbox-rust-drill-blackbox-api-1`,
   `blackbox-rust-drill-blackbox-worker-1`, and
   `blackbox-rust-drill-blackbox-scheduler-1` plus current Rust services
   `blackbox-rust-drill-blackbox-rust-api-1`,
   `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and
   `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1`,
   `blackbox-rust-drill-blackbox-rust-export-worker-1`, and
   `blackbox-rust-drill-blackbox-rust-backup-worker-1` all sharing the same
   `/app/backend/storage` bind mount source in `docker inspect`.
   The related top-level guard
   `audit_backend_rust_storage_artifact_blocker_truth.py` now audits
   `phase5-decommission-blockers-20260329.md` against
   `audit_backend_rust_storage_compatibility_truth.py`,
   `audit_backend_rust_cleanup_authority_truth.py`,
   `audit_backend_rust_media_owner_truth.py`,
   `audit_backend_rust_export_restore_owner_truth.py`, and
   `audit_backend_rust_backup_restore_followup_truth.py`, and
   `audit_backend_rust_backup_public_helper_truth.py`, and
   `audit_backend_rust_backup_public_read_review_evidence.py`, and
   `audit_backend_rust_backup_public_read_live_rollback.py`,
   `audit_backend_rust_storage_approval_readiness_truth.py`, and
   `audit_backend_rust_cleanup_handoff_missing_primitives.py` so the
   storage/artifact blocker stays decomposed into executable Python-owned stop
   lines, including the optional Rust cleanup-owner candidate mount scaffold
   remains preparation-only context, the optional resolved compose storage
   visibility remains scaffold-only compose shape rather than live docker
   inspect evidence or owner-switch proof, and the optional live docker inspect
   storage visibility remains mount evidence only rather than artifact-write
   proof, Python stop-writing proof, rollback proof, or owner-switch proof,
   instead of collapsing back into prose-only owner-transfer or decommission
   narration.
   That same blocker chain also keeps the current same-stack Python cleanup
   probe framed as present-state operational context only, not rollback
   discoverability after a real handoff or a rollback-capable control plane;
   that future claim still requires a dedicated post-handoff cleanup rollback
   drill artifact.
29d. `prepare_backend_rust_tmp_drill_stack.py` now materializes the current
   `blackbox-rust-drill` repo-side tmp drill env/override entrypoint only:
   compose-safe env output, bind-mount override, and the exact `docker compose`
   start command for repo-local recovery setup attempts, an optional
   `--include-rust-cleanup-owner-candidate-mounts` scaffold for a candidate
   Rust cleanup owner mount shape only, optional
   `--include-rust-artifact-worker-mounts` scaffold so the Rust export/backup/restore
   artifact workers share the tmp storage root with Rust public artifact
   serving and Python rollback/discoverability services during a future
   isolated Rust export/backup/restore artifact drill, optional
   `--enable-rust-restore-executor` / `--disable-python-restore-worker`
   env toggles for a restore handoff runtime probe, and optional
   `--emit-resolved-compose-storage-visibility` output for resolved docker
   compose storage-mount visibility as scaffold-only compose shape, plus
   optional `--emit-live-docker-inspect-storage-visibility` output for live
   docker inspect storage visibility as mount evidence only. Those options are
   not a live owner switch, not artifact-write proof, not Python stop-writing
   proof, not rollback proof, not same-stack postgres/bootstrap recovery, not
   same-stack API recovery, not cleanup-handoff proof, not live shipped-worker
   artifact proof, not storage/artifact handoff, not Phase 5 decommission, and
   not Python retirement.
   The resolved compose visibility output by itself is not live docker inspect
   evidence.
   `audit_backend_rust_cleanup_handoff_missing_primitives.py` keeps the
   cleanup-handoff proof runner blocked while the optional Rust cleanup-owner
   candidate mount scaffold, optional Rust artifact-worker storage scaffold,
   optional resolved compose storage visibility, and optional live docker
   inspect storage visibility remain preparation-only context / mount evidence
   rather than live owner-switch, artifact-write, Python stop-writing, or
   rollback proof.
   For artifact drills specifically, the scaffold means Rust public artifact
   serving, Rust artifact workers, and Python rollback/discoverability services
   share one generated tmp storage root; it is still not live shipped-worker
   artifact proof.
29e. `cleanup_handoff_evidence.rs` and
   `/_internal/candidate-write/cleanup/handoff/evaluate` now add a Rust-side
   Phase 3 cleanup handoff evidence evaluator for the `cleanup_authority`
   domain. It requires Rust write/discover proof and old-owner stop-writing
   proof for backup, export, restore, and upload/media/generated-image
   artifact classes, plus old-cleaner disablement, rollback discoverability
   after a real handoff, and external storage sign-off before it can return
   `cleanup_handoff_evidence_ready=true`. It also emits a per-artifact
   `artifact_class_evidence` readiness matrix so backup/export/restore/upload
   progress can be audited without collapsing partial evidence into a global
   cleanup-handoff claim. The Python candidate_write client now validates that
   matrix plus the non-claim stop-line before accepting the evaluator response,
   so a future proof runner cannot silently accept a missing matrix or an
   owner-transfer-shaped response. The evaluator is candidate_write-only
   decision evidence: it does not delete files, disable Python cleanup, flip
   route-owner manifest storage fields, complete storage/artifact handoff,
   broaden `/api`, or retire Python.
29g. `audit_backend_rust_cleanup_handoff_backup_packet_truth.py` now builds a
   backup/export cleanup handoff evidence packet from the existing Phase E
   backup stop-writing, same-artifact Python rollback, disabled-cleanup window,
   export stop-writing, and export same-artifact Python rollback artifacts. It
   can populate the complete `artifact_class_evidence` row for
   `backup_artifact` plus `export_artifact` write/rollback/stop-writing
   evidence. Its export cleanup-disabled live precheck records that the
   cleanup-owner switch skips synthetic backup/export cleanup, but the accepted
   Rust-only export artifact is absent from the checked live stacks. A fresh
   cleanup-owner export cleanup-disabled candidate runner now creates a newly
   generated Rust export artifact, runs the same-artifact cleanup-owner skip
   probe, and proves it remains listable/downloadable; it is still not the
   published stop-writing acceptance artifact. Therefore the packet is explicitly not global
   cleanup-handoff readiness, not export cleanup-path disablement, not
   storage/artifact owner transfer, not external storage sign-off, not Phase E
   completion, and not Python retirement.
31. `audit_backend_rust_narrow_rollback_truth.py` now audits
   `route-owner-switch-live-exercise-20260328.md`,
   `chat-message-stream-rollback-drill-20260328.md`,
   `token-usage-rollback-drill-20260328.md`,
   `memory-writeback-rollback-drill-20260328.md`,
   `rollback-drill-plan.md`, `control-plane-rollback-runbook.md`,
   `route-owner-approval-packet-20260328.md`, and
   `phase5-decommission-blockers-20260329.md` so the recorded switch/rollback
   evidence stays grounded as narrow operator-exercisable confidence beneath
   the executable storage/artifact blocker decomposition rather than drifting
   into broad public cutover, owner-transfer approval, or decommission claims.
32. `audit_backend_rust_dry_run_readiness_truth.py` now audits
   `route-owner-switch-dry-run-template.md`,
   `rollback-drill-dry-run-template.md`,
   `control-plane-rollback-runbook.md`, `rollback-drill-plan.md`, and
   `route-owner-approval-packet-20260328.md` so generated preparation/readiness
   artifacts stay grounded beneath the executable storage/artifact blocker
   decomposition while the route-owner / storage sign-off row remains
   pending-state repo truth, as not-approved / not-executed templates rather
   than drifting into approved cutover or recorded-drill claims.
33. `audit_backend_rust_shadow_review_truth.py` now audits
   `shadow-mirror-policy.md`,
   `first-live-shadow-sample-set-packet-20260328.md`,
   `route-owner-approval-packet-20260328.md`, and
   `phase5-decommission-blockers-20260329.md` so the shadow review lane stays
   grounded as review-ready + approver-pending only beneath the executable
   storage/artifact blocker decomposition rather than drifting into live
   shadow enablement, storage/artifact ownership handoff, or broader cutover
   claims.
34. `audit_backend_rust_deploy_unit_restartability_truth.py` now audits
   `deploy-unit-restart-drill-20260331.md`,
   `deploy-unit-inventory.md`, and `deploy-split-review.md` so the recorded
   Gate B.5 deploy-unit drill stays grounded as service-scoped restartability
   beneath the executable storage/artifact blocker decomposition plus local
   distinct-image follow-up only rather than drifting into a published-tag
   rollback rehearsal or broader cutover claims. The deploy surface now also
   includes a `blackbox-rust-backup-worker` runtime target/service/release path,
   but that is deploy plumbing only; it is not backup artifact owner flip,
   Python stop-writing proof, rollback discoverability, or Phase 5 proof.
35. `audit_backend_rust_route_owner_artifact_readiness_truth.py` now audits
   `route-owner-approval-packet-20260328.md`,
   `control-plane-rollback-runbook.md`,
   `rollback-drill-plan.md`, and
   `route-owner-switch-live-exercise-20260328.md` so the route-owner /
   rollback-owner artifact set stays grounded as approval-ready with external
   verdict pending beneath the executable storage/artifact blocker
   decomposition while the route-owner / storage sign-off row remains
   pending-state repo truth, including the same-stack repaired cleanup live
   boot/repair operational context that still lives only inside that pending
   row rather than as handoff proof; the fresh healthy-at-probe refresh now
   also stays confined to that same pending row rather than drifting into approved sign-off,
   broader route-owner readiness, or handoff proof
   or broader cutover claims.
35a. `audit_backend_rust_approval_review_blocker_truth.py` now audits
   `phase5-decommission-blockers-20260329.md`,
   `audit_backend_rust_phase_a_signoff_scaffolds.py`,
   `audit_backend_rust_route_owner_artifact_readiness_truth.py`,
   `audit_backend_rust_shadow_review_truth.py`,
   `audit_backend_rust_storage_approval_readiness_truth.py`, and the README /
   verification summary layers so the Phase 5 approval/review closure blocker
   stays grounded as Phase A scaffold, route-owner readiness, storage
   approval-readiness, and shadow review pending-state truth only rather than
   drifting into external approver sign-off, route-owner / storage sign-off row
   closure, external shadow review completion, live shadow enablement,
   storage/artifact ownership handoff, or broader cutover claims.
36. `audit_backend_rust_phase3_execution_plan_truth.py` now audits
   `phase3-prereq-execution-plan.md` plus the README/verification summary
   layers. `phase3-prereq-execution-plan.md` defines the ordered deliverables
   required before any Rust production-write ownership.
   `audit_backend_rust_full_replacement_current_plan_truth.py` keeps
   `full_replacement_current_plan_partial_progress` plus
   `full_replacement_current_plan_partial_progress_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`, and
   `leader_only_f3_cutover_still_blocked=true` explicit as bounded
   runtime/storage/route-family prep context only. This keeps the README entry
   truthful: the main execution addendum stays grounded as prerequisite
   ordering and blocker framing only beneath the executable storage/artifact
   blocker decomposition and the still-pending route-owner /
   storage sign-off row rather than drifting into approved Phase 3 cutover or
   Python-retirement claims.
37a. `audit_backend_rust_phase_e_g_gap_truth.py` now audits
   `remaining-flow-ralplan-20260331.md`,
   `remaining-flow-prd-execution.md`,
   `remaining-flow-test-spec-execution.md`, the Phase 5 blocker matrix,
   route-owner manifest, storage migration ADR/drill, route-owner packet,
   `audit_backend_rust_remaining_flow_plan_truth.py`, and the repo-facing
   summary layers so `full_replacement_current_plan_partial_progress`,
   `remaining_flow_plan_current_partial_progress`,
   `remaining_flow_plan_truth_ready=true`, and
   `phase5_completion_truth_ready=true`,
   `phase_e_g_current_partial_progress_ready=true`,
   `remaining_flow_plan_current_partial_progress_ready=true`,
   `phase_e_g_gap_closure_still_blocked=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`,
   `leader_only_f3_cutover_still_blocked=true`, and
   `storage_artifact_partial_progress` stay explicit as approval-first planning
   truth only plus bounded runtime/storage/route-family prep context only.
   Phase E exact remaining gaps therefore stay explicit as rollback
   discoverability after a real handoff remains unproven,
   old-cleaner disablement remains unrecorded, cleanup authority single-chain
   transfer stays pending, and external storage sign-off is still missing,
   while Phase G exact remaining gaps stay explicit as broad public `/api`,
   runtime/scheduler, storage/artifact, approval/review, and Python retirement
   truth still pending rather than drifting into handoff or decommission
   claims.
37. `audit_backend_rust_remaining_flow_plan_truth.py` now audits
   `remaining-flow-ralplan-20260331.md`,
   `remaining-flow-prd-execution.md`, and
   `remaining-flow-test-spec-execution.md`
   plus `audit_backend_rust_route_owner_artifact_readiness_truth.py`,
   `audit_backend_rust_phase5_completion_readiness_truth.py`,
   `audit_backend_rust_full_replacement_current_plan_truth.py`, and the
   README/verification summary layers so the full replacement remaining-flow
   plan stays grounded as approval-first planning truth only, with the
   route-owner / storage sign-off row still pending. It can surface
   `full_replacement_current_plan_partial_progress` and
   `full_replacement_current_plan_partial_progress_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`, and
   `leader_only_f3_cutover_still_blocked=true` as bounded
   runtime/storage/route-family prep context only, rather than drifting into
   completed Phase A/B gates, Gate B.5 closure, broad `/api` cutover,
   storage/artifact handoff, or Python-retirement claims.
37b. `docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md`
   now turns the current Phase E blocker truth into an executable implementation
   board: per-artifact owner freeze first, then Rust write proof, old-owner
   stop-writing proof, cleanup disablement proof, real rollback discoverability,
   and external storage sign-off, while keeping explicit non-claims for
   storage/artifact handoff, cleanup-handoff completion, Phase 5 decommission,
   and Python retirement.
37c. `docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md`
   now breaks Phase E into a per-artifact execution board for exports, backups,
   restores, uploads/media, and cleanup authority, recording current owner,
   target owner, rollback target, required evidence, execution order, and the
   fact that every class remains blocked until real Rust write proof,
   old-owner stop-writing proof, rollback discoverability, and external
   storage sign-off exist.
37d. `docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md`
   now freezes the first Phase E execution batch for exports + backups: current
   owner truth, target Rust scope, Python rollback target, what counts as Rust
   write proof, what counts as Python stop-writing proof, and why the existing
   public-read rollback drill plus mixed old/new compatibility drill are still
   insufficient to claim write ownership handoff. It now also records the newer
   repo truth that public Rust export trigger/download contracts exist in-repo,
   and exact-match shipped trigger + download ingress is now Rust while
   storage/artifact ownership still remains Python.
37e. `docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md`
   now turns that Batch A appendix into a command-level evidence board: exact
   command families, artifact directory expectations, rollback proof shape, and
   acceptance checklist for exports + backups, while still keeping the existing
   compatibility drill, narrow public-read rollback drill, and repo-side public
   trigger/download contract presence beneath real write ownership and
   post-handoff discoverability proof.
37ea. `audit_backend_rust_phase_e_batch_a_plan_truth.py` now audits
   `phase-e-storage-artifact-handoff-execution-board-20260411.md`,
   `p5-storage-artifact-handoff-implementation-plan-20260409.md`,
   `p5-storage-artifact-inventory-board-20260409.md`,
   `p5-storage-artifact-batch-a-exports-backups-20260409.md`, and
   `p5-storage-artifact-batch-a-evidence-command-board-20260409.md` plus the
   README / verification summary layers so this lane stays grounded as Phase E
   planning / evidence-prep truth only: per-artifact owner freeze first,
   exports + backups first batch, the already-landed exact-match public Rust
   export trigger/download ingress split below archive/storage handoff claims,
   and the sharper current blocker split after the new artifact-worker publication closure: truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill now proves image-tag rollback across those artifact-worker services, while real Rust write proof, Python stop-writing proof, rollback discoverability after real handoff, and external storage sign-off still remain open, rather than drifting into completed archive/storage handoff claims.
37f. `docs/backend-rust/p5-storage-artifact-batch-a-first-live-evidence-shape-20260409.md`
   now freezes the first real Batch A evidence-bundle shape for exports +
   backups: exact folder layout, required captures, per-class key questions,
   and `summary.json` fields, so the first live handoff attempt has a concrete
   artifact contract without being misreported as completed handoff evidence.
   It now also requires the shared pre-switch capture to keep current export
   repo truth explicit: repo-side Rust trigger/download contracts exist, and
   the shipped export path is already a narrow split where exact-match public
   trigger/download ingress can land on Rust while
   archive/discoverability/storage/cleanup still remain Python-owned.
37g. `docs/backend-rust/p5-storage-artifact-batch-a-export-first-evidence-instance-shape-20260409.md`
   now freezes the first export-only evidence instance template beneath Batch A:
   concrete `run-metadata.json`, `artifact-path.txt`, `producer-identity.md`,
   `post-rollback-list.json`, and `summary.json` field shapes, while keeping
   `candidate_ready = false` until real Rust write, Python stop-writing,
   rollback discoverability, and external sign-off evidence all exist. It also
   now records that repo-side public trigger/download contract presence alone is
   not export handoff proof while the shipped path remains a narrow split
   between Rust exact-match ingress and Python archive/storage ownership.
37h. `docs/backend-rust/p5-storage-artifact-batch-a-backup-first-evidence-instance-shape-20260409.md`
   now freezes the first backup-only evidence instance template beneath Batch A:
   concrete `run-metadata.json`, `artifact-path.txt`, `producer-identity.md`,
   `post-rollback-list.json`, and `summary.json` field shapes, keeping backups
   symmetric with exports and keeping `candidate_ready = false` until real Rust
   write, Python stop-writing, rollback discoverability, and external sign-off
   evidence all exist.
37i. The Batch A first-live-evidence summary schemas now also reserve an explicit
   `ownership_handoff_claimable = false` stop-line beside `candidate_ready = false`
   so export/backup instance templates cannot be misread as claimable handoff
   evidence before real Rust write, Python stop-writing, rollback discoverability,
   and external sign-off all land.
37j. `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md`
   now provides a reusable Batch A artifact template: shared metadata files,
   export/backup leaf file templates, and a unified `summary.json` scaffold,
   while keeping cleanup-handoff and ownership-handoff stop-lines explicit so
   the template itself cannot be read as live handoff proof.
37k. `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/`
   now adds copy-ready shared-file and `summary.json` stub templates beneath
   the Batch A bundle template, so future live evidence capture can start from
   concrete files without changing the current non-claim boundaries.
37l. `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/`
   now adds copy-ready export leaf stub templates for rust-write proof,
   Python stop-writing proof, and rollback-discoverability captures, while
   keeping the whole directory template-only and non-claimable.
37m. `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/`
   now adds the matching backup leaf stub templates so exports and backups
   share the same fixed capture structure without upgrading any template into
   live handoff evidence.
37n. `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/`
   now adds export-only `run-metadata.json` and `summary.json` stub templates
   so the first per-class Batch A export evidence packet can start from
   copy-ready instance metadata without leaving template-only boundaries.
37o. `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/`
   now adds the matching backup-only `run-metadata.json` and `summary.json`
   stub templates so both Batch A per-class packets share a fixed metadata
   shape without implying live handoff evidence.
37p. `docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md`
   now indexes the full Batch A template/stub tree and records the intended
   instantiation order, so future live evidence assembly can reuse one
   canonical path map instead of reconstructing it from multiple docs.
37q. `docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md`
   now explains how to assemble the existing Batch A bundle/shared/per-class
   templates into a future evidence packet while keeping all template-only and
   non-claim stop-lines intact.
37r. `docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md`
   now gives canonical example packet shapes for combined/export-only/backup-only
   assembly, so future operators can see the intended result without turning
   any template into implied live evidence.
37s. `prepare_backend_rust_batch_a_evidence_packet.py` now materializes the
   current combined/export-only/backup-only Batch A packet scaffold directly
   from the repo template/stub tree into a dedicated artifact directory, so
   future live evidence work can start from a copyable packet root instead of
   reassembling the tree by hand. That helper remains scaffold-only: it is
   **not** live Batch A evidence, **not** live Rust write proof, **not**
   Python stop-writing proof, **not** rollback discoverability after a real
   handoff, **not** storage/artifact ownership handoff, **not** cleanup-handoff
   completion, **not** Phase 5 decommission, and **not** Python retirement.
37s1. The same Batch A packet helper can now also populate the current repo
   owner baseline into the generated combined/export-only/backup-only packet:
   shared pre-switch owner truth, per-class pre-switch Python producer paths,
   per-class `rust-write-proof/published-baseline-status.md`, and
   rollback-grounding step files are filled from current repo truth only,
   while packet summary readiness flags stay false. That baseline now also keeps
   the newer export truth explicit: repo-side Rust public trigger/download
   contracts exist, and exact-match shipped trigger + download ingress is now
   Rust while storage/artifact ownership still remains Python, and it keeps the
   current truthful artifact-worker published baseline / rollback pair
   `v0.2.12` / `v0.2.13` explicit for `blackbox-rust-export-worker` /
   `blackbox-rust-backup-worker` while still freezing its insufficiency for
   shipped-path write proof, Python stop-writing proof, and real-handoff
   rollback discoverability. This grounding pass is **not** live Rust write proof,
   **not** Python stop-writing proof, **not** rollback discoverability after a
   real handoff, **not** storage/artifact ownership handoff, **not** Phase 5
   decommission, and **not** Python retirement.
37s2. The Batch A packet helper can now also run the existing Rust
   `storage_mixed_artifact_probe` and materialize Rust-compatible
   export/backup artifact captures directly into the generated
   combined/export-only packet:
   `rust-write-proof/{command,stdout,artifact-path,producer-identity,list-visibility-after-write}`
   can now be filled from a probe-root compatibility run, and the helper can
   now also ground the companion Python stop-writing / rollback follow-up files
   as explicit not-attempted proof-shape placeholders beneath that same probe
   snapshot while all readiness flags remain false. When operators override
   probe user/job ids, those override values must stay UUID-shaped because the
   Rust probe parses them as UUIDs; the helper now fails fast before spawning
   the Rust subprocess or materializing a Batch A packet scaffold when that
   contract is violated. That probe grounding is
   still **not** live Rust write
   proof, **not** Python stop-writing proof, **not** rollback discoverability
   after a real handoff, **not** storage/artifact ownership handoff, **not**
   Phase 5 decommission, and **not** Python retirement.
37s2a. The same helper can now also ground an export/backup packet directly
   from the already-recorded local repo-head Phase E artifact bundles:
   `--populate-local-artifact-baseline` copies the existing local Rust
   export/backup live proof bundles plus the matching rollback supplements into
   the generated packet’s `rust-write-proof`, `python-stop-writing-proof`, and
   `rollback-discoverability` leaves, so the exact same repo-local artifact can
   be traced across trigger/poll/download/storage and rollback-side
   discoverability files without rerunning the local stack. This grounding pass
   keeps the same stop-line explicit: it is **not** published/shipped write
   ownership proof, **not** Python stop-writing proof, **not**
   completion-grade rollback proof, **not** storage/artifact ownership
   handoff, **not** Phase 5 decommission, and **not** Python retirement.
37s3. `audit_backend_rust_batch_a_live_candidate_selection.py` now turns the
   next Phase E / Batch A move into executable repo truth: exports remain the
   first truthful Batch A live owner-flip candidate because the current repo
   still shows one route-driven Python export write path, while backups now
   have public/manual + cron producer transfer on the shipped path but still
   keep backup archive/storage/cleanup ownership plus rollback discoverability
   below handoff proof, and the backup public-read hybrid still stays below
   write ownership. The Batch A live
   candidate selection audit is **not** live Rust write proof, **not** Python
   stop-writing proof, **not** rollback discoverability after a real handoff,
   **not** storage/artifact ownership handoff, **not** Phase 5 decommission,
   and **not** Python retirement.
37s4. `audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`
   now turns the next bigger Batch A stop-line into executable repo truth:
   exports may be the first truthful Batch A live owner-flip candidate, and the
   repo now has a real internal Rust export runtime primitive. `rust/crates/runtime-kernel/src/candidate_write.rs`
   now exposes `export_artifact`, `rust/crates/api-shell/src/app.rs` now adds
   an internal `/_internal/candidate-write/export/start` surface, and the Rust
   runtime now has a dedicated export worker lane that can write compatible
   export archives plus close `async_jobs`. Rust public API now also exposes a
  public Rust `POST /api/v1/data/export` endpoint plus
  `GET /api/v1/data/export/{job_id}/download`, and gateway exact-match public
  trigger + download traffic can now land on Rust while storage/artifact
  ownership remains Python. Python still owns
  `backend/app/routers/backup.py::trigger_export` ->
  `backend/app/services/backup.py::export_user_task` ->
  `backend/app/services/backup_catalog.py::_export_user_data` /
  `_write_archive` / `_uploads_dir` on the shipped public path; there is still
  no complete Rust replacement for the Python
  `trigger_export -> export_user_task -> _export_user_data/_write_archive/_uploads_dir`
  chain. Isolated local repo-head Rust export live proof now exists in
  `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`:
  local `blackbox-rust-api`, `blackbox-rust-export-worker`, and
  `blackbox-gateway` images can complete a gateway exact-match export, write
  the archive under the shared normal export root, and make
  `GET /api/v1/data/jobs/{job_id}`, `GET /api/v1/data/exports`, and
  `GET /api/v1/data/export/{job_id}/download` observe it as
  `completed` / `download_ready=true`. Local repo-head export rollback
  discoverability proof now also exists in
  `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`:
  after recreating only `blackbox-gateway` with rollback env pointing the
  exact-match Rust upstreams back to Python, the separate rollback-supplement Rust-produced export job
  returned 200 for job status, export list, and download; after restoring the
  gateway baseline, those rollback-supplement checks still returned 200. This closes a
  **local repo-head rollback discoverability** slice for export only, not a
  published/shipped release-path proof or handoff claim. Repo-local Rust-produced
  export archive/list/download parity also still exists through
  compatibility-only tooling under the normal export root:
  `storage_mixed_artifact_probe` can write a Rust-compatible export archive,
  `list_export_records(...)` / `GET /api/v1/data/exports` can surface
  `download_ready=true`, and `GET /api/v1/data/export/{job_id}/download` can
  still serve the compatible archive through the Python rollback target. truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends
  to `blackbox-rust-export-worker`; published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill proves
  image-tag rollback across that artifact-worker pair. Historical wording remains useful as a stop-line reference: published rollback pair still does not extend to `blackbox-rust-export-worker` in the older auth-lane-only `v0.2.9` / `v0.2.11` sense, and those historical `release.yml` revisions therefore had no truthful released pair or manifest-backed rollback target for the export worker. Those release-path
  proofs still do **not** satisfy shipped-path Rust write proof, Python
  stop-writing proof, or real-handoff rollback discoverability. The
  export-first live writer feasibility audit is **not** public Rust export route
  ownership handoff; those local proofs are still **not** published/shipped
  release-path artifact-worker proof, **not** Python stop-writing proof,
  **not** a live owner flip, **not** full storage/artifact handoff, **not**
  completion-grade published/shipped rollback proof, **not** storage/artifact
  ownership handoff, **not** Phase 5 decommission, and **not** Python
  retirement.
37s4a. `audit_backend_rust_phase_e_export_stop_writing_acceptance.py` now
   promotes the published rust-only export attribution into the next narrow
   Phase E acceptance fact: export stop-writing acceptance is now closed only
   for the published rust-only exact-match export artifact. The accepted scope
   is export job `dec6b422-735a-4eb3-9287-f7130923f9e9`,
   `dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz`, 747 bytes, observed through
   published `v0.2.13` Rust trigger, job status, export history, and download
   while the runtime snapshot excludes `blackbox-api` and `blackbox-worker`.
   The same audit also requires the Python router candidate-write test that
   proves the trigger branch does not create a local Python `AsyncJob` or
   enqueue `export_user_task`, and it preserves the 2026-04-29 separation
   between published rollback discoverability job
   `9c21314f-9ada-4b8b-b0f9-fb867118ea04` and the rust-only writer attribution
   job. This is **not full Phase E storage/artifact handoff**, **not** backup
   cleanup-coupled handoff acceptance, **not** completion-grade rollback
   handoff acceptance, **not** restore/upload/media ownership handoff,
   **not** cleanup-handoff proof, **not** external storage sign-off, and
   **not** Python retirement.
37s4b. `audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py`
   records the same accepted export artifact rollback probe without closing the
   handoff acceptance: the same accepted export artifact is now Python-rollback
   discoverable via `.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`,
   while export rollback/discoverability handoff acceptance remains blocked by
   external sign-off and route-owner manifest flip. External storage sign-off for
   export transfer remains pending until a real verdict is recorded, and the
   route-owner manifest can truthfully flip export storage/artifact ownership
   only after that gate aligns. This audit keeps the published rollback job
   prerequisite-only and distinct from the stop-writing artifact. It is **not
   export rollback/discoverability handoff acceptance**, **not full Phase E
   storage/artifact handoff**, **not**
   external storage sign-off, **not** Phase E completion, and **not** Python
   retirement.
37s5. `audit_backend_rust_batch_a_backup_writer_feasibility.py` now turns the
   next truthful E2 stop-line into executable repo truth: backups remain the
   second Batch A class, but the repo now has a narrow manual backup producer
   transfer: public `POST /api/v1/data/backup` exact-match trigger can land on
   Rust, `JobType.BACKUP` is present, and Rust now has a
   `backup_artifact` candidate domain plus internal backup start/execute
   queue/worker plumbing beneath `/_internal/candidate-write/backup/start`.
   Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)`
   in `candidate_write` mode and validates the returned `job_id`, `status`, and
   `target_date` before recording a cron success result. Repo-local
   Rust-produced archive/list visibility parity now exists:
   `storage_mixed_artifact_probe` reuses Rust
   `write_storage_archive(...)` to materialize a compatible archive under the
   normal backup root, and Python `list_backups(...)` can discover it. The
   remaining stop-line is live shipped-worker handoff proof plus
   storage/artifact proof and rollback discoverability rather than missing
   producer transfer or missing repo-local archive/list parity.
   Isolated local repo-head backup live proof now also exists in
   `.omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json`:
   local `blackbox-rust-api`, `blackbox-rust-backup-worker`, and
   `blackbox-gateway` images can complete a gateway exact-match backup trigger,
   write `2026-04-22.tar.gz` under the shared normal backup root, and make
   `GET /api/v1/data/jobs/{job_id}` plus `GET /api/v1/data/backups` observe
   that Rust-produced archive as `completed` / listed. That same local drill
   also exposed and then required a narrow repo fix in
   `rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs`: real
   backup jobs were being filtered out of the Rust public job-status lookup and
   falsely surfaced as `Async Job not found`. Local repo-head backup rollback
   discoverability proof now also exists in
   `.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json`:
   after recreating only `blackbox-gateway` with rollback env pointing the
   exact-match Rust upstreams back to Python, the separate rollback-supplement Rust-produced backup job
   returned 200 for job status, backup list, and restore trigger; after
   restoring the gateway baseline, the rollback-supplement job status and
   backup list checks still returned 200. This closes a **local repo-head rollback discoverability** slice for
   backup only, not a published/shipped release-path proof or handoff claim. truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends
   to `blackbox-rust-backup-worker`; published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill proves
   image-tag rollback across that artifact-worker pair. Historical wording remains useful as a stop-line reference: `blackbox-rust-backup-worker`: those historical `release.yml` revisions
   predate `rust-backup-worker-runtime`, so that artifact worker still has
   no truthful released pair or manifest-backed rollback target. Those release-path
   proofs still do **not** satisfy shipped-path Rust write proof, Python
   stop-writing proof, or real-handoff rollback discoverability. New branch-level guards now prove the public/manual candidate path skips Python `AsyncJob` creation / `backup_user_task.kiq(...)` and the cron candidate path skips Python `create_backup(...)` / cleanup, but those guards are still below global stop-writing acceptance. This local proof is still **not**
   published/shipped release-path artifact-worker proof, **not** Python
   stop-writing proof, **not** a live owner flip, **not** storage/artifact
   ownership handoff, **not** completion-grade published/shipped rollback proof,
   **not** Phase 5 decommission, and **not** Python retirement.
   The Batch A backup-writer feasibility audit is **not** backup runtime migration to Rust, **not**
   backup artifact ownership handoff, **not** scheduler owner transfer, **not**
   Python stop-writing proof, **not** rollback discoverability after a real
   handoff, **not** Phase 5 decommission, and **not** Python retirement.
37s5a. `audit_backend_rust_phase_e_published_artifact_worker_smoke.py` now
   freezes the stronger published Phase E Batch A truth: `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` records that the published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run exact-match export/backup green, `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for those Rust-produced artifacts, and the worker-down / rust-only exact-match drills are historical published `v0.2.13` evidence: export/backup stayed green while `07-restore-trigger-for-backup.json` returned 502 before the current repo-head restore exact-match ingress/job-emitter cutover. Treat that 502 as historical evidence only, not current route-owner truth. The 2026-04-28 attribution rerun at `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json` also proves one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through public read surfaces while Python API/worker are absent. The 2026-04-29 acceptance-gap rerun at `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json` now keeps the published rollback job ids (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) distinct from the rust-only writer-attribution job ids (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`) records the remaining acceptance gaps as missing, and states that the same backup filename/date is not treated as same acceptance artifact. This newer bundle is **not** final Phase E-wide Python stop-writing acceptance, **not** cleanup-coupled backup handoff acceptance, **not** cleanup-handoff proof, **not** restore/upload/media handoff, **not** external storage sign-off, **not** Phase E completion, and **not** Python retirement.
37s5b. `audit_backend_rust_phase_e_backup_stop_writing_acceptance.py` now
   promotes the published rust-only backup attribution into the next narrow
   Phase E backup acceptance fact: backup stop-writing acceptance is now closed
   only for the published rust-only exact-match backup artifact. The accepted
   scope is backup job `c6c83981-d287-4f81-a9f9-2467fbe7297a`,
   `2026-04-27.tar.gz`, 747 bytes, observed through published `v0.2.13` Rust
   trigger, job status, and backup list while the runtime snapshot excludes
   `blackbox-api` and `blackbox-worker`. The same audit requires both
   branch-level guards: public/manual backup candidate-write trigger must not
   create Python `AsyncJob` / `backup_user_task.kiq(...)`, and cron candidate
   branch must not call Python `create_backup(...)` or backup cleanup. This is
   **not full Phase E storage/artifact handoff**: backup cleanup-coupled
   handoff acceptance remains pending, as do completion-grade rollback handoff
   acceptance, restore/upload/media ownership handoff, cleanup-handoff proof,
   external storage sign-off, Phase E completion, and Python retirement.
37s5c. `audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py`
   records the same accepted backup artifact rollback/restore plus disabled
   cleanup-window probes without closing backup handoff acceptance: the same
   accepted backup artifact is now Python-rollback discoverable via `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`,
   old cleanup disabled after backup owner transfer is now proved via
   `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`,
   and no duplicate deletion or orphaned metadata across the cleanup window is
   now proved. backup cleanup-coupled handoff acceptance remains blocked by
   external sign-off; external storage sign-off still pending unless actually
   received. This audit is **not backup cleanup-coupled handoff acceptance**,
   **not full Phase E storage/artifact handoff**, **not**
   cleanup-handoff proof, **not** external storage sign-off, **not** Phase E
   completion, and **not** Python retirement.
37s6. `audit_backend_rust_phase_e_batch_b_prep_truth.py` now freezes the next
   truthful Phase E Batch B stop-line in executable form: restore now has an
   internal Rust candidate_write restore-start job-emitter prep helper（rejects non-basename archive filenames before ownership gate/service lookup/enqueue）, internal `/_internal/candidate-write/restore/archive-preflight` adapter with `user_id`/`filename` identity echo validation, internal `/_internal/candidate-write/restore/upload-stage` adapter with `user_id`/`filename` identity echo validation, scoped import `/_internal/candidate-write/restore/import-archive-preflight` / `/_internal/candidate-write/restore/import-upload-stage` adapters, internal `/_internal/candidate-write/restore/closeout-plan` adapter with `user_id`/`job_id` identity echo validation, a Rust public restore trigger handler is exact-match ingress/job-emitter only and rejects non-basename archive filenames before backup-list lookup/restore-start service lookup, and restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus a non-mutating archive/import/normalization/upload replacement-risk summary, with the stage helper validating `data.json` plus upload entry safety before touching stage/backup/uploads directories, and restore_closeout_plan completed/failed closeout shape plus user-status reset prep with `user_id`/`job_id` identity echo validation, while request-scoped import path only calls Rust import archive preflight/upload-stage under `settings.STORAGE_PATH/tmp` and `import-{user_id}-*.tar.gz` basename guards and
   restore archive preflight responses echo `user_id`/`filename` and Python rejects identity mismatches before trusting matched Rust preflight plans,
   restore upload-stage responses echo `user_id`/`filename` and Python rejects identity mismatches before trusting staged file results, and
   Python now also confirms matched Rust restore/import upload-stage file paths are visible under the Python uploads directory before skipping fallback extraction, and
   restore closeout-plan responses echo `user_id`/`job_id` and Python rejects identity mismatches before trusting planned job closeout, and
   Python worker/runtime plus archive/import closeout remain authoritative; repo-local restore
   ingress compatibility now also exists for a Rust-compatible archive filename
   under the normal shipped backup root, upload/media remains Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust
   metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep primitives, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only.
   Additional focused media-router regressions now pin that same prep-only
   boundary as: upload/media remains Python-mounted route-family/generated-image
   owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension
   validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust metadata guard +
   storage-path materializer plus internal file write/delete/visibility, MediaAsset
   create/delete/list/lookup prep primitives, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload
   create/delete composite prep primitives plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete
   below route-family ownership, with regression coverage
   that successful candidate_write serve gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read and missing/user-mismatched
   candidate_write delete stops at the Rust lookup ownership gate before composite delete,
   user-upload/generated-image candidate_write upload-composite payload-return prep branches,
   user-upload candidate_write delete-composite prep branch, and
   generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only. The same Batch B stop-line is also indexed for the top-level storage/artifact blocker as: restore remains Python worker/runtime plus archive/import closeout while the candidate_write restore-start job-emitter prep helper rejects non-basename archive filenames before ownership gate/service lookup/enqueue and public restore trigger handler is Rust exact-match ingress/job-emitter only with its non-basename archive filename guard before backup-list lookup/restore-start service lookup, and upload/media remains Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only, while the restore-side Rust slices
   in this family are now the internal
   `backup_restore_vector_rebuild_followup` helper plus the candidate_write
   restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus the internal `/_internal/candidate-write/restore/archive-preflight` adapter with `user_id`/`filename` identity echo validation plus Python `restore_from_backup(...)` non-mutating Rust-preflight-vs-Python archive/import/upload plan parity guard plus the internal `/_internal/candidate-write/restore/upload-stage` adapter with `user_id`/`filename` identity echo validation plus scoped import `/_internal/candidate-write/restore/import-archive-preflight` / `/_internal/candidate-write/restore/import-upload-stage` adapters plus the internal `/_internal/candidate-write/restore/closeout-plan` adapter with `user_id`/`job_id` identity echo validation plus the public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep with `user_id`/`job_id` identity echo validation.
   The Phase E Batch B restore/upload prep truth audit now freezes restore as
   prep-only: not restore runtime ownership handoff, not restore/import status
   closeout handoff, and not upload/media runtime or storage ownership handoff.
   Current G103 media storage-blocker truth is narrower and source-bound:
   upload/media public list/upload/file-serving/delete is Rust-owned route-scoped
   media truth while generated-image runtime/storage side effects remain
   Python-owned/pending, with candidate_write list/lookup using Rust truth, with
   Rust lookup+visibility-gated serve and Rust lookup-gated delete, and with the
   direct Rust public upload route resolving common image/pdf/video/audio byte
   signatures before the DB boundary, and Rust metadata guard + storage-path
   materializer plus internal file write/delete/visibility, MediaAsset
   create/delete/list/lookup, MessageMedia link with same-user owner gate prep
   plus display-order validation before the message-media route requires a
   database pool, upload create/delete composite prep primitives plus
   generated-image rollback visibility prepare evidence as prep-only
   delete-request materialization plus Rust dangerous-extension / allowed
   MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP
   dimension metadata consistency guard, common image/pdf/video/audio
   byte-signature mismatch guard, and same-user public-route candidate
   upload/delete gates before the upload-create/upload-delete routes require a
   database pool, candidate_write public list/lookup Rust truth with owner guard
   plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below
   route-family ownership, user-upload/generated-image candidate_write
   upload-composite payload-return prep branches, user-upload candidate_write
   delete-composite prep branch, and generated-image candidate_write
   MessageMedia-link prep branch with same-user owner gate enforcement and
   display-order validation before the message-media route requires a database
   pool only. This remains not generated-image runtime or broad storage ownership
   handoff, **not** cleanup handoff, **not** route-owner manifest storage flip,
   and **not** storage/artifact handoff.
   The Phase E Batch B restore/upload prep truth audit is **not**
   restore runtime ownership handoff, **not** restore/import status closeout
   handoff, **not** upload/media runtime or storage ownership handoff, **not**
   route-family-complete public-route-wired `MediaAsset` ownership, **not** `MessageMedia` ownership, **not** generated-image storage ownership transfer, **not** Rust-side stage-and-swap
   parity, **not** public `/api/v1/data` or `/api/v1/media` cutover (the exact restore trigger remains a narrow ingress/job-emitter exception), **not**
   Phase 5 decommission, and **not** Python retirement.
37t. `audit_backend_rust_phase5_completion_readiness_truth.py` now audits the
   Phase 5 blocker matrix, route-owner manifest, Phase E/G gap truth, the
   route-owner readiness truth audit, `audit_backend_rust_phase5_blocker_truth.py`,
   and the README / verification summary layers so the repo can answer the
   simple “is Phase 5 actually complete?”
   question with executable blocker truth only: no. Broad public `/api`,
   remaining non-auth Python router retirement, runtime/scheduler ownership is source-bound ready,
   storage/artifact ownership,
   `storage_artifact_partial_progress`, including
   `restore_artifact_partial_prerequisites_ready=true`, plus
   `phase_e_g_current_partial_progress`,
   `remaining_flow_plan_current_partial_progress`,
   `phase5_completion_truth_ready=true`,
   `phase_e_g_current_partial_progress_ready=true`,
   `remaining_flow_plan_truth_ready=true`,
   `full_replacement_current_plan_partial_progress_ready=true`,
   `full_replacement_current_plan_truth_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`,
   `leader_only_f3_cutover_still_blocked=true`, and
   `phase_e_g_gap_closure_still_blocked=true`, now remain visible as
   approval-first planning truth only plus bounded
   runtime/storage/route-family prep context only; they are partial blocker
   burn-down evidence only while approval/review closure and Python retirement
   still blocked; auth itself remains Rust-owned with no mounted Python rollback
   target. The Phase 5 completion readiness truth audit is **not**
   Phase 5 decommission, **not** storage/artifact ownership handoff,
   **not** Rust-only production verification, and **not** Python retirement;
   runtime/scheduler handoff is source-bound ready for the runtime lane only.
37u. `audit_backend_rust_python_retirement_blocker_truth.py` now audits the
   top-level Python-retirement blocker across the Phase 5 blocker matrix, the
   broad public `/api`, remaining non-auth Python router retirement,
   auth-retirement audit boundary, runtime/scheduler, storage/artifact,
   approval/review, and Phase 5 completion-readiness truth audits, plus the
   README / verification summary layers so Python retirement stays executable
   as blocked-by-current-repo-truth rather than drifting into decommission or
   handoff claims. It can also surface
   `phase_e_g_current_partial_progress`,
   `remaining_flow_plan_current_partial_progress`,
   `phase5_completion_truth_ready=true`,
   `phase_e_g_current_partial_progress_ready=true`,
   `remaining_flow_plan_truth_ready=true`,
   `full_replacement_current_plan_partial_progress_ready=true`,
   `full_replacement_current_plan_truth_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`,
   `leader_only_f3_cutover_still_blocked=true`, and
   `phase_e_g_gap_closure_still_blocked=true` as approval-first planning truth
   only plus bounded
   runtime/storage/route-family prep context only. It can also surface Phase 5
   `storage_artifact_partial_progress` with
   `restore_artifact_partial_prerequisites_ready=true`; that remains partial
   storage blocker burn-down only while `storage_artifact_handoff_ready=false`,
   broad public `/api` cutover still blocked, and
   `python_retirement_ready=false`.
37v. `audit_backend_rust_broad_public_api_blocker_truth.py` now also emits the
   current Phase F readiness matrix directly: Phase F broad cutover remains
   `phase_f_broad_cutover_ready=false`, F3 broad `/api` owner flip is not
   leader-allowed now, and the current Rust public exceptions are auth,
   token usage read/manual aggregate, user profile CRUD/default, media metadata-list/upload/file-serving/delete, provider credential list/detail/create/delete/official-validation, prompt variables plus prompt template/block/scheme method-gated exceptions, calendar anniversary writes and calendar month/festival GET/OPTIONS reads as Rust-owned no-mounted-rollback exceptions, backup public-read GETs, exact export
   trigger/download, exact backup trigger, and exact restore trigger ingress/job-emitter. Remaining public route-family
   work should stay in matrix/parity/rollback prep until Phase E, approval,
   runtime/scheduler, storage/artifact, and rollback gates close. It can also
   surface P0-P3 status current partial-progress context through
   `phase5_blocker_current_partial_progress` as blocker burn-down context only
   with `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`, and
   `leader_only_f3_cutover_still_blocked=true` while broad public `/api`,
   storage/artifact ownership handoff, and Python retirement remain blocked.
38. `audit_backend_rust_prompt_model_provider_internal_truth.py` now audits
   `route-owner-manifest-v0.md`, `phase5-decommission-blockers-20260329.md`,
   and the README/verification summary layers so the repo keeps prompt /
   model-preset / settings-model / provider-policy Rust anchors grounded as
   internal helper / control-plane truth only beneath the executable
   storage/artifact blocker decomposition and the still-pending route-owner /
   storage sign-off row rather than drifting into public route ownership
   transfer, admin/settings cutover, storage/artifact ownership handoff, or
   Python-retirement claims.
39. `audit_backend_rust_p0_p3_status_truth.py` now audits
   `route-owner-approval-packet-20260328.md`,
   `public-auth-gateway-verification.md`,
   `published-release-image-audit-20260401.md`,
   `memory-rebuild-runtime-phase-c-blockers-20260331.md`,
   `phase5-decommission-blockers-20260329.md`, plus
   `audit_backend_rust_route_owner_artifact_readiness_truth.py`, the repo-side
   tmp drill entrypoint materialization from
   `prepare_backend_rust_tmp_drill_stack.py`, and the README / verification
   summary layers so repo-facing status summaries can truthfully keep P0-P3
   frozen as: Phase A **approval-ready / approver-pending**, Phase B
   **Rust-owned auth route-family with no Python auth rollback target** while
   auth retirement is still not Python retirement, Gate B.5 **published
   auth-lane rollback proof closed**, **Phase C read/control-plane
   internalization landed**, broad public `/api` ingress Rust-default only,
   runtime/scheduler source-bound ready, the repaired storage context
   still nested under the pending route-owner / storage sign-off row rather
   than approved-state narration, and the Phase 5 storage/artifact blocker
   still grounded beneath the executable storage/artifact blocker decomposition
   rather than broad cutover, implied handoff readiness, or
   Python-retirement progress. It can also surface
   `phase5_blocker_current_partial_progress` with
   `phase5_blocker_truth_ready=true`,
   `python_retirement_blocker_truth_ready=true`,
   `phase5_completion_truth_ready=true`,
   `phase_e_g_current_partial_progress_ready=true`,
   `remaining_flow_plan_current_partial_progress_ready=true`,
   `full_replacement_current_plan_partial_progress_ready=true`,
   `full_replacement_current_plan_truth_ready=true`,
   `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`,
   `leader_only_f3_cutover_still_blocked=true`, and
   `phase_e_g_gap_closure_still_blocked=true` as approval-first planning truth
   only plus bounded
   runtime/storage/route-family prep context only while broad public `/api`
   completion beyond ingress default, storage/artifact ownership handoff, and
   Python retirement remain blocked.
   That tmp drill helper remains repo-side tmp
   drill env/override entrypoint only for repo-local recovery setup attempts,
   not same-stack recovery, not cleanup-handoff proof, not storage/artifact
   handoff, not Phase 5 decommission, and not Python retirement.
39a. `audit_backend_rust_full_replacement_current_plan_truth.py` now audits
   `audit_backend_rust_full_replacement_current_plan_truth.py`,
   `audit_backend_rust_broad_api_readiness_gate_truth.py`,
   `backend-rust-full-replacement-remaining-rust-first-plan-20260604.md`,
   `route-owner-manifest-v0.md`,
   `phase5-decommission-blockers-20260329.md`,
   `phase-e-storage-artifact-handoff-execution-board-20260411.md`,
   `nginx.conf`, `docker-entrypoint.sh`, `docker-compose.yml`, Python FastAPI /
   TaskIQ / scheduler entrypoints, and Rust API shell entrypoints so the current
   full-Rust replacement plan stays grounded in broad public `/api`
   Rust-default ingress truth while preserving the stop-line that this is not
   Phase 5 decommission. It can surface
   `broad_api_readiness_current_partial_progress` with
   `broad_api_readiness_gate_truth_ready=true`,
   `default_public_ingress_ready=true`,
   `broad_api_cutover_still_blocked=true`,
   `route_family_owner_transfer_still_blocked=true`,
   `phase_f_broad_cutover_ready=true`, and
   `leader_only_f3_cutover_allowed_now=true` as public ingress truth only, not
   route-family owner transfer. It can also surface
   `full_replacement_current_plan_partial_progress` with
   `phase5_completion_truth_ready=true` as bounded
   storage/route-family/Python-retirement context only. It can surface
   `storage_artifact_partial_progress` with
   `restore_artifact_partial_prerequisites_ready=true` as storage blocker
   burn-down context only while storage/artifact ownership handoff,
   route-family owner transfer, Phase 5 decommission, and Python retirement
   remain blocked. The full replacement current-plan truth audit is **not**
   proof that broad public `/api` ingress is enough for Phase 5 completion,
   **not** storage/artifact ownership handoff,
   **not** runtime/scheduler handoff, **not** Phase 5 decommission, and
   **not** Python retirement.
39b. `runtime_job_queue_contracts.rs`,
   `runtime_job_queue_contracts_probe.rs`,
   `runtime_job_queue_contracts.json`, `reliable_queue.rs`,
   `scheduler_lock.rs`, `scheduler_lock_redis.rs`, `error_log_cleanup_plan.rs`, `error_log_cleanup_handoff_evidence.rs`,
   `worker_owner_flip_guard.rs`, `worker_handoff_evidence.rs`,
   `memory_rebuild_table_fill_handoff_evidence.rs`,
   `scheduler_handoff_evidence.rs`, `moments_diary_worker_contracts.rs`,
   and `audit_backend_rust_runtime_job_queue_contract_truth.py` now make the Phase
   2 runtime queue/task-name/idempotency/retry/visibility/dead-letter/rollback
   stop-lines executable. The probe binary round-trips the typed Rust
   `RuntimeJobQueueContracts` payload and supports compact machine-readable JSON
   for audit artifacts, while staying below runtime/scheduler handoff. This freezes current truth that the Rust runtime
   lanes use Redis queue/task-name/idempotency/retry/visibility/dead-letter/rollback stop-lines,
   in-flight rollback policy and dual-completion stop-lines,
   reliable queue scaffold is Phase 2 prep only, scheduler lock Redis adapter is Phase 2 prep only,
   the owner-checked scheduler lock release plan deletes a Redis lock only when
   the observed owner still matches the acquired lease owner,
   export/backup/restore artifact workers and maintenance cleanup now have Rust
   candidate retry/dead-letter queue materialization plus processing-deadline
   lease-index materialization/cleanup and one-expired-payload pre-claim
   requeue, and error-log cleanup still remains below live operational
   promotion; worker owner-flip guard is Phase 2
   prep only and requires Rust worker readiness, reliable queue or
   visibility-timeout readiness, retry/dead-letter policy, Python old-consumer
   shutdown proof, queue drain observation, no-dual-consumer evidence, status
   closeout parity, in-flight rollback policy, and Python rollback target
   verification before any worker owner adoption, worker handoff evidence
   packet is Phase 2 decision evidence only and requires
   ready/processing/processing-deadline/dead-letter/old-owner queue observation plus
   expired-processing requeue / claim-cycle evidence and no-dual-consumer
   evidence before any owner flip decision, memory rebuild
   table_fill/all handoff evidence packet is source-bound current evidence for the
   Rust-owned table_fill/all default lane and records table-fill runtime parity
   evidence, finalize/token follow-up evidence, Python old-emitter shutdown
   evidence, queue partition observation, no-dual-consumer observation,
   in-flight rollback policy, and opt-in Python rollback target evidence, scheduler handoff
   evidence packet is Phase 2 decision evidence only and requires
   job-semantics approval evidence, live scheduler uniqueness observation,
   owner-checked release evidence,
   Python old-emitter shutdown evidence, no-dual-scheduler observation bound to the same schedule key and lock key,
   rollback behavior, in-flight duplicate policy, and rollback-target evidence
   before any scheduler owner flip decision, moments/diary worker
   contracts are Phase 2 prep only with `rust-moments-worker`,
   `rust-diary-worker`, `rust.moments.publish.execute`,
   `rust.moments.ai_reply.execute`, and `rust.diary.generate.execute` envelope
   plus reliable-queue message shapes, claim-inspection envelope validation,
   claim-result ack/retry/dead-letter plans, and claim-cycle expired-requeue inspection below any enqueue, worker
   execution, Redis claim/ack/retry/dead-letter mutation,
   or LLM/DB mutation owner transfer. A separate `moments-diary-worker-claim-once`
   role is Phase 2 candidate worker drill only: it is gated by candidate_write,
   `PYTHON_MOMENTS_WORKER_ENABLED=false`, `PYTHON_DIARY_WORKER_ENABLED=false`,
   and `RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=true`, uses
   `BLACKBOX_RUST_WORKER_OWNER_ID` plus
   `RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES`, targets configured
   ready/processing/processing-deadline/dead-letter queues, requeues expired
   processing payloads and claims at most one ready payload per moments/diary
   lane for claim-cycle inspection summaries, and remains without
   ack/retry/dead-letter, LLM calls, `AIMoment`/`AIMomentInteraction`/
   `AIDiaryEntry` writes, Python worker shutdown proof, no-dual-consumer
   production proof, scheduler/runtime ownership transfer, broadening `/api`,
   or Python retirement. The separate `maintenance-error-log-cleanup-worker-claim-once` role is candidate_write-only and requires explicit `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false` plus explicit `RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true`; it requeues expired processing payloads and claims at most one ready Rust maintenance error-log cleanup envelope for inspection only, without executing SQL deletes, ack/retry/dead-letter mutation, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad `/api` cutover, or Python retirement. The separate `maintenance-error-log-cleanup-worker-dispose-once` role is candidate_write-only and requires explicit `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false` plus explicit `RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true`; it requeues expired processing payloads, claims at most one ready Rust maintenance error-log cleanup envelope, and records a deterministic execution-unavailable failure through retry/dead-letter mutation without executing SQL deletes and without success ack, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broad `/api` cutover, or Python retirement. A separate `moments-diary-worker-dispose-once` role is
   Phase 2 candidate worker disposition drill only: it is gated by
   candidate_write, `PYTHON_MOMENTS_WORKER_ENABLED=false`,
   `PYTHON_DIARY_WORKER_ENABLED=false`, and
   `RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=true`, shares
   `BLACKBOX_RUST_WORKER_OWNER_ID` plus
   `RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES`, targets configured
   ready/processing/processing-deadline/dead-letter queues, and records a
   deterministic execution-unavailable failure through retry/dead-letter
   mutation without success ack, LLM calls, `AIMoment`/`AIMomentInteraction`/
   `AIDiaryEntry` writes, Python worker shutdown proof, no-dual-consumer
   production proof, scheduler/runtime ownership transfer, broadening `/api`,
   or Python retirement. `.env.example` and
   `.env.dev.example` expose the default `RUST_MOMENTS_QUEUE_NAME`,
   `RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME`, `RUST_DIARY_QUEUE_NAME`, and
   `RUST_DIARY_DEAD_LETTER_QUEUE_NAME` contract queues for runtime metrics and
   claim-drill wiring, and
   `PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned memory writeback execute consumer,
   `PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned due auto-fill finalize closeout,
   `PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned vectors-only memory rebuild worker,
   `PYTHON_MEMORY_REBUILD_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned table_fill/all memory rebuild worker,
   `PYTHON_MEMORY_REBUILD_EMITTER_ENABLED` now provides a default-on future
   stop-writing control surface for Python memory rebuild emitters in the
   memory rebuild API and backup/restore vector-rebuild follow-up path,
   `PYTHON_BACKUP_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned backup artifact worker,
   `PYTHON_EXPORT_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned export artifact worker,
   `PYTHON_RESTORE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned restore artifact worker,
   `RUST_RESTORE_EXECUTOR_ENABLED` now defaults on so exact-match restore triggers enqueue `rust.restore.execute` into `rust-restore-artifact`,
   `PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED` now provides a default-on
   future stop-writing control surface for Python backup/export/restore
   emitters before Python `AsyncJob` creation / TaskIQ enqueue,
   `PYTHON_MOMENTS_EMITTER_ENABLED` now provides a default-on future
   stop-writing control surface for the moment comment AI-reply enqueue path,
   `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED` now defaults off as opt-in rollback
   compatibility for the Python cleanup worker,
   Python admin cleanup route now delegates to the Rust cleanup trigger only in candidate_write mode,
   `BLACKBOX_RUST_ROLE=maintenance-worker` owns the narrow cleanup execution path,
   while the Python TaskIQ cleanup emitter fallback is opt-in rollback only,
   the default Python TaskIQ cleanup emitter fallback remains opt-in rollback only,
   and `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` now defaults off as opt-in rollback
   compatibility for the Python admin error-log cleanup emitter;
   `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` now stays default-off as rollback compatibility for the Rust-owned maintenance cleanup emitter lane,
   `PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` now provide default-on future stop-consuming control surfaces
   for Python moments publish/AI-reply and diary generation workers,
   restore trigger now defaults to Rust `rust.restore.execute` through `RUST_RESTORE_EXECUTOR_ENABLED=true`;
   Python `restore_user_task` remains opt-in rollback compatibility through `PYTHON_RESTORE_WORKER_ENABLED=true`,
   and the Rust restore-worker default path emits `rust.restore.execute` into `rust-restore-artifact`; Python TaskIQ scheduler still owns
   diary/moments/full cron evaluation, in-flight job
   handling remains drain/fail/requeue policy evidence only, dual-completion
   windows remain forbidden by contract rather than live shutdown proof, and
   `GET /runtime/metrics` now exposes read-only
   queue/processing/processing-deadline/dead-letter observations for Rust queue
   names including moments/diary contract queues plus the shared Python TaskIQ queue and
   read-only scheduler-lock target observations for backup/moments/diary cron
   lease keys, and Python runtime gate requested-state observations for worker,
   cron, and emitter gates, with stop-lines that say the metrics are
   operational visibility only, not Python TaskIQ shutdown, old-consumer drain
   proof, live duplicate suppression, scheduler handoff proof, container stop
   proof, or queue-drain proof. Rust vectors-mode and table_fill/all memory rebuild now default to Rust with Python rollback opt-in. The runtime job queue
   contract truth audit is **not** full runtime/scheduler
   handoff, **not** restore storage/artifact ownership handoff, **not** diary/moments
   scheduler owner transfer, **not** auto_fill_if_due broad orchestration, **not**
   storage/artifact ownership handoff, **not** production reliable-queue
   runtime integration, even though a Redis reliable-queue adapter candidate now
   materializes ready/processing/dead-letter queue names plus
   available_at_epoch_ms-gated Lua claim, LREM ack, and LPUSH
   retry/dead-letter plans, claim-cycle summaries that report the expired
   requeue batch before the next claim, a processing-deadline sorted-set index, expired
   processing-payload requeue primitives including bounded batch drain,
   read-only depth snapshots for ready/processing/dead-letter/deadline lanes,
   plus invalid-processing raw-payload dead-letter diagnostics below any
   production worker adoption, **not**
   production scheduler lock integration,
   **not** production scheduler lock release integration,
   **not** worker owner transfer, **not** Python old-consumer shutdown proof,
   **not** queue-drain proof, **not** worker handoff evidence completion,
   **not** broad runtime/scheduler handoff from memory rebuild table_fill/all evidence,
   **not** scheduler handoff evidence completion, **not** live old-emitter shutdown, **not** same-schedule no-dual-scheduler production observation,
   **not** reliable-queue adapter production wiring,
   **not** broad runtime/scheduler handoff from the memory writeback finalize default-off rollback gate,
   **not** memory rebuild table-fill/all Python worker shutdown proof,
   **not** memory rebuild emitter shutdown proof,
   **not** backup/export/restore broad worker shutdown proof,
   **not** backup/export/restore emitter shutdown proof,
   **not** moment comment AI-reply emitter shutdown proof,
   **not** moments/diary Python worker shutdown proof, **not** moments/diary
   LLM generation or AIMoment/AIMomentInteraction/AIDiaryEntry mutation ownership,
   **not** production export/backup/error-log cleanup stop-consuming,
   **not** production export/backup live operational promotion,
   **not** broad admin runtime transfer beyond maintenance cleanup,
   **not** error-log cleanup emitter shutdown proof,
   **not** live Redis duplicate-suppression proof under production cron,
   **not** broad public `/api` cutover, and **not** Python retirement.
39b2. `audit_backend_rust_route_family_flip_gate_truth.py` now makes the G005
   route-family production flip gate machine-verifiable without changing broad
   `/api`. Every route-family row stays `cutover_ready=false` until its
   per-family flip gate has Phase 1 DB/migration gate evidence, the Phase 3
   G004 schema-only route-owner proof, and the Phase 6 observability/security
   gate; job-dependent rows also require the Phase 2 runtime/scheduler gate
   for job or scheduler owner changes. This is a gate proof only: broad public
   `/api` remains on `DEFAULT_API_UPSTREAM`, and it is not route-family owner
   transfer, not storage/artifact handoff, not runtime/scheduler
   handoff, and not Python retirement.
39b1. `audit_backend_rust_route_owner_manifest_schema_truth.py` now makes the
   route-owner manifest row schema machine-verifiable as a schema-only route-owner proof.
   The shared `public_route_family_contracts.rs` /
   `public_route_family_migration_contracts.json` truth source now exposes
   `route_family`, `traffic_owner`, `db_owner`, `job_owner`, `storage_owner`,
   `rollback_target`, `nginx_env_knob`, `audit_command`, `phase_gate`,
   `readiness_mode`, `route_owner_approval`, `job_semantics_approval`,
   `storage_migration_approval`, `shadow_review_approval`, and `stop_line`
   for every route-family row, including observability/security
   rows for auth, error-report, admin audit/error-log, and provider validation
   boundaries. `db_owner`, `job_owner`, and `storage_owner` are schema aliases
   for the existing `db_write_owner`, `job_emitter_owner`, and
   `storage_artifact_owner` columns. Readiness uses the existing labels
   `disabled`, `shadow`, `candidate_write`, and `rust_owner`, and approval
   state is explicit before owner movement. This G004 proof is schema-only route-owner proof,
   not broad public `/api` cutover, not route-family owner transfer, not
   storage/artifact ownership handoff, not runtime/scheduler handoff, and not
   Python retirement.
39c. `public_route_family_contracts.rs`,
   `public_route_family_migration_contracts.json`, and
   `audit_backend_rust_public_route_family_matrix_truth.py` now make the Phase
   4 remaining public route-family migration matrix executable before any
   broad `/api` cutover. The matrix keeps auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, and provider/model/prompt/settings route families as Rust-owned without mounted Python rollback targets, while calendar anniversary writes and calendar month/festival GET/OPTIONS reads are Rust-owned without mounted Python rollback targets; media metadata-list/upload/file-serving/delete, character memory-toggle writes, character list/detail GET/OPTIONS plus create/update/exact DELETE, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python admin rollback target; backup public-read GETs, exact export trigger/download, exact backup trigger, exact restore trigger, and exact import trigger remain rollback-scoped hybrid exceptions while sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target; media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, auto_fill_if_due plus table_fill/all worker orchestration/writeback finalize/result shaping outside exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update, while admin /api/v1/admin* is Rust-owned with no mounted Python admin rollback target and narrow maintenance cleanup runtime is Rust-owned; scheduler ownership outside maintenance cleanup and non-maintenance runtime transfer remain explicit nonclaims; moments/diary GET/OPTIONS reads plus moments like/comment POST/OPTIONS writes are now rollback-scoped hybrid exceptions; conversation create/update/delete plus non-streaming branch-switch/message edit/delete/delete-from and chat-import routes are now rollback-scoped Rust gateway exceptions for GET/POST/OPTIONS list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS delete-from, and POST/OPTIONS chat-import while message send/regenerate SSE is gateway-routed to Rust-owned; auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, moments/diary scheduler/runtime ownership, remaining simple CRUD, while admin /api/v1/admin* is Rust-owned with no mounted Python admin rollback target and narrow maintenance cleanup runtime is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; scheduler ownership outside maintenance cleanup and non-maintenance runtime transfer remain explicit nonclaims; Memory hybrid routes are limited to vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, and best-effort structured-memory embedding side effects, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-fill config GET/PUT row read/upsert, memory rebuild estimate/active/status lookup and vectors-mode AsyncJob enqueue/cancel through candidate write, health/audit/visibility support reads/upsert plus health rebuild_clear audit emission, memory record CRUD/search/AI-update with Rust-side stale embedding NULL clearing for vectorized table mutations, and exact vector-clear DELETE; memory GET/OPTIONS reads plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are now gateway-routed to Rust for vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, memory rebuild control-plane, memory record CRUD/search/AI-update, and vector clear via `rust/crates/api-shell/src/public_api/memory.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, and `nginx.conf`; media now has gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list, POST/OPTIONS /api/v1/media/upload multipart upload, and UUID GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete exceptions in
   `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`; Rust route-scoped user upload/delete writes file and MediaAsset rows while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api remain outside this slice; moments/diary now have direct Rust sidecar read route registration in
   `rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs`
   through matching nginx read-only exceptions plus moments like/comment write exceptions below route-family-complete ownership, and admin GET/PATCH/OPTIONS system-settings, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now rollback-scoped Rust gateway exceptions for
   system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail in `rust/crates/api-shell/src/public_api/admin.rs` and `rust/crates/api-shell/src/public_api/mod.rs`
   below admin write/runtime ownership. This makes the
   remaining public route-family migration matrix executable as parity/rollback
   prep only; the public route-family matrix truth audit is **not** broad public
   `/api` cutover, **not** route-family owner transfer, **not**
   storage/artifact ownership handoff, **not** runtime/scheduler handoff, and
   **not** Python retirement.
39c0. G031 refresh keeps the remaining public route-family migration matrix executable after retiring the mounted Python characters rollback target: auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, and characters route families as Rust-owned without mounted Python rollback targets, while calendar anniversary writes and calendar month/festival GET/OPTIONS reads are Rust-owned without mounted Python rollback targets; media metadata-list/upload/file-serving/delete, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python admin rollback target; backup public-read GETs, exact export trigger/download, exact backup trigger, exact restore trigger, and exact import trigger remain rollback-scoped hybrid exceptions. The characters route-family Python rollback dependency is retired: `backend/app/main.py` no longer imports or mounts `characters.router`, `backend/app/routers/characters.py` is compatibility/reference only, and character memory-toggle plus list/detail/create/update/exact DELETE rows now record Rust-owned route-family/no mounted Python characters rollback target. This is not broad public `/api` cutover, not conversations/chat/SSE expansion, not generated-image/media Vision ownership, not memory-write side-effect ownership beyond character row/default auto-fill config setup, not runtime/scheduler handoff, not storage/artifact handoff, not approval/review closure, and not Python retirement.
39c1. `calendar_contracts.rs`, `calendar_contracts.json`,
   `rust/crates/api-shell/src/public_api/calendar.rs`, `nginx.conf`, and
   `audit_backend_rust_calendar_contract_prep_truth.py` now make the G030
   calendar route-family Python rollback dependency is retired: direct Rust
   calendar route registration, festival parity, month/festival GET/OPTIONS
   reads, and anniversary MemoryEvent create/update/delete writes are
   executable with no mounted Python calendar rollback target. The
   `/api/v1/calendar month/festival reads` and `/api/v1/calendar anniversary
   writes` public route-family rows stay `cutover_ready=false` while recording
   `readiness_mode=route_family_retired_python_rollback`. Calendar
   month/festival GET/OPTIONS reads and calendar anniversary write routes now
   land on Rust without a mounted Python calendar rollback target while Vision
   auto-tag runtime ownership, MediaAsset storage/artifact ownership, broad
   public `/api`, runtime/scheduler handoff, approval/review closure, and
   Python retirement remain blocked.
39c2. `sticker_contracts.rs`, `sticker_contracts.json`,
   `rust/crates/api-shell/src/public_api/stickers.rs`, and
   `audit_backend_rust_sticker_contract_prep_truth.py` now make sticker route-family Rust ownership executable for pack/sticker/search/match handlers plus POST/OPTIONS `/api/v1/stickers/auto-tag`.
   This records pack and sticker response shapes, search/match result shape, max-size and locale constraints, nullable cover-url patch behavior, provider-gateway image payload support, route-scoped MediaAsset image reads, Python-compatible auto-tag parsing, and best-effort token usage recording. The
   `/api/v1/stickers` public route-family row is `route_family_retired_python_rollback` and
   `cutover_ready=false` with pending route-owner, job-semantics,
   storage-migration, and shadow-review approvals while generated-image media runtime, broad MediaAsset storage/artifact ownership, broad public `/api`, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked.
39c2a. `rust/crates/api-shell/src/public_api/diary.rs`,
   `rust/crates/api-shell/src/public_api/mod.rs`, and
   `audit_backend_rust_moments_diary_cron_owner_truth.py` now make the diary public HTTP route-family retirement executable through GET/OPTIONS `/api/v1/diary`, GET/OPTIONS `/api/v1/diary/list`, GET/OPTIONS `/api/v1/diary/dates`, and POST/OPTIONS `/api/v1/diary/generate` nginx exceptions.
   This records get-by-date, date-range list, month date-list, manual `AIDiaryEntry` generation, PostgreSQL timezone-aware interaction probing, main-chat provider execution, best-effort token usage, and best-effort memory vectorization while keeping manual diary generation now lands on Rust while cron/TaskIQ diary worker ownership, scheduler/cron ownership, broad public `/api`, and Python retirement remain Python-owned or blocked.
39c2b. `rust/crates/api-shell/src/public_api/moments.rs`,
   `rust/crates/api-shell/src/public_api/mod.rs`, and
   `audit_backend_rust_moments_diary_cron_owner_truth.py` now make the moments public HTTP route-family retirement executable through GET/OPTIONS `/api/v1/moments/feed`, POST/OPTIONS `/api/v1/moments/generate`, GET/OPTIONS `/api/v1/moments/{moment_id}/interactions`, and POST/OPTIONS `/api/v1/moments/{moment_id}/like` and `/api/v1/moments/{moment_id}/comment` nginx exceptions.
   This records feed pagination, cursor parsing, interaction/media enrichment, manual `AIMoment` generation, trigger validation, main-chat provider execution, best-effort token usage, best-effort memory vectorization, like/comment counts, user-liked
   response shape, like toggle idempotency, and comment `MomentInteractionResponse` shape while manual moment generation now lands on Rust while cron moment generation, AI-reply worker ownership, scheduler/cron ownership, broad public
   `/api`, and Python retirement remain Python-owned or blocked.
39c3. `user_profile_contracts.rs`, `user_profile_contracts.json`, and
   `audit_backend_rust_user_profile_contract_truth.py` now make the
   user-profile route-family is Rust-owned with no Python user-profile rollback target
   current truth executable. `backend/app/main.py` no longer mounts `user_profiles.router`,
   while `backend/app/routers/user_profiles.py` stays compatibility/reference only
   for reviewed rollback reconstruction. This records response shape,
   clear-optional-field update shape, default/delete guard messages, and
   username/signature constraints while keeping this slice not broad public `/api` cutover,
   not non-user-profile Python router retirement, not conversations/profile-binding
   semantics outside this route family, not storage/artifact handoff, not
   runtime/scheduler handoff, not approval/review closure, and not Python retirement.
39c4. `error_report_contracts.rs`, `error_report_contracts.json`, and
   `audit_backend_rust_error_report_contract_truth.py` now make
   error-report frontend create Rust contract truth executable for the
   Rust-owned exact-match `/api/v1/error-reports` route-family. The
   `/api/v1/error-reports` public route-family row is
   `route_family_retired_python_rollback` and `cutover_ready=false` with no
   mounted Python error-report rollback target. This
   records create request, success response, request-id header, validation
   limits, frontend persistence source, and a boundary marker that the Rust
   maintenance-worker cleanup runtime is separate from frontend create. The
   maintenance cleanup runtime is Rust-owned separately via
   BLACKBOX_RUST_ROLE=maintenance-worker, while long-tail admin error-log CRUD,
   broad public `/api`, runtime/scheduler handoff outside maintenance cleanup,
   approval/review closure, and Python retirement remain outside this slice.
39c5. `provider_model_prompt_contracts.rs`,
   `provider_model_prompt_contracts.json`,
   `rust/crates/api-shell/src/public_api/prompts.rs`,
   `rust/crates/api-shell/src/public_api/providers.rs`, and
   `audit_backend_rust_provider_model_prompt_contract_truth.py` now make the
   F-B provider/model/prompt/settings contract truth executable before any
   owner-transfer claim. This records the existing Rust internal validation,
   read, policy, default-scaffolding, and error-materialization helper surface
   plus gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/blocks/schemes GET/POST/PATCH/DELETE/OPTIONS method-gated exceptions, render-preview POST/OPTIONS gateway exception, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, and model-preset CRUD/validation plus settings assignment PATCH gateway exception registration for public
   providers/prompts/prompt-schemes/model-presets/settings-models while keeping
   public model-preset CRUD write ownership, settings assignment full settings ownership, and residual prompt/model traffic outside the listed prompt method-gated exceptions through
   `DEFAULT_API_UPSTREAM` while Rust owns default prompt scaffolding side effects on GET reads. Provider custom `base_url` validation remains
   public HTTPS-only, blocks localhost/private-network targets, rejects
   embedded credentials, and does not widen trusted success semantics. Broad
   public `/api`, storage/artifact handoff, and Python retirement remain
   outside this slice. This includes a prompt variables catalog GET/OPTIONS
   gateway exception plus Rust default prompt scaffolding auto-create/self-heal
   on template/scheme GET reads, not full settings ownership, broad `/api` cutover, storage/artifact handoff, or Python retirement.
39c6. `character_conversation_contracts.rs`,
   `character_conversation_contracts.json`,
   `rust/crates/api-shell/src/public_api/characters.rs`,
   `rust/crates/api-shell/src/public_api/conversations.rs`, and
   `audit_backend_rust_character_conversation_contract_truth.py` now make
   F-C character/conversation/message-history contract truth executable.
   This records the existing Rust internal character read/error/memory-toggle/
   memory-recall helper contracts, the character memory-toggle write hybrid
   exception plus gateway-routed Rust GET/POST/OPTIONS list/create and
   GET/PATCH/DELETE/OPTIONS detail exceptions, and gateway-routed Rust
   GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS
   detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches,
   POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete,
   POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and
   POST/OPTIONS chat-import handlers. Rust-owned conversation/chat-import route-family;
   Python conversations/chat_import routers are compatibility/reference only and
   no mounted Python conversation/chat-import rollback target remains.
   It also records conversation read/error/message-history contracts, internal
   non-mutating `/_internal/conversations/create-boundary/preflight`,
   `/_internal/conversations/delete-boundary/preflight`,
   `/_internal/conversations/update-boundary/preflight`,
   `/_internal/conversations/branch-switch-boundary/preflight`,
   `/_internal/conversations/message-delete-boundary/preflight`,
   `/_internal/conversations/message-batch-delete-boundary/preflight`,
   `/_internal/conversations/message-edit-boundary/preflight`,
   `/_internal/conversations/message-send-boundary/preflight`, and
   `/_internal/conversations/message-regenerate-boundary/preflight`, plus
   narrow chat `candidate_write` helper contracts. public `/api/v1/characters`
   create/update now routes to Rust through rollback-scoped POST/PATCH exceptions while public `/api/v1/conversations` create/update/delete, messages read/send, branch read/switch, message edit/delete/delete-from, message regenerate, and chat-import are Rust-owned route-family handlers behind exact/regex `RUST_API_UPSTREAM` gateway exceptions. Conversation/chat-import route-family Python rollback dependency is retired; public `/api/v1/conversations` no longer has a mounted Python conversation/chat-import rollback target, and rollback requires restoring a reviewed Python route target or approved service. Broad public `/api`, storage/artifact handoff, schedulers/workers ownership outside current Rust lanes, table_fill/all or writeback runtime ownership, approval/review closure, and
   Python retirement remain outside this slice. Character memory-toggle writes
   land on Rust as a rollback-scoped regex exception; exact character DELETE is
   gateway-routed to Rust through the character detail regex; the delete
   boundary is frozen as Python `_load_owned_character_or_404(...)` permission
   gating plus candidate_write preflight invokes Rust internal
   `/_internal/characters/delete-boundary/preflight` before Python rollback
   `db.delete/commit`, a single Rust sidecar
   `DELETE FROM ai_characters WHERE id = $1 AND user_id = $2` shape, and
   DB-level `ondelete=CASCADE` inventory for prompt, memory, conversation,
   diary/moment, vector, calendar, auto-fill, and generic memory dependents.
   Conversation CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/
   MESSAGE-BATCH-DELETE/MESSAGE-EDIT and chat-import now have gateway-routed
   Rust public ownership for their non-streaming mutations/parser-merge path;
   MESSAGE-SEND/MESSAGE-REGENERATE now route gateway traffic to Rust-owned SSE
   send/regenerate while Python conversations/chat_import routers are
   compatibility/reference only and are not mounted rollback targets.
39c6a. `character_write_contracts.rs`,
   `character_write_contracts.json`, and
   `audit_backend_rust_character_write_contract_truth.py` now freeze the
   Character create/update request/default contract transfer for G005. Character
   create/update request/default contract transfer records Python `CharacterCreate`
   / `CharacterUpdate` field shape, create default repair, update sparse/null
   semantics, memory-recall helper behavior, prompt default-template/default-
   scheme scaffolding, template/scheme validation, `AICharacter` create/update
   writes, and auto-fill config side effects. The POST/PATCH public Rust route
   owner now performs the create/update path while Python routers remain mounted
   for rollback. Create/update candidate_write still invokes internal
   non-mutating `/_internal/characters/create-boundary/preflight` and
   `/_internal/characters/update-boundary/preflight` helpers. The create
   preflight validates create-field allowlist plus required `name` before Rust
   public create fills default scheme ids, validates template/scheme bindings,
   inserts `AICharacter`, materializes the response, and performs best-effort
   default auto-fill config setup. The update preflight validates owned-character
   existence plus sparse update-field allowlist before Rust public update
   validates supplied template/scheme bindings, preserves sparse/null defaults,
   updates the `AICharacter` row, and materializes the response. This remains
   not memory-write side-effect ownership beyond character row/default auto-fill
   config setup, not conversations/chat/SSE, not model-preset CRUD, and broad
   public `/api`, storage/artifact handoff, and Python retirement remain outside
   this slice.
39c7. `memory_route_family_contracts.rs`,
   `memory_route_family_contracts.json`,
   `backend/tests/contracts/test_memory_route_family_contracts.py`, and
   `backend/tests/docs/test_audit_backend_rust_memory_route_family_contract_truth.py`
   now make F-D memory route-family contract truth executable before any
   owner-transfer claim. This records existing memory retrieve contracts,
   table-fill HTTP error materializers, vectors-only memory rebuild runtime /
   control-plane helpers, memory writeback internals, direct Rust sidecar vector
   list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, and exact vector-clear DELETE ownership in `rust/crates/api-shell/src/public_api/memory.rs`
   and `rust/crates/api-shell/src/public_api/mod.rs` through nginx GET/POST/PATCH/DELETE/OPTIONS method-gated exceptions,
   while auto_fill_if_due orchestration beyond vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, and table-fill scheme/block writes, default table-fill scheme creation/legacy block patching, writeback finalize/result shaping
   follow-up, and scheduler ownership remain Python-owned through
   `DEFAULT_API_UPSTREAM`. `audit_backend_rust_memory_route_family_contract_truth.py`
   checks this against `route-owner-manifest-v0.md`,
   `verification-evidence.md`, and
   `phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md`. Broad
   public `/api`, storage/artifact handoff, and Python retirement remain
   outside this slice.
39d. `storage_artifact_handoff_contracts.rs`,
   `storage_artifact_handoff_contracts.json`,
   `storage_artifact_handoff_current_summary_probe.rs`, and
   `audit_backend_rust_storage_artifact_handoff_matrix_truth.py` now make the
   Phase E storage/artifact handoff matrix executable before any owner-transfer
   claim. The matrix keeps export/backup narrow acceptance progress below
   storage/artifact handoff, while restore, upload/media/generated-image, and
   cleanup authority remain Python-owned beyond prep helpers. The Rust current
   summary materializer/probe is bound as blocked-current evidence only with
   `storage_artifact_handoff_current_rust_binding_ready=true`, while
   `storage_artifact_handoff_ready=false` and
   `external_storage_signoff_verdict_ready=false` remain explicit. It can now
   also surface restore partial prerequisite rows:
   `restore_artifact_partial_prerequisites_ready=true` with
   `rust_restore_execution_effects_packet_ready=true`,
   `same_effects_python_rollback_visibility_ready=true`, and
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`; these are
   partial restore prerequisites only and are not storage/artifact handoff. This
   makes the Phase E storage/artifact handoff matrix executable as
   blocker-burn-down prep only; the storage/artifact handoff matrix truth audit
   is **not** Phase E completion, **not** storage/artifact ownership handoff,
   **not** route-owner manifest storage flip, **not** external storage sign-off,
   **not** broad public `/api` cutover, and **not** Python retirement.
39e. `audit_backend_rust_storage_artifact_split_gate_truth.py` now makes the
   G006 storage/artifact split-gate truth executable across export, backup,
   restore, media/generated-image, and cleanup authority before any handoff
   claim. It records that export and backup have only narrow stop-writing plus
   same-artifact rollback progress below handoff; restore has a
   no-dual-consumer guard and old-consumer shutdown guard but remains blocked below Python-owned
   runtime/storage stop-lines through
   `audit_backend_rust_restore_no_dual_consumer_truth.py`; the
   `audit_backend_rust_restore_handoff_evidence_truth.py` restore handoff
   evidence proof-gate is packet-only and keeps live restore handoff false;
   it also reads the current handoff-matrix restore partial prerequisite
   summary so `restore_artifact_partial_prerequisites_ready=true`,
   `rust_restore_execution_effects_packet_ready=true`,
   `same_effects_python_rollback_visibility_ready=true`, and
   `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true` can be
   visible as partial restore prerequisites only;
   media remains blocked below
   Python-owned runtime/storage stop-lines; cleanup authority and external
   storage sign-off remain missing. This is **not** storage/artifact ownership
   handoff, **not** route-owner manifest storage flip, **not** broad public
   `/api` cutover, and **not** Python retirement.
39f. `audit_backend_rust_observability_security_gate_truth.py` now makes the
   G007 observability/security gate truth executable across request-id
   propagation and unhandled-error persistence, runtime-state `storage_owner`
   shape, runtime expected/unexpected fallback-route counts, runtime queue-name visibility, safe
   auth config metadata, admin
   audit/error-log sidecars, provider public HTTPS-only custom
   `base_url` validation, and AES-256-GCM credential crypto parity before any
   route-family cutover readiness claim. It ties `RequestContextMiddleware`,
   `ErrorLog`, exact error-report create contracts, runtime-state ownership
   payload shape, runtime expected/unexpected fallback-route count visibility, runtime queue-name
   config visibility, safe JWT algorithm / TTL
   / bcrypt-cost metadata with secret fields absent, admin audit/error-log
   bounded hybrid routes, provider validation parity fixtures, and
   `rust/crates/auth/src/crypto.rs` to the Phase 6 row-level stop-lines. This is
   **not** production security sign-off, **not** auth route-family owner
   transfer, **not** full provider/model/prompt/settings cutover, **not**
   broad admin/runtime transfer beyond maintenance cleanup, **not** broad public `/api` cutover,
   and **not** Python retirement.
   Plain-text recap: not production security sign-off, not auth route-family
   owner transfer, not full provider/model/prompt/settings cutover, not
   broad admin/runtime transfer beyond maintenance cleanup, not broad public `/api` cutover,
   and not Python retirement.
39g. `audit_backend_rust_broad_api_readiness_gate_truth.py` now makes the
   G008 broad `/api` readiness gate truth executable without changing shipped
   gateway ownership. Phase 1-6 prerequisite gates are now machine-verifiable,
   all route-family rows still keep `cutover_ready=false`, every row carries
   rollback/audit/stop-line evidence, and broad public `/api` remains on
   `DEFAULT_API_UPSTREAM` while DEFAULT_API_UPSTREAM now defaults to Rust.
   This is public ingress only and readiness gate proof only: not
   route-family owner transfer, not storage/artifact ownership handoff, not
   runtime/scheduler handoff, not approval/review closure, not Phase 5
   decommission, and not Python retirement. It can also surface broad public API blocker current
   partial-progress context through `p0_p3_status_current_partial_progress`
   with `broad_api_readiness_current_partial_progress_ready=true`,
   `broad_api_readiness_gate_truth_ready=true`,
   `phase_f_broad_cutover_still_blocked=true`, and
   `leader_only_f3_cutover_still_blocked=true` while storage/artifact ownership
   handoff, runtime/scheduler handoff, approval/review closure, and Python
   retirement remain blocked.
40. `audit_backend_rust_public_route_family_matrix_truth.py` now makes the
   remaining public route-family migration matrix executable before any
   owner-transfer claim. The matrix keeps auth, exact error-report create, token usage public read/manual aggregate, user profile CRUD/default, and provider/model/prompt/settings route families as Rust-owned without mounted Python rollback targets, while calendar anniversary writes and calendar month/festival GET/OPTIONS reads are Rust-owned without mounted Python rollback targets; media metadata-list/upload/file-serving/delete, character memory-toggle writes, character list/detail GET/OPTIONS plus create/update/exact DELETE, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python admin rollback target; backup public-read GETs, exact export trigger/download, exact backup trigger, exact restore trigger, and exact import trigger remain rollback-scoped hybrid exceptions while sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target; media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, and non-maintenance admin runtime routes remain Python-owned outside their current hybrid exceptions while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker, while character list/detail GET/OPTIONS plus create/update/exact DELETE are now a rollback-scoped character CRUD hybrid exception and character create/update/exact DELETE are gateway-routed to Rust, conversation create/update/delete plus non-streaming branch-switch/message edit/delete/delete-from and chat-import routes are now rollback-scoped Rust gateway exceptions for GET/POST/OPTIONS list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS delete-from, and POST/OPTIONS chat-import while message send/regenerate SSE is gateway-routed to Rust-owned. Memory GET/OPTIONS reads plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are now gateway-routed to Rust for vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, best-effort structured-memory embedding side effects, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-config GET/PUT, memory rebuild control-plane, writeback status polling, writeback-progress SSE, health/audit/visibility support, memory record CRUD/search/AI-update, and vector clear via
   `rust/crates/api-shell/src/public_api/memory.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, and `nginx.conf`, while auto_fill_if_due broad orchestration and writeback finalize/result shaping outside exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, moments/diary scheduler/runtime ownership, remaining simple CRUD,
   while admin /api/v1/admin* is Rust-owned with no mounted Python admin rollback target and narrow maintenance cleanup runtime is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; scheduler ownership outside maintenance cleanup and non-maintenance runtime transfer remain explicit nonclaims. Media now has gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list, POST/OPTIONS /api/v1/media/upload multipart upload, and UUID GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete exceptions in
   `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`; Rust route-scoped user upload/delete writes file and MediaAsset rows while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api remain outside this slice. moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target while cron generation, TaskIQ worker execution, and moments AI-reply worker ownership remain Python-owned residuals; moments/diary now have direct Rust public HTTP route registration in `rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs`. Moments/diary now have direct Rust sidecar read route registration in
   `rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs` through matching nginx read-only exceptions plus moments like/comment write exceptions, and admin GET/PATCH/OPTIONS system-settings, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now rollback-scoped Rust gateway exceptions for
   system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment,
   audit-log list, and error-log stats/list/delete/cleanup-trigger/detail in `rust/crates/api-shell/src/public_api/admin.rs` and `rust/crates/api-shell/src/public_api/mod.rs`. Broad
   public `/api`, storage/artifact handoff, and Python retirement remain
   outside this slice.

39d. G004 media route-family anchor: media now has gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list, POST/OPTIONS /api/v1/media/upload multipart upload, and UUID GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete exceptions. Rust route-scoped user upload/delete writes file and MediaAsset rows while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api remain outside this slice. moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target while cron generation, TaskIQ worker execution, and moments AI-reply worker ownership remain Python-owned residuals; moments/diary now have direct Rust public HTTP route registration in `rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs`. The remaining public route-family migration matrix keeps auth, token usage public read/manual aggregate, and user profile CRUD/default route families as Rust-owned without mounted Python rollback targets, while exact error-report create, media metadata-list/upload/file-serving/delete, provider credential list/detail/create/delete/official-validation, prompt variables plus prompt template/block/scheme method-gated exceptions and render-preview POST/OPTIONS, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH, character memory-toggle writes, character list/detail GET/OPTIONS plus create/update/exact DELETE, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH, backup public-read GETs, exact export trigger/download, exact backup trigger, exact restore trigger, and exact import trigger remain rollback-scoped hybrid exceptions while provider/model/prompt/settings residual write routes, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, and non-maintenance admin runtime routes remain Python-owned outside their current hybrid exceptions while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker.

## Current Gate B.5 deploy split status

- `deploy-unit-restart-drill-20260331.md` now proves the split-runtime restart
  baseline and also records one executed local distinct-image rollback artifact
  for the auth-lane services.
- `published-release-image-audit-20260401.md` now proves recent release tags,
  workflow success, split-runtime publication compatibility, and per-unit
  manifest availability for the audited tags `v0.2.9` and `v0.2.11`.
- `audit_backend_rust_gate_b5_release_proof.py` now audits those Gate B.5
  release-proof docs together so summary/index layers cannot silently drift
  away from the repo-backed stop-line.
- Gate B.5 now has a truthful published release rollback pair plus a recorded
  auth-lane published-image rollback artifact for `blackbox-api`,
  `blackbox-rust-api`, and `blackbox-gateway`; this closes the Gate B.5
  deploy-split rollback / release proof lane without upgrading broader route
  ownership claims.
- That published release pair is still **auth-lane only**. Phase E artifact workers now have their own truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13` publish `blackbox-rust-export-worker` and `blackbox-rust-backup-worker`, the per-unit Docker manifests are inspectable, and the corresponding published-tag restart drill records image-tag rollback proof for those artifact-worker services. That closure is still narrower than shipped-path write handoff and does not satisfy Python stop-writing proof, real-handoff rollback discoverability, or external storage sign-off.
- This Gate B.5 release-proof audit is **not** a published-tag rollback
  rehearsal, **not** broad public `/api` cutover, and **not** Python
  retirement.

## Recorded rollback drill evidence

- `memory-writeback-rollback-drill-20260328.md` records one live
  gateway-only flip → probe → rollback rehearsal for the narrow
  `memory_writeback` candidate-write lane.
- `chat-message-stream-rollback-drill-20260328.md` records one live
  gateway-only rollback → restore rehearsal for the narrow
  `chat_message_stream` candidate-write lane.
- `token-usage-rollback-drill-20260328.md` records one live gateway-only
  flip → rollback → restore rehearsal for the narrow `token_usage_ledger`
  candidate-write lane.
- The chat drill proves the current `CHAT_API_UPSTREAM` switch can be moved
  between Rust and Python without rebuilding `blackbox-api` or
  `blackbox-rust-api`, and that both sides now persist the same narrow
  assistant-message start/content/finalize internals.
- That drill proves the current `MEMORY_WRITEBACK_API_UPSTREAM` switch can be
  flipped and rolled back without rebuilding `blackbox-api` or
  `blackbox-rust-api`, and that the narrow Python rollback targets are now
  real for `store`, `progress`, `embed`, `execute`, and `compress`.
- The token drill proves the current `TOKEN_USAGE_API_UPSTREAM` switch can be
  moved between Rust and Python without rebuilding `blackbox-api` or
  `blackbox-rust-api`, and that both sides now perform real
  `token_usage_ledger` writes for the narrow candidate lane.
- It does **not** prove broad public `/api` cutover, storage/artifact owner
  handoff, approved route-owner artifact status, public SSE route ownership,
  or Phase 5 Python retirement.

## Latest Phase 3 candidate-write status

- Rust candidate-write now owns these memory writeback primitives:
  - `prepare`
  - `embed`
  - `compress`
  - `text-generate` primitive for writeback-adjacent paths
  - vector `store`
  - progress snapshot / pubsub writes
- The obsolete transitional endpoint
  `/_internal/candidate-write/memory-writeback-chunks`
  has been removed. The candidate-write bridge now uses `prepare` as the only
  chunk-planning entrypoint.
- Current ownership is still hybrid:
  - chat calls Rust for memory writeback enqueue
  - public `/_internal/candidate-write/*` ingress is rejected by the gateway;
    private Python-to-Rust calls use the configured service upstream and the
    required `BLACKBOX_INTERNAL_SERVICE_TOKEN`; the Python FastAPI app no
    longer mounts `internal_candidate_write.router`
  - Rust enqueue now writes to a dedicated memory-writeback queue instead of
    the default Python TaskIQ queue
  - Rust memory-writeback worker now owns dequeue + unified execute for the
    writeback consumer core
  - Rust now closes terminal skipped/error writeback statuses directly at the
    worker boundary
  - Python follow-up task now owns only `auto_filling` + final result shaping
    for statuses that still need table-fill semantics after Rust execute
    completes
  - Python writeback consumer now calls Rust for writeback embedding when
    `RUST_RUNTIME_MODE=candidate_write`
  - Python writeback consumer now calls Rust memory-writeback compression
    primitive when `RUST_RUNTIME_MODE=candidate_write`
  - Python compression helper now calls Rust text-generate when
    `RUST_RUNTIME_MODE=candidate_write`
  - Python table-fill / auto-fill generate path now calls Rust text-generate
    when `RUST_RUNTIME_MODE=candidate_write`, and Rust text-generate owns the
    candidate-mode `table_fill` token-usage ledger write so Python no longer
    performs a duplicate candidate-path `safe_record_usage(...)` write
  - Python table-fill apply now has a candidate-write-only bridge to the Rust
    internal table-fill apply primitive and rejects malformed Rust apply
    results instead of silently reporting success; the default/non-candidate
    apply loop remains Python-owned. Vectorized `characters` / `tasks` /
    `events` can call the Rust embedding primitive in candidate mode only when
    source-message metadata provides conversation attribution; unattributed rows
    still fall back to Python.
- Within the currently approved **Phase 3 allowed domains**, Rust now covers:
  1. chat write-producing stream path
  2. token usage ledger write path
  3. memory writeback producer / narrow consumer primitives
- What still remains explicitly Python-owned is now mostly **outside this
  approved Phase 3 narrow scope**:
  - table-fill application / auto-fill orchestration; `memory_table_fill_apply_plan.rs`
    now records typed-field extraction, chat-summary metadata merge, source-message
    union, per-instruction mutation/audit action planning, and Python
    vectorized-table embedding text builder parity as prep-only Rust
    contracts; `memory_table_fill_response_parser.rs` adds a prep-only legacy
    JSON / CoAT `<tableEdit>` parser and apply-request assembler, now exposed
    through internal `/_internal/candidate-write/memory-table-fill-parse` and
    called by Python's candidate-write table-fill generate path;
    `memory_table_fill_apply_runtime.rs` adds a repository-neutral
    insert/update/delete/audit/rollback service foundation and
    `memory_table_fill_sql_repository.rs` adds SQLx mutation/audit
    repository coverage, `candidate_write.rs`/`app.rs` add an internal gated
    table-fill apply primitive, and Python candidate-write apply can call it
    beneath the still-Python-owned default production runtime;
    `memory_table_fill_embedding_runtime.rs` now adds a repository-neutral
    provider/dim-lock/token-ledger/embedding-column side-effect contract for
    vectorized table-fill rows, and `candidate_write.rs` / `app.rs` expose it
    through an internal candidate-write primitive. Python candidate apply invokes
    that primitive after Rust apply when conversation attribution exists, using
    write-side `typed_fields` returned by Rust apply; unattributed vectorized
    rows still fall back to Python. Python memory rebuild table-fill batches now
    forward source-message ids only for single-conversation windows, allowing the
    same attributed Rust apply + embedding bridge to run in candidate mode while
    mixed windows stay on Python. `memory_table_fill_batch_plan.rs` now mirrors
    Python `_build_table_fill_batches(...)` cadence behind the internal
    candidate-write batch-plan route, and Python validates that Rust plan
    against its local fallback before using it. Rust apply runtime failure
    results now keep failed instruction `record_id` empty to match Python's
    partial-failure shape. `memory_table_fill_finalize_plan.rs`
    records token/finalize parity, `candidate_write.rs` / `app.rs` expose it as
    an internal finalize-plan primitive, and Python finalize can use that plan
    after Python-owned auto-fill runs without transferring follow-up ownership,
    while `memory_rebuild_queue_partition_plan.rs`
    records the future table_fill/all
    queue partition, old-emitter shutdown, no-dual-consumer, and rollback-target
    evidence shape without changing producers or consumers
    and without claiming production table_fill/all runtime ownership
  - broader job runtime / scheduler ownership
- Therefore the current state is:
  - the approved narrow Phase 3 candidate-write slice is materially implemented
  - but this is still **not** a full backend-Rust completion, nor a full job
    runtime cutover

## Current auth route-family status

`/api/v1/auth/*` is Rust-owned with no Python auth rollback target. `backend/app/main.py` no longer mounts `auth.router`; this is not broad public `/api` cutover, not non-auth Python router retirement, not storage/artifact handoff, not runtime/scheduler handoff, not approval/review closure, and not Python retirement.


- `nginx.conf` now routes `/api/v1/auth/*` via the more specific auth location
  block to `AUTH_API_UPSTREAM`.
- `docker-entrypoint.sh` defaults `AUTH_API_UPSTREAM` to the Rust API, so auth
  is currently a Rust-owned route-family with no Python auth rollback target.
- `backend/app/main.py` no longer mounts `auth.router`; `backend/app/routers/auth.py`
  remains only as a compatibility/reference source and is not a mounted
  production or rollback route target.
- `public-auth-gateway-verification.md` records the operator/manual checklist,
  while `backend/tests/integration/test_rust_public_auth_contract.py` and
  `e2e/tests/auth-gateway.spec.ts` provide opt-in automated coverage.
- `audit_backend_rust_auth_hybrid_truth.py` remains the compatibility-named
  repo-backed auth route-family truth audit, but its current semantics are
  Rust-owned auth with no Python auth rollback target across gateway wiring,
  owner manifest, operator checklist, rollback runbook, and accepted
  compatibility gate notes.
- The historical auth owner-boundary PRD/test-spec now remain superseded
  snapshots only; they must not be used to revert current auth truth back to
  Python-only.
- `audit_backend_rust_auth_review_evidence.py` records the reviewer-facing auth
  packet/blocker audit tying `route-owner-approval-packet-20260328.md` and
  `phase5-decommission-blockers-20260329.md` back to executable repo truth.
- `audit_backend_rust_auth_retirement_blocker_truth.py` remains the
  compatibility-named auth-retirement audit; it now verifies that the old
  auth-specific Python rollback blocker has been retired while broad public
  `/api`, non-auth Python routers, storage/artifact handoff,
  runtime/scheduler handoff, approval/review closure, and Python retirement
  remain explicit nonclaims.
- `audit_backend_rust_phase_a_signoff_scaffolds.py` records the remaining
  Phase A sign-off scaffold audit tying
  `route-owner-approval-packet-20260328.md`,
  `first-live-shadow-sample-set-packet-20260328.md`,
  `job-semantics-adr-template.md`, and
  `storage-migration-adr-template.md` back to executable repo truth, including
  the storage sign-off row’s live cleanup evidence bundle, its current
  `blackbox-rust-drill` tmp compose-stack scope, same-stack degraded-at-probe
  truth plus the later repaired live boot/repair context, the fresh
  healthy-at-probe refresh, the current Python-vs-Rust storage visibility
  split, and cleaner-handoff pending action.
- `audit_backend_rust_storage_artifact_blocker_truth.py` records the top-level
  Phase 5 storage/artifact blocker audit tying
  `phase5-decommission-blockers-20260329.md` back to the executable
  compatibility, cleanup-authority, media/image, export/restore, and
  approval-readiness stop lines, including the same-stack repaired cleanup
  live boot/repair operational context without turning it into handoff proof;
  the fresh healthy-at-probe refresh now sits alongside that same-stack
  repaired context as additional operational context only. That same blocker
  chain now also keeps `audit_backend_rust_batch_a_live_candidate_selection.py`
  plus `audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`
  nested as export-first candidate-selection and missing-primitives truth only,
  not live writer or handoff proof. It now also keeps
  `audit_backend_rust_batch_a_backup_writer_feasibility.py` as the backup
  public/manual/cron producer-transfer truth only: public `POST /api/v1/data/backup`
  exact-match trigger can land on Rust, `JobType.BACKUP` is present,
  `backup_artifact` candidate domain plus internal backup start/execute
  queue/worker plumbing beneath `/_internal/candidate-write/backup/start` are
  landed, repo-local Rust-produced backup archive/list parity exists through
  the shared Rust archive writer, and the remaining stop-line is live
  shipped-worker handoff proof plus storage/artifact proof rather than absence
  of a public trigger. It also keeps
  `audit_backend_rust_phase_e_batch_b_prep_truth.py` as the Batch B
  restore/upload Python-owner stop-line, not runtime or storage handoff proof.
  The same blocker chain can surface the current handoff-matrix restore partial
  prerequisite rows as
  `restore_artifact_partial_prerequisites_ready=true`,
  `rust_restore_execution_effects_packet_ready=true`,
  `same_effects_python_rollback_visibility_ready=true`, and
  `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`; these
  remain partial restore prerequisites only, not storage/artifact handoff or
  Phase 5 blocker closure. The same top-level blocker audit now also binds
  `storage_artifact_handoff_current_summary_probe.rs`: the storage artifact
  handoff current summary probe records blocked-current compact JSON only, not
  storage/artifact handoff, route-owner manifest storage flip, external storage
  sign-off, broad `/api` cutover, or Python retirement.
- This is the first Rust-owned public route-family in the repo with its Python
  rollback target retired; it is **not** broad public `/api` cutover, **not**
  non-auth Python router retirement, and **not** Python retirement.
- Treat the auth retirement evidence as route-family-specific confidence only,
  not as approval for broader route-owner expansion or broad public `/api`
  cutover.
- The auth route-family truth audit is **not** broad public `/api` cutover,
  **not** non-auth Python router retirement, **not** storage/artifact handoff,
  **not** runtime/scheduler handoff, **not** approval/review closure, **not**
  Phase 5 decommission, and **not** Python retirement.
- The auth-retirement blocker truth audit now records that the old auth-specific
  blocker is retired; it is **not** broad public `/api` cutover, **not**
  non-auth Python router retirement, **not** storage/artifact handoff, **not**
  runtime/scheduler handoff, **not** approval/review closure, **not** Phase 5
  decommission, and **not** Python retirement.
- The Python-retirement blocker truth audit is **not** broad public `/api` ingress cutover proof,
  **not** public Python router rollback restoration, **not** full
  runtime/scheduler handoff,
  **not** storage/artifact ownership handoff, **not** approval/review
  closure, **not** Phase 5 decommission, and **not** completed Python
  retirement.
- The reviewer-facing auth packet/blocker audit is **not** broad public `/api`
  cutover, **not** non-auth Python router retirement, **not** storage/artifact
  handoff, **not** runtime/scheduler handoff, **not** approval/review closure,
  and **not** Python retirement.
- The reviewer-facing auth packet/blocker audit also remains **not** live
  approver sign-off and **not** Phase 5 decommission.
- The Phase A sign-off scaffold audit is **not** external approver sign-off,
  **not** live shadow enablement, **not** broad public `/api` cutover, and
  **not** Python retirement.
- The backup shadow owner-boundary truth audit is **not** storage/artifact
  ownership handoff, **not** backup/export/restore runtime ownership handoff,
  **not** Phase 5 decommission, and **not** Python retirement.
- The narrow backup public-read/download/status GET family is **not**
  restore/import runtime closeout, **not** scheduler/runtime handoff, **not**
  storage/artifact ownership transfer, **not** broad public `/api` completion,
  **not** Phase 5 decommission, and **not** Python retirement.
- This audit records `/api/v1/memory` public route-family retirement with no mounted
  Python memory rollback target, but is **not** auto_fill_if_due orchestration,
  **not** table_fill/all worker runtime handoff, **not** writeback finalize/result
  shaping transfer, **not** storage/artifact ownership handoff, and **not**
  Python retirement.
- The storage compatibility truth audit is **not** storage/artifact ownership
  handoff, **not** cleanup-handoff proof, **not** external storage sign-off,
  **not** route-owner manifest storage flip, **not** broad public `/api`
  cutover, **not** Phase 5 decommission, and **not** Python retirement.
- The cleanup-authority truth audit is **not** storage/artifact ownership
  handoff, **not** cleanup-handoff / old-cleaner-disablement proof completion,
  **not** broad public `/api` cutover, **not** Phase 5 decommission, and
  **not** Python retirement.
- Rust cleanup retention execute prep now reports exact retained, removed, and
  skipped artifact candidate lists plus skip reasons for scoped backup/export,
  restore-stage, and generated-image cleanup evidence. Its cleanup summary now
  also carries per-cleanup executable safety observations for duplicate removed
  paths and explicit orphan-metadata non-claim status, and the Python client
  rejects malformed, missing, or overclaiming safety shapes before downstream
  evidence can be trusted. This is still candidate_write-gated Phase 3 prep
  only: it does **not** prove DB metadata orphan absence, disable Python
  cleanup, prove old-cleaner disablement, complete cleanup handoff, transfer
  storage/artifact ownership, broaden `/api`, or retire Python.
- The cleanup-handoff feasibility truth audit is **not** cleanup-handoff /
  old-cleaner-disablement proof completion, **not** storage/artifact ownership
  handoff, **not** broad `/api` cutover, **not** Phase 5 decommission, and
  **not** Python retirement.
- The cleanup-handoff missing-primitives audit is **not** cleanup-handoff /
  old-cleaner-disablement proof completion, **not** a live Rust cleanup owner
  switch, **not** storage/artifact ownership handoff, **not** Phase 5
  decommission, and **not** Python retirement.
- The cleanup-authority live field evidence plus its same-stack repaired live
  boot/repair follow-up plus the fresh healthy-at-probe refresh are **not**
  cleanup-handoff / old-cleaner-disablement proof completion, **not**
  storage/artifact ownership handoff, **not** external approver sign-off,
  **not** broad public `/api` cutover, **not** Phase 5 decommission, and
  **not** Python retirement.

## Current backup public-read route-family status

- `nginx.conf` now routes `GET /api/v1/data/backups`,
  `GET /api/v1/data/exports`, `GET /api/v1/data/export/{job_id}/download`,
  and `GET /api/v1/data/jobs/{job_id}` via Rust-oriented backup/read upstreams.
- `docker-entrypoint.sh` defaults `BACKUP_READ_API_UPSTREAM` to the Rust API,
  so this public-read/download/status GET route family is currently Rust-owned at the gateway without a mounted Python GET rollback target.
- `backend/app/routers/backup.py` keeps POST `/backup`, `/export`, `/restore`,
  compatibility plus `/import` rollback only; the public-read/download/status GET handlers
  are not mounted, and exact `/import` now has its own Rust trigger row, so POST backup/export/restore/import outside exact trigger exceptions, restore/import runtime
  closeout, scheduler/runtime, storage/artifact handoff, broad `/api`, and Python
  retirement remain outside this row.
- `public-backup-read-gateway-verification.md` records the operator/manual
  checklist, while `backend/tests/integration/test_rust_public_backup_read_contract.py`
  provides opt-in automated coverage.
- `audit_backend_rust_backup_public_read_hybrid_truth.py` records the repo-backed
  narrow backup public-read route-family truth across gateway wiring, owner
  manifest, operator checklist, rollback runbook, and opt-in smoke coverage.
- `audit_backend_rust_backup_public_read_review_evidence.py` records the
  reviewer-facing backup public-read packet/blocker/README/verification audit
  tying that same narrow GET-family hybrid back to executable repo truth.
- `backup-public-read-live-rollback-drill-20260406.md` records a real
  gateway-only rollback to Python and restore to Rust for this same GET-family
  hybrid, with route-family-specific live rollback confidence only.
- that recorded rollback drill stays scoped to the dedicated
  `blackbox-backup-read-rollback-drill` artifact-local compose stack using
  `compose-effective-baseline.env` / `compose-effective-rollback.env`, distinct
  from the current `blackbox-rust-drill` tmp cleanup probe.
- `audit_backend_rust_backup_public_read_live_rollback.py` keeps that recorded
  gateway-only rollback/restore evidence synchronized across the route-owner
  packet, blocker matrix, operator checklist, README, and verification map.
- This is a narrow public-read/download/status GET route-family retirement only; it is **not**
  POST backup/export/restore/import ownership outside exact trigger exceptions, **not** restore/import runtime
  closeout, **not** scheduler/runtime handoff, **not**
  file-serving/storage/artifact ownership transfer beyond the GET download route,
  **not** broad public `/api` cutover, **not** Phase 5 decommission, and
  **not** Python retirement.
- Treat the backup public-read hybrid evidence as route-family-specific
  confidence only, not as approval for broader public `/api` cutover, backup
  runtime handoff, or Python retirement.
- The backup public-read/download/status GET truth audit is **not** broad public `/api`
  cutover, **not** POST backup/export/restore/import ownership outside exact trigger exceptions, **not**
  restore/import runtime closeout, **not** scheduler/runtime handoff, **not**
  storage/artifact ownership handoff, **not** Phase 5 decommission, and **not**
  Python retirement.
- The backup public-read live rollback drill is **not** broad public `/api`
  cutover, **not** backup/export/restore/import write ownership handoff outside exact trigger exceptions, **not**
  storage/artifact ownership handoff, **not** restore/import runtime closeout,
  **not** Phase 5 decommission, and **not** Python retirement.
- The reviewer-facing backup public-read evidence audit is **not** broad public
  `/api` cutover, **not** backup/export/restore/import write ownership handoff outside exact trigger exceptions,
  **not** restore/import runtime closeout, **not** storage/artifact ownership
  handoff, **not** Phase 5 decommission, and **not** Python retirement.
- The media/image owner-boundary truth audit is **not** image job runtime
  ownership handoff, **not** generated-image `MediaAsset` / `MessageMedia` ownership handoff, even though candidate_write can exercise the Rust generated-image MessageMedia-link prep helper,
  **not** media auto-tag/Vision side-effect ownership,
  **not** broad storage/artifact ownership handoff, **not** `MessageMedia`
  ownership, **not** generated-image storage ownership transfer, **not**
  route-family-complete public media cutover for generated-image/runtime paths, **not** Phase 5 decommission, and
  **not** Python retirement.
- The export/restore owner-boundary truth audit is **not**
  backup/export/restore runtime ownership handoff, **not** archive/storage
  ownership handoff, **not** restore/import status closeout handoff, **not**
  broad public `/api/v1/data` cutover, **not** Phase 5 decommission, and
  **not** Python retirement.
- The backup/restore vector-rebuild follow-up truth audit is **not**
  backup/export/restore runtime ownership handoff, **not** archive/storage
  ownership handoff, **not** restore/import status closeout handoff, **not**
  public `/api/v1/data` cutover, **not** storage/artifact rollback handoff,
  **not** Phase 5 decommission, and **not** Python retirement.
- The backup public-helper truth audit is **not** public `/api/v1/data`
  write-route ownership handoff, **not** export file-serving or
  archive/storage ownership handoff, **not** restore/import executor
  handoff, **not** Phase 5 decommission, and **not** Python retirement.
- The Phase E Batch B restore/upload prep truth audit is **not** restore
  runtime ownership handoff, **not** restore/import status closeout handoff,
  **not** upload/media runtime or storage ownership handoff, **not**
  route-family-complete public-route-wired `MediaAsset` ownership, **not** `MessageMedia` ownership, **not** generated-image storage ownership transfer, **not** Rust-side stage-and-swap
  parity, **not** public `/api/v1/data` or `/api/v1/media` cutover, **not**
  Phase 5 decommission, and **not** Python retirement.
- The backup public-helper truth audit is **not** backup/export/restore write
  ownership handoff.
- Rust now serves the narrow backup public-read GET family through the gateway
  while the helper materializers keep POST/download error and success semantics
  grounded without implying write/runtime/file-serving/storage handoff.
- The backup creation / cron owner-boundary truth audit is **not** backup
  runtime migration to Rust, **not** backup artifact ownership handoff,
  **not** scheduler owner transfer, **not** Phase 5 decommission, and **not**
  Python retirement.
- The moments/diary cron owner-boundary truth audit is **not** moments cron
  runtime migration to Rust, **not** diary cron runtime migration to Rust,
  **not** scheduler owner transfer, **not** auto-post or auto-generation
  handoff, **not** moments/diary Python worker shutdown proof, **not** Phase 5
  decommission, and **not** Python retirement.
- The table-fill / auto-fill orchestration owner-boundary truth audit is
  **not** broad Rust table-fill application migration outside the Rust
  memory-writeback due-case finalize path, **not** broad Rust auto_fill_if_due
  orchestration migration, **not** public auto-fill orchestration route
  cutover, **not** scheduler, schema, or storage owner handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- The runtime/scheduler blocker truth audit is **not** full runtime/scheduler
  handoff, **not** backup runtime migration to Rust, **not** moments/diary cron runtime
  migration to Rust, **not** Rust table-fill / auto-fill orchestration
  migration, **not** direct live broker/scheduler/worker ownership proof,
  **not** Phase 5 decommission, and **not** Python retirement.
- The long-tail CRUD owner-boundary truth audit records Rust-owned public route-family retirement for characters, calendar, stickers, user-profiles, provider/model/prompt/settings, and exact error-report create with no mounted Python rollback targets, but it is **not** generated-image/media Vision or broad storage/artifact ownership handoff, **not** cron/TaskIQ diary or moments runtime handoff, **not** auto_fill_if_due/table_fill-all/writeback finalize ownership transfer, **not** approval/review closure, **not** Phase 5 decommission, and **not** Python retirement.
- The admin owner-boundary truth audit is **not** broad Rust admin write/runtime cutover,
  **not** broad Rust admin runtime transfer beyond maintenance cleanup, Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target, **not** error-log cleanup
  emitter shutdown proof, **not** admin/auth boundary merge,
  **not** broader remaining-domain migration claim, **not** Phase 5
  decommission, and **not** Python retirement.
- The provider credentials / validation owner-boundary truth audit is **not**
  provider credential CRUD/official-validation exception into full provider runtime migration,
  **not** Rust provider runtime migration, **not** provider/auth boundary merge,
  **not** broader remaining-domain migration claim, **not** Phase 5 decommission,
  and **not** Python retirement.
- The storage approval-readiness truth audit is **not** storage/artifact
  ownership handoff, **not** external approver sign-off, **not**
  cleanup-handoff / old-cleaner-disablement proof completion, **not** broad
  `/api` cutover, **not** Phase 5 decommission, and **not** Python retirement.
- The storage/artifact blocker truth audit is **not** storage/artifact
  ownership handoff, **not** cleanup-handoff / old-cleaner-disablement proof
  completion, **not** media/image runtime or storage ownership handoff, **not**
  backup/export/restore runtime or archive/storage ownership handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- The export-first live writer feasibility audit is **not** published/shipped
  release-path artifact-worker proof, **not** public Rust export route ownership handoff, **not** Python stop-writing proof, **not** a live owner flip,
  **not** full storage/artifact handoff, **not** rollback discoverability
  after a real handoff, **not** storage/artifact ownership handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- `audit_backend_rust_batch_a_live_candidate_selection.py` plus
  `audit_backend_rust_batch_a_export_first_live_writer_feasibility.py` keep
  export-first candidate-selection and missing-primitives truth only, not public owner-flip or handoff proof.
- The Batch A backup-writer feasibility audit is **not** backup runtime
  migration to Rust, **not** storage/artifact ownership handoff, and **not**
  Python retirement.
- The Phase E Batch B restore/upload prep truth audit is **not** restore
  runtime ownership handoff, **not** restore/import status closeout handoff,
  **not** upload/media runtime or storage ownership handoff, **not**
  route-family-complete public-route-wired `MediaAsset` ownership, **not** `MessageMedia` ownership, **not** generated-image storage ownership transfer, **not** Rust-side stage-and-swap
  parity, **not** Phase 5 decommission, and **not** Python retirement.
- The narrow rollback/switch truth audit is **not** broad public `/api`
  cutover, **not** approved route-owner sign-off, **not** storage/artifact
  ownership handoff, **not** Phase 5 decommission, and **not** Python
  retirement.
- The dry-run readiness truth audit is **not** an approved route-owner cutover
  artifact, **not** route-owner / storage sign-off row closure, **not** a
  recorded rollback drill, **not** storage/artifact ownership handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- The shadow review truth audit is **not** live shadow enablement, **not**
  external approver review completion, **not** broad public `/api` cutover,
  **not** storage/artifact ownership handoff, **not** Phase 5 decommission,
  and **not** Python retirement.
- The deploy-unit restartability truth audit is **not** a published-tag
  rollback rehearsal, **not** broad public `/api` cutover, **not**
  storage/artifact ownership handoff, **not** Phase 5 decommission, and
  **not** Python retirement.
- The route-owner artifact readiness truth audit is **not** approved
  route-owner / rollback-owner sign-off, **not** route-owner / storage
  sign-off row closure, **not** broad public `/api` cutover, **not**
  storage/artifact ownership handoff, **not** Phase 5 decommission, and
  **not** Python retirement.
- The approval/review blocker truth audit is **not** external approver
  sign-off, **not** route-owner / storage sign-off row closure, **not**
  external shadow review completion, **not** live shadow enablement, **not**
  broad public `/api` cutover, **not** storage/artifact ownership handoff,
  **not** Phase 5 decommission, and **not** Python retirement.
- The Phase 3 execution-plan truth audit is **not** an approved Phase 3
  cutover design review, **not** route-owner / storage sign-off row closure,
  **not** broad public `/api` cutover, **not** approved route-owner /
  rollback-owner sign-off, **not** storage/artifact ownership handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- The remaining-flow plan truth audit is **not** completed Phase A
  approval/review closeout, **not** completed Phase B auth/session hybrid
  closeout, **not** Gate B.5 remaining rollback/release-proof closure, **not**
  broad public `/api` cutover, **not** storage/artifact ownership handoff,
  and **not** Python retirement.
- The Phase E/G gap truth audit is **not** storage/artifact ownership handoff,
  **not** old-cleaner disablement proof completion, **not** broad public `/api`
  cutover, **not** Phase 5 decommission, and **not** Python retirement.
- The Phase E / Batch A plan truth audit is **not** storage/artifact ownership
  handoff, **not** cleanup-handoff completion, **not** broad public `/api`
  cutover, **not** Phase 5 decommission, and **not** Python retirement.
- The Batch A backup-writer feasibility audit is **not** backup runtime migration to Rust,
  **not** backup artifact ownership handoff, **not** scheduler owner transfer,
  **not** Python stop-writing proof, **not** rollback discoverability after a
  real handoff, **not** Phase 5 decommission, and **not** Python retirement.
- The prompt/model/provider internal-helper truth audit is **not** public
  provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models`
  full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership transfer,
  **not** route-owner / storage sign-off row closure, **not** broad public `/api`
  cutover, **not** storage/artifact ownership handoff, and **not** Python retirement.
- The provider/model/prompt F-B contract truth audit is **not** public
  provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts` route-family cutover beyond variables/template/block/scheme method-gated exceptions, render-preview POST/OPTIONS, plus default scaffolding side effects, **not** public
  `/api/v1/prompt-schemes` route-family cutover beyond method-gated list/create/detail/update/delete and bound-character exceptions plus default scheme scaffolding side effects, **not** public `/api/v1/model-presets` or
  `/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership
  transfer, **not** broad public `/api` cutover, **not** storage/artifact
  ownership handoff, and **not** Python retirement.
- The character/conversation F-C contract truth audit is **not** public
  `/api/v1/characters` cutover beyond the rollback-scoped CRUD exception, **not** manual downstream delete ownership beyond DB-level cascade inventory, and **not** memory-write ownership transfer beyond memory toggles. It now records the Rust-owned `/api/v1/conversations` plus chat-import route-family with no mounted Python conversation/chat-import rollback target, but remains **not** broad public `/api` cutover, **not** storage/artifact ownership
  handoff, **not** scheduler/runtime handoff, **not** table_fill/all or writeback runtime ownership, **not** approval/review closure, and **not** Python retirement.
- public `/api/v1/characters` create/update/exact DELETE now routes to Rust through rollback-scoped POST/PATCH/DELETE exceptions; public `/api/v1/conversations` create/update/delete, messages read/send, branch read/switch, message edit/delete/delete-from, message regenerate, and chat-import are gateway-routed Rust-owned route-family handlers through exact/regex `RUST_API_UPSTREAM` exceptions with no mounted Python conversation/chat-import rollback target; message send/regenerate SSE is gateway-routed to Rust-owned handlers
- G019 keeps the F-C character/conversation/message-history contract truth executable: character memory-toggle write hybrid exception plus gateway-routed Rust GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions are indexed, gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import exceptions are indexed; the exact route list also appears as gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import exceptions for audit matching, and branch-switch/message edit/delete/delete-from are gateway-routed to Rust; branch-switch/message edit/delete/delete-from plus message send/regenerate SSE are gateway-routed to Rust while chat import is Rust-owned for parser/merge parity. Broad public `/api`, storage/artifact handoff, and Python retirement remain outside this slice.
- G019 precise audit anchor: gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import exceptions; conversation/chat-import is a Rust-owned route-family with no mounted Python rollback target; message send/regenerate SSE is gateway-routed to Rust-owned handlers.
- G019 audit anchor: gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import exceptions.
- The memory route-family contract truth audit records `/api/v1/memory` public
  route-family retirement with no mounted Python memory rollback target, but remains
  **not** auto_fill_if_due broad orchestration, scheduler/storage handoff, broad /api, or Python retirement; Rust now owns memory rebuild table_fill/all default worker
  runtime, writeback finalize/result shaping, or scheduler/worker handoff
  migration, **not** writeback finalize/result shaping follow-up transfer,
  **not** scheduler ownership transfer, **not** broad public `/api` cutover,
  **not** storage/artifact ownership handoff, and **not** Python retirement.
- The P0-P3 repo-side status truth audit is **not** completed Phase A external
  sign-off, **not** completed Phase B auth retirement, **not** Gate B.5
  published-tag rollback closure, **not** broad public `/api` completion
  beyond ingress default, **not** storage/artifact ownership handoff, **not**
  Phase 5 decommission, and **not** Python retirement.
- The DB/migration ownership truth audit is **not** Rust schema migration ownership transfer, **not** broad public `/api` cutover, **not** new route-family production write ownership, **not** runtime/scheduler handoff, **not** storage/artifact ownership handoff, and **not** Python retirement; SQLx compile alone is not schema ownership.
