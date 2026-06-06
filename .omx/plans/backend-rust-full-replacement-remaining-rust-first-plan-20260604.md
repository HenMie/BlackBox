# Backend Rust Full Replacement — Remaining Rust-First Execution Plan

Status: current execution plan, adjusted on 2026-06-04 from live repository evidence.
Supersedes for execution: `.omx/plans/ralplan-backend-rust-full-replacement-execution-plan-20260521.md`.
Scope: `/Users/chouann/Documents/code/BlackBox` on branch `spike/backend-rust-planning`.
Current HEAD observed during reset: `c873a823 test(backend-rust): preserve media residual ownership boundary`.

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
- Broad `/api` cutover before route/runtime/storage/rollback gates close.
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

## 2. Live Evidence Snapshot — 2026-06-04

Commands run during this reset:

```bash
python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/plan-reset-phase5-completion-20260604
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/plan-reset-runtime-scheduler-20260604
python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/plan-reset-storage-artifact-20260604
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/plan-reset-public-route-family-20260604
```

Current blockers:

| Area | Evidence | Required interpretation |
| --- | --- | --- |
| Phase 5 completion | `.omx/artifacts/plan-reset-phase5-completion-20260604/summary.json` reports `broad_public_api_cutover_ready=false`, `runtime_scheduler_handoff_ready=false`, `storage_artifact_handoff_ready=false`, `approval_review_closure_ready=false`, `python_retirement_ready=false`. | Rust-only completion is still blocked. |
| Runtime/scheduler | `.omx/artifacts/plan-reset-runtime-scheduler-20260604/summary.json` reports audit consistency ready, but explicitly says it does not prove live broker/scheduler/worker ownership. | Build Rust live runtime ownership; do not add Python TaskIQ logic. |
| Storage/artifact | `.omx/artifacts/plan-reset-storage-artifact-20260604/summary.json` reports `storage_artifact_handoff_current_ready=false`, `all_storage_domains_handoff_ready=false`, `handoff_dependency_chain_ready=false`, `rollback_discoverability_ready=false`. | Rust storage/artifact handoff remains real implementation work. |
| Public route matrix | `scripts/audit_backend_rust_public_route_family_matrix_truth.py` currently exits non-zero with `rust_public_routes_ready=false` after Rust media residual route changes. | First repair route-matrix truth around current Rust media routes, without claiming owner transfer. |

## 3. Current Remaining Work Queue

Work must proceed in this order unless a later live audit proves a dependency has closed.

### R0 — Repair current Rust-route truth drift

Goal: make the evidence ledger match current Rust code before more route ownership work.

Rust-first tasks:

1. Align `rust/crates/api-shell/src/public_route_family_contracts.rs` with current Rust media routes:
   - `GET /api/v1/media` remains gateway-routed Rust metadata-list.
   - `GET /api/v1/media/{media_id}` now has Rust file-serving capability/direct sidecar registration, but nginx still leaves production file-serving on Python.
   - `POST /api/v1/media/upload` and `DELETE /api/v1/media/{media_id}` expose Rust residual ownership guards only.
2. Align `backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json` and `docs/backend-rust/route-owner-manifest-v0.md` only as truth/fixture updates.
3. If necessary, update existing Python audit assertions in `scripts/audit_backend_rust_public_route_family_matrix_truth.py`; do not add Python production code or new materializers.

Gate:

```bash
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell public_route_family --quiet
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-r0
```

Non-claims: no media owner transfer, no storage/artifact handoff, no broad `/api` cutover.

### R1 — Rust production substrate hardening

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
- Keep `DEFAULT_API_UPSTREAM` on Python until R5.

Python retreat action:

- No new Python production config adapters. Existing Python config remains only as current fallback until traffic/runtime owner movement.

Gate:

```bash
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell config -- --nocapture
cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell observability -- --nocapture
python3 scripts/audit_backend_rust_observability_security_gate_truth.py --artifacts-dir .omx/artifacts/observability-security-r1
```

### R2 — Rust runtime, workers, and schedulers replace Python TaskIQ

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
python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-r2
python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-cron-r2
python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-r2
python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-r2
```

### R3 — Rust storage/artifact/cleanup ownership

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
python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/storage-artifact-r3
python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir .omx/artifacts/cleanup-handoff-r3
python3 scripts/audit_backend_rust_storage_approval_readiness_truth.py --artifacts-dir .omx/artifacts/storage-approval-r3
```

