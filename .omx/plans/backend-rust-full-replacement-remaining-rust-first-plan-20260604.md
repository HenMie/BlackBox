# Backend Rust Full Replacement — Remaining Rust-First Execution Plan

Status: current execution plan, refreshed on 2026-06-07 from live repository evidence and optimized for parallel development.
Supersedes for execution: `.omx/plans/ralplan-backend-rust-full-replacement-execution-plan-20260521.md`.
Scope: `/Users/chouann/Documents/code/BlackBox` on branch `spike/backend-rust-planning`.
Current HEAD observed during this refresh: `6aff7755 feat(backend-rust): shape moments diary reliable queue messages`.
Dirty-worktree precondition observed before this plan edit: `backend/uv.lock` plus an unfinished moments/diary reliable-queue scheduler-preview slice in `rust/crates/api-shell/src/candidate_write.rs`, two runtime/moments audit scripts, and two backend-rust docs. Treat that slice as single-owner until it is either finished, verified, and committed, or explicitly unwound by its owner.

## 1. Reset Summary

The old plan remains valid as a historical RALPLAN/ADR, but its Phase 0/current-evidence work is no longer the active backlog. The remaining work now has one governing direction:

> Build the production backend in Rust, move owners to Rust with explicit evidence, and let Python progressively leave production. Do not add new Python production logic.

### Hard implementation policy

Allowed:

- Rust implementation under `rust/`.
- Existing Python tests, existing Python audit assertions, fixtures, and retirement/exit guards when they are the smallest way to prove or prevent production Python usage.
- Documentation and evidence updates that preserve current owner truth.

Disallowed unless explicitly re-approved:

- New Python production code in `backend/app/routers`, `backend/app/services`, TaskIQ workers, scheduler surfaces, or Python control-plane adapters.
- New Python materializers as the main implementation strategy.
- Treating broad public `/api` Rust-default ingress as Phase 5 decommission,
  storage/runtime handoff, or Python retirement before the remaining
  storage/approval/rollback gates close.
- Claiming helper parity, candidate-write prep, guard routes, or direct sidecar route registration as owner transfer.

### Completed/current-evidence blocks removed from the active backlog

These are no longer standalone work items. They remain evidence/guard context only; none equals full Rust replacement.

| Evidence | Current interpretation |
| --- | --- |
| `c873a823` media residual Rust guard/file-serving capability | Rust can express media residual ownership boundary and file-serving capability below nginx/owner handoff; not upload/delete/file-serving owner transfer. |
| `eaecd338` sticker auto-tag guard | Rust exposes structured auto-tag Python-owner guard; not Vision runtime transfer. |
| `daebdeb3`, `1b590462` character/conversation current boundaries | Current boundaries are bound; create/update/chat/SSE residual ownership still needs Rust implementation. |
| `321be202`, `60c11c4d`, `628837cb`, `52d6d043`, `8c8b19d8`, `e8efe44b`, `f69151cd`, `76f54c7f`, `2a389747`, `0110b8e6`, `40f9c2e0` | Route-owner/current-evidence hardening and narrow public exceptions are represented; they should not be reimplemented as Python materializer work. |
| Existing `scripts/audit_backend_rust_*` truth audits | Existing verification surface; update narrowly only when current Rust truth changes and the script is acting as an assertion. |
| `59e1df07` through `6aff7755` current-branch Rust commits | Public route-family truth, media upload/delete prep, reliable queue lease/dead-letter/deadline primitives, artifact worker lease visibility, cleanup/rollback prep, and moments/diary worker/reliable-queue message contracts have progressed. They are still prep/truth-layer or narrow sidecar capability unless the specific owner-transfer gate says otherwise. |

## 2. Live Evidence Snapshot — 2026-06-07

Commands run during this refresh:

```bash
python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-phase5-20260607
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-runtime-scheduler-20260607
python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-storage-artifact-20260607
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-public-route-family-20260607
python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-python-retirement-20260607
python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/plan-concurrency-moments-diary-cron-20260607
```

Current blockers:

| Area | Evidence | Required interpretation |
| --- | --- | --- |
| Phase 5 completion | Current Phase 5 readiness audits report `phase5_completion_truth_ready=true`, `broad_public_api_cutover_ready=true`, `remaining_python_router_retirement_ready=true`, `runtime_scheduler_handoff_ready=true`, `rust_only_production_verification_ready=true`, while `storage_artifact_handoff_ready=false`, `approval_review_closure_ready=false`, and `python_retirement_ready=false`. | The repo can truthfully answer "not complete"; Rust-only completion is still blocked by storage/artifact handoff, approval/review closure, and Python retirement. |
| Public route matrix | `.omx/artifacts/plan-concurrency-public-route-family-20260607/summary.json` reports `public_route_family_matrix_truth_ready=true` and `rust_public_routes_ready=true`, while `route_family_owner_transfer_current_ready=false`, `all_route_families_transfer_ready=false`, and rollback/dependency gates remain false. | The old R0 route-truth drift is closed. This is not route-family owner transfer. |
| Runtime/scheduler | Current runtime/scheduler packets bind memory rebuild, backup creation, backup/export/restore artifact execution, maintenance cleanup, table-fill/auto-fill, moments publish/AI-reply, diary generation, scheduler owner, and worker owner to Rust-default evidence. Python TaskIQ files remain rollback/reference and historical evidence only. | Do not add Python TaskIQ logic or widen source-bound runtime readiness into storage/artifact handoff, approval closure, Phase 5 decommission, or Python retirement. |
| Storage/artifact | `.omx/artifacts/plan-concurrency-storage-artifact-20260607/summary.json` reports `storage_artifact_handoff_current_ready=false`, `all_storage_domains_handoff_ready=false`, `handoff_dependency_chain_ready=false`, and `rollback_discoverability_ready=false`; restore partial prerequisites are represented but still nested under handoff blockers. | Rust storage/artifact handoff remains real implementation work. |
| Python retirement | `.omx/artifacts/plan-concurrency-python-retirement-20260607/summary.json` reports `python_retirement_blocker_truth_ready=true`. | Retirement is blocked by current repo truth and must stay behind broad API, auth, runtime/scheduler, storage/artifact, approval/review, and Phase 5 completion closure. |

## 3. Current Remaining Work Queue

Work now proceeds as a dependency graph, not a single long serial lane. Any lane may run in parallel only when it avoids shared-file conflicts and its dependency gates are satisfied. Shared truth files stay serialized through the lead/verifier lane:

- `.omx/plans/backend-rust-full-replacement-remaining-rust-first-plan-20260604.md`
- `docs/backend-rust/README.md`
- `docs/backend-rust/verification-evidence.md`
- `docs/backend-rust/route-owner-manifest-v0.md`
- `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`
- `scripts/audit_backend_rust_*`

### C0 — Clean handoff before concurrent execution

Goal: remove ambiguity from the current dirty worktree before spawning or accepting parallel Rust work.

Tasks:

1. Finish or explicitly unwind the unfinished moments/diary reliable-queue scheduler-preview slice currently touching `candidate_write.rs`, runtime/moments audits, and backend-rust docs.
2. Keep `backend/uv.lock` out of staging unless a separate dependency-management task explicitly owns it.
3. Re-run the targeted slice verification before commit:

```bash
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell moments_diary --quiet
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell moments_diary_worker --quiet
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell reliable_queue --quiet
python3 -m py_compile scripts/audit_backend_rust_moments_diary_cron_owner_truth.py scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py
cd backend && .venv/bin/python -m pytest tests/docs/test_audit_backend_rust_moments_diary_cron_owner_truth.py tests/docs/test_audit_backend_rust_runtime_scheduler_blocker_truth.py -q
python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-reliable-queue-preview-20260607
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-reliable-queue-preview-regression-20260607
git diff --check
```

Commit rule: C0 must be one verified commit before new lanes edit the same files.

Non-claims: reliable-queue message previews are not enqueue, not worker execution, not scheduler/runtime handoff, not Python worker shutdown, and not Python retirement.

### R0 — Current route-truth baseline, closed as a blocker

Goal: keep the public route-family matrix as a green baseline, not an active implementation blocker.

Current state:

- `.omx/artifacts/plan-concurrency-public-route-family-20260607/summary.json` reports `public_route_family_matrix_truth_ready=true` and `rust_public_routes_ready=true`.
- `docs/backend-rust/verification-evidence.md` records that the older media residual route drift is already closed in current branch truth.
- This does not prove route-family owner transfer, broad `/api` cutover, storage/artifact handoff, runtime/scheduler handoff, or Python retirement.

Regression gate for any route-truth edit:

```bash
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell public_route_family --quiet
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-r0
```

### P1-A — Rust production substrate hardening