Required evidence:

- Rust writes every artifact class.
- Old Python owner stops writing in production mode.
- Rust serves/discovers Rust-produced artifacts.
- Rollback target can discover/read/serve Rust-produced artifacts before Python retirement.
- External/storage approval is recorded when applicable.

### R4 — Rust public route-family ownership

Goal: every public route family is implemented and evidence-backed in Rust before broad default flip.

Route-family batches:

| Batch | Rust implementation focus | Dependency |
| --- | --- | --- |
| R4-A media/image | Public upload, serve, delete, generated-image storage/link. | R3 storage/media proof. |
| R4-B backup/export/restore/import | Public trigger/status/history/download/import/restore execution semantics. | R2 runtime + R3 storage/restore proof. |
| R4-C memory | table-fill, rebuild/status/control-plane, residual table-scheme/vector writes. | R2 memory runtime proof. |
| R4-D conversations/chat | conversation create/update/delete, branch switch, message send/edit/delete/regenerate, SSE/chat import. | R2 job/runtime proof where async side effects exist. |
| R4-E characters | create/update residuals and side effects beyond current read/delete/memory-toggle exceptions. | DB write parity + side-effect proof. |
| R4-F prompt/model/settings | prompt template/block/scheme writes, render-preview/token truth, model-preset CRUD, settings ownership. | Provider/model Rust validation and token truth proof. |
| R4-G diary/moments | generation/runtime-backed writes and interactions. | R2 diary/moments runtime proof. |
| R4-H admin residual | admin write surfaces and cleanup worker/runtime ownership. | R2/R3 cleanup authority proof. |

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
python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-r4
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest tests/contracts -q
```

Python retreat action:

- Once a route family is Rust-owned and rollback rehearsed, remove its production nginx fallback and then remove/disable the corresponding Python router from production profile.
- Keep Python tests/audits only where they assert non-production usage or rollback historical behavior.

### R5 — Controlled broad `/api` default flip to Rust

Entry conditions:

- R1-R4 gates pass.
- 21/21 public route-family contracts are `cutover_ready=true` with six-dimensional proof.
- Runtime/scheduler/storage/cleanup approvals are closed.
- Python remains available only as explicit rollback during bake.

Rust/gateway work:

- Change rendered gateway broad `/api/` default to Rust.
- Keep an explicit rollback upstream during bake, not silent Python fallback.
- Run smoke/e2e/metrics/rollback drill.
- Verify Python receives zero normal production ingress during bake.

Gate:

```bash
python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-api-r5
python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-r5
# plus rendered nginx/compose probes, smoke/e2e, and live rollback drill
```

### R6 — Python production retirement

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
python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-r6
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
4. 21/21 public route-family rows are `cutover_ready=true` with six-dimensional evidence.
5. Rendered broad `/api` routes to Rust.
6. Python receives no normal production ingress, does not run production worker/scheduler roles, and is not a hidden producer/consumer.
7. Rust-only production profile starts and passes health/e2e/storage/job/scheduler/rollback-after-retirement checks.
8. Final Python-retirement audit reports no production blockers.

## 7. Parallel Execution Guidance

Use team lanes only after R0 repair avoids current truth drift.

Recommended parallel lanes:

- Lane A: runtime/worker/scheduler Rust implementation (`executor`, verifier support).
- Lane B: storage/artifact/cleanup Rust implementation (`executor`, test-engineer support).
- Lane C: route-family Rust handlers/repositories (`executor`).
- Lane D: route-owner/manifest/contracts/evidence verifier (`verifier`, writer support).
- Lane E: e2e/smoke/rollback gates (`test-engineer`, debugger support).

Team shutdown rule:

- Do not shut down a team after only one phase if user asks for full-plan continuation.
- But if user explicitly says pause after current block, finish verification and commit, then stop.

## 8. Immediate Next Slice

Next block after this plan update:

1. R0 repair of public-route matrix truth for current Rust media residual routes.
2. Commit R0 separately.
3. Then continue into R1/R2/R3 Rust build work depending on the cleanest blocker exposed by current audits.

Stop-line: R0 is not media owner transfer and must not modify Python production media code.