Goal: ensure Rust can run as the production backend without requiring Python to supply new behavior.

Rust tasks:

- Confirm and complete Rust config/env parity in `rust/crates/api-shell/src/config.rs` and `rust/crates/api-shell/src/app.rs` for DB, Redis, auth, CORS, storage path, upload limits, provider validation, and runtime queues.
- Extend Rust observability in `rust/crates/api-shell/src/observability.rs` / runtime endpoints for:
  - route owner mode,
  - job owner mode,
  - scheduler owner mode,
  - storage owner mode,
  - rollback mode,
  - unexpected Python fallback usage.
- Add Rust-side tests for config defaults and owner-state payload shape.
- Keep `DEFAULT_API_UPSTREAM` on Python until P3.

Python retreat action:

- No new Python production config adapters. Existing Python config remains only as current fallback until traffic/runtime owner movement.

Gate:

```bash
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell config -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell observability -- --nocapture
python3 scripts/audit_backend_rust_observability_security_gate_truth.py --artifacts-dir .omx/artifacts/observability-security-p1-a
```

### P1-B — Rust runtime, workers, and schedulers replace Python TaskIQ

Goal: Rust owns production async execution before route families with async side effects move.

Rust implementation domains:

| Domain | Rust owner work | Python retreat gate |
| --- | --- | --- |
| memory writeback/rebuild/table-fill | Rust queue producer, worker, status/closeout, cancellation, retry/dead-letter, idempotency. | Python TaskIQ producer/consumer disabled or removed from production profile after Rust live proof. |
| backup/export/restore/import | Rust job producer, worker execution, status closeout, retry/dead-letter, rollback policy. | Python `restore_user_task`, `export_user_task`, backup cron/worker stop-consuming proof before owner claim. |
| diary/moments generation | Rust cron scheduler, worker, lease/lock uniqueness, retry/dead-letter. | Python scheduler/TaskIQ generation disabled after Rust duplicate-lock proof. |
| error-log/admin maintenance cleanup | Rust scheduler/worker or synchronous Rust route owner where appropriate. | Python cleanup worker disabled after Rust cleanup authority proof. |

Required Rust primitives:

- queue contracts in Rust,
- Redis-backed reliable queue where needed,
- named scheduler locks,
- idempotency keys,
- progress/status closeout,
- dead-letter and retry visibility,
- rollback policy per domain: `drain`, `fail`, or `requeue`.

Disallowed:

- Adding Python TaskIQ producers/consumers for new behavior.
- Dual-completion windows without explicit drain/requeue proof.

Gate:

```bash
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell scheduler -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell worker -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell queue -- --nocapture
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-p1-b
python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-cron-p1-b
python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-p1-b
python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-p1-b
```

### P1-C — Rust storage/artifact/cleanup ownership

Goal: Rust owns artifact creation, discoverability, serving, cleanup, and rollback discoverability before route cutover.

Rust implementation domains:

| Artifact class | Remaining Rust work |
| --- | --- |
| uploads/media | Full Rust upload path: multipart ingestion or equivalent upload API, byte/MIME validation, dimensions/checksum, `MediaAsset` write, file write, serve, delete, rollback-safe cleanup. |
| generated media | Rust generated-image storage and `MessageMedia` ownership; orphan rollback on link failure. |
| exports/backups | Rust archive writer, catalog/discovery, download serving, cleanup retention. |
| restore/import | Rust restore/import execution, archive inspection, upload staging, DB import/closeout, vector rebuild enqueue. |
| cleanup authority | Rust retention/orphan cleanup with path confinement, owner attribution, same-user enforcement, dry-run/execute split, rollback drill. |

Python retreat action:

- Python storage services remain only as rollback target until Rust handoff proof closes.
- Do not add new Python storage wrappers. Prefer Rust direct implementation plus old Python disable/remove evidence.

Gate:

```bash
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell media -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell storage -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell backup -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell restore -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell cleanup -- --nocapture
python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/storage-artifact-p1-c
python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir .omx/artifacts/cleanup-handoff-p1-c
python3 scripts/audit_backend_rust_storage_approval_readiness_truth.py --artifacts-dir .omx/artifacts/storage-approval-p1-c
```

Required evidence:

- Rust writes every artifact class.
- Old Python owner stops writing in production mode.
- Rust serves/discovers Rust-produced artifacts.
- Rollback target can discover/read/serve Rust-produced artifacts before Python retirement.
- External/storage approval is recorded when applicable.

Acceleration rule:

- Prefer real owner-transfer evidence over another standalone audit-wording hardening slice. A P1-C slice should make at least one currently false handoff primitive materially closer to true: Rust owner-write for a missing artifact class, Rust discover/serve for Rust-produced artifacts, old Python stop-writing, old-cleaner disablement, rollback discoverability after real handoff, or external storage signoff.
- Treat audit/proof-runner edits as integration support for a concrete implementation/proof slice, not as the default next slice. They are appropriate only when they lock fresh Rust behavior or prevent a near-term overclaim.
- Bias the next storage lane toward `restore_artifact` or `upload_media_generated_image`, because backup/export already has stronger partial evidence while restore and media still carry the largest owner-write / stop-writing gaps.
- Keep the slice small enough to verify and commit the same day: one artifact class, one handoff primitive, targeted Rust tests, relevant truth audit, and explicit non-claims.

### P2 — Rust public route-family ownership

Goal: every public route family is implemented and evidence-backed in Rust before broad default flip.

Route-family batches:

| Batch | Rust implementation focus | Dependency |
| --- | --- | --- |
| P2-A media/image | Public upload, serve, delete, generated-image storage/link. | P1-C storage/media proof. |
| P2-B backup/export/restore/import | Public trigger/status/history/download/import/restore execution semantics. | P1-B runtime + P1-C storage/restore proof. |
| P2-C memory | table-fill, rebuild/status/control-plane, residual table-scheme/vector writes. | P1-B memory runtime proof. |
| P2-D conversations/chat | conversation create/update/delete, branch switch, message send/edit/delete/regenerate, SSE/chat import. | P1-B job/runtime proof where async side effects exist. |
| P2-E characters | create/update residuals and side effects beyond current read/delete/memory-toggle exceptions. | DB write parity + side-effect proof. |
| P2-F prompt/model/settings | prompt template/block/scheme writes, render-preview/token truth, model-preset CRUD, settings ownership. | Provider/model Rust validation and token truth proof. |
| P2-G diary/moments | generation/runtime-backed writes and interactions. | P1-B diary/moments runtime proof. |
| P2-H admin residual | admin write surfaces and cleanup worker/runtime ownership. | P1-B/P1-C cleanup authority proof. |

Per-family gate:

1. Rust handler/repository/runtime implementation exists.
2. Contract tests cover success, auth, validation, not-found, pagination/filtering, idempotency, DB write side effects, job side effects, and storage side effects where applicable.
3. `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json` row has six-dimensional evidence.
4. `docs/backend-rust/route-owner-manifest-v0.md` matches current production route ownership.
5. Rollback target is rehearsed.
6. `cutover_ready=true` only after all evidence exists.

Gate:

```bash
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo clippy --manifest-path rust/Cargo.toml -p blackbox-api-shell --all-targets -- -D warnings
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-p2
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest tests/contracts -q
```

Python retreat action:

- Once a route family is Rust-owned and rollback rehearsed, remove its production nginx fallback and then remove/disable the corresponding Python router from production profile.
- Keep Python tests/audits only where they assert non-production usage or rollback historical behavior.

### P3 — Broad `/api` Rust-default bake and rollback proof

Entry conditions:

- P1 and P2 gates pass.
- all current public route-family contracts are `cutover_ready=true` with six-dimensional proof; current fixture count is 21 rows.
- Runtime/scheduler/storage/cleanup approvals are closed.
- Broad public ingress already defaults to Rust through `DEFAULT_API_UPSTREAM`;
  explicit override remains the rollback knob during bake.

Rust/gateway work:

- Keep rendered gateway broad `/api/` default on Rust and prove the shipped
  default does not hide residual Python runtime/storage ownership.
- Keep an explicit rollback upstream during bake, not silent Python fallback.
- Run smoke/e2e/metrics/rollback drill.
- Verify Python receives zero normal production ingress during bake.

Gate:

```bash
python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-api-p3
python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-p3
# plus rendered nginx/compose probes, smoke/e2e, and live rollback drill
```

### P4 — Python production retirement

Goal: Python is removed from production runtime after Rust-default bake proves stable.

Retirement work:

1. Write/update retirement ADR:
   - no silent Python fallback,
   - rollback via previous Rust image plus DB/storage backup,
   - migration ownership strategy.
2. Remove Python backend/worker/scheduler containers from production compose/profile.
3. Remove FastAPI/TaskIQ/scheduler production startup paths.
4. Archive/delete Python runtime code only after production references are gone.
5. Keep an allowlist for:
   - tests,
   - audits/assertions,
   - historical docs,
   - offline migrations if explicitly retained.

Production-path grep gate:

```bash
python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-p4
rg "taskiq|uvicorn|FastAPI|backend/app/main.py|blackbox-api|blackbox-worker|blackbox-scheduler" docker-compose.yml docker-entrypoint.sh Dockerfile .github scripts rust backend || true
```

Final gate:

- Rust-only production profile starts clean.
- No Python backend/worker/scheduler container is required.
- Full backend/frontend/e2e verification passes against Rust-only backend.
- Final readiness audits report no blockers.

## 4. Python Exit Ladder

| Ladder step | Target state | Allowed Python state |
| --- | --- | --- |
| L0 freeze | No new Python production logic. | Existing production Python remains current owner/fallback only. |
| L1 fallback-only per domain | Rust owns a domain; Python is explicit rollback target. | Existing Python path may remain mounted for rollback; no new behavior. |
| L2 production disabled | Rust is stable for domain; Python producer/router is disabled in production profile. | Tests/audits may still reference Python path. |
| L3 production removed | Production compose/gateway/startup no longer references Python domain. | Historical docs/tests/audits only. |
| L4 retired | No production Python backend/worker/scheduler. | Allowlisted tests/audits/offline migration artifacts only. |

## 5. Commit Rhythm

Every completed block must commit separately.

Minimum per-commit evidence:

```bash
git status --short
git diff --check
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell <targeted-filter> --quiet
# plus the relevant existing audit command for the slice
```

Commit message must use the repo Lore protocol and include:

- why the change was made,
- explicit constraint/non-claim if owner transfer is not complete,
- tested commands,
- not-tested gaps.

## 6. Acceptance Criteria for the Remaining Plan

The full objective is complete only when current evidence proves all items below:

1. Rust production config, observability, auth, DB, Redis, storage, and provider validation are production-ready.
2. Rust owns job emitters, workers, schedulers, retries, status closeout, dead letters, and cron locks for all production domains.
3. Rust owns storage/artifact creation, serving/discovery, cleanup, and rollback discoverability.
4. All current public route-family rows, 21 rows at this refresh, are `cutover_ready=true` with six-dimensional evidence.
5. Rendered broad `/api` routes to Rust.
6. Python receives no normal production ingress, does not run production worker/scheduler roles, and is not a hidden producer/consumer.
7. Rust-only production profile starts and passes health/e2e/storage/job/scheduler/rollback-after-retirement checks.
8. Final Python-retirement audit reports no production blockers.

## 7. Parallel Execution Guidance

Parallel work is allowed after C0 is clean. The lead remains responsible for integration, shared truth files, final verification, and commits on the main branch. Subagents may work in bounded lanes when they have disjoint Rust modules or read-only verification scope.

### Concurrency rules

- One owner at a time for shared truth files: `docs/backend-rust/*`, `scripts/audit_backend_rust_*`, `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`, `nginx.conf`, `docker-entrypoint.sh`, and public route manifest rows.
- One owner at a time for high-churn Rust integration files: `rust/crates/api-shell/src/app.rs`, `rust/crates/api-shell/src/lib.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, `rust/crates/api-shell/src/candidate_write.rs`.
- Subagents can edit leaf modules in parallel only when their allowed file list does not overlap. If a lane needs a shared file, it reports a patch recommendation upward instead of editing that file directly.
- Each subagent returns: changed files, exact PASS/FAIL commands, artifact paths, non-claims, unresolved conflicts, and a recommended next lane.
- Every merged lane becomes a small verified commit before the next lane lands.

### Wave P1 parallel lanes

Speed-up posture: run implementation-first P1-C lanes before additional shared documentation/audit polishing. Keep P1-D read-only until a lane has fresh Rust behavior or proof to integrate; then serialize shared truth-file updates in one small commit.

| Lane | Default roles | Write scope | Parallelism boundary | Required local gate |
| --- | --- | --- | --- | --- |
| P1-A substrate/observability | `executor` + `verifier` | `config.rs`, `observability.rs`, owner-state tests | Must coordinate before touching `app.rs`/`lib.rs` | config, observability, observability-security audit |
| P1-B1 queue primitives | `executor` | `reliable_queue.rs`, runtime queue tests | Can run before domain workers if API remains stable | queue/reliable_queue tests |
| P1-B2 scheduler locks | `executor` + `test-engineer` | scheduler lock/lease modules and tests | Must not edit moments/diary dirty slice until C0 commits | scheduler tests + runtime scheduler audit |
| P1-B3 domain worker contracts | `executor` | memory, backup/export/restore, moments/diary worker contract modules | Split by domain; no shared `candidate_write.rs` edits without lead lock | domain worker tests + matching audit |
| P1-C1 media/storage write path | `executor` + `test-engineer` | media/storage leaf modules and tests | Can run beside P1-B if no shared artifact queue files | media/storage tests |
| P1-C2 backup/export/archive storage | `executor` | backup/export/archive leaf modules | Coordinate with P1-B backup worker contracts | backup/storage tests |
| P1-C3 restore/import/cleanup authority | `executor` + `verifier` | restore/import/cleanup leaf modules and proof runners | Coordinate with storage blocker verifier before docs/audit edits | restore/cleanup tests + storage blocker audit |
| P1-D truth verifier | `verifier` + `writer` | read-only by default; shared docs/audits only during integration | Serializes all shared evidence updates | relevant truth audits + docs pytest when audit text changes |

### Wave P2 route-family lanes

Route-family work can run in parallel after its P1 dependency is green. The implementation subagent owns family-specific Rust handlers/repositories/tests; the lead or P1-D verifier owns `public_api/mod.rs`, gateway config, fixture row updates, route-owner manifest updates, and cutover flags.

Recommended split:

- P2-A media/image after P1-C1.
- P2-B backup/export/restore/import after P1-B backup contracts and P1-C2/P1-C3.
- P2-C memory after P1-B memory runtime.
- P2-D conversations/chat after P1-B job/runtime primitives.
- P2-E characters can proceed with DB write parity and side-effect proof, but not by editing Python production routers.
- P2-F prompt/model/settings can proceed with Rust provider/model validation and token truth proof.
- P2-G diary/moments after P1-B moments/diary runtime proof; preview-only reliable-queue work is insufficient.
- P2-H admin residual after P1-B/P1-C cleanup authority.

### Wave P3/P4 serial lanes

P3 broad `/api` Rust-default bake/rollback proof and P4 Python production
retirement are deliberately serial. Do not split these into independent
implementation subagents until all P2 rows are `cutover_ready=true`, rollback
drills are captured, and the relevant readiness audits report no blockers.

### Subagent packet template

Use this prompt shape for each bounded subagent:

```text
Task: <lane id and objective>
Allowed writes: <exact files or directories>
Forbidden writes: shared truth files unless explicitly delegated; no Python production code
Required reads: this plan, current git status, relevant Rust modules, relevant audit script
Acceptance: <specific tests/audits>
Non-claims: no storage/artifact handoff, no owner transfer beyond the lane gate,
no Phase 5 decommission, no Python retirement
Report: changed files, commands with PASS/FAIL, artifact paths, blockers, recommended handoff
```

Team shutdown rule:

- Do not shut down a team after only one phase if the user asks for full-plan continuation.
- If the user explicitly says pause after the current block, finish verification and commit the owned block, then stop.

## 8. Immediate Next Slice

Next block after this plan update:

1. Protect any pre-existing dirty work: identify its owner/scope, do not mix it with the acceleration slice, and keep `backend/uv.lock` unstaged unless explicitly owned by the active lane.
2. Start with one implementation-first P1-C acceleration slice, not another audit-only slice. Recommended first choices:
   - `upload_media_generated_image`: prove Rust owner-write plus Rust discover/serve for a Rust-produced upload/generated-image artifact, then bind only the matching audit/readiness evidence.
   - `restore_artifact`: prove Rust restore owner-write/closeout effects and rollback-visible artifact identity, then bind only the matching restore/storage blocker evidence.
3. Add old Python stop-writing or old-cleaner disablement evidence only for the artifact class just advanced; do not attempt a global cleanup-handoff claim in the same slice.
4. Commit one verified slice at a time on `spike/backend-rust-planning`, running the lane gate, the relevant blocker audit, and `git diff --check` before each commit.

Stop-line: C0/P1 work must not modify Python production logic, must not claim route-family owner transfer, and must not claim runtime/scheduler handoff until live broker/scheduler/worker evidence exists.
