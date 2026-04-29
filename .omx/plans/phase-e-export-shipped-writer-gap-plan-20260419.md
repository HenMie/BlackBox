# Phase E Export Shipped Writer Gap Plan (2026-04-19)

Status: execution-prep only; does **not** claim export storage/artifact handoff complete
Source of truth: `.omx/plans/phase-e-storage-artifact-handoff-20260411.md`, `docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md`, `docs/backend-rust/route-owner-manifest-v0.md`, `docs/backend-rust/phase5-decommission-blockers-20260329.md`

## Goal

把 export lane 从“repo 内已有 Rust exact-match ingress + Rust runtime primitive，但 storage/artifact owner 仍为 Python”的现状，推进到下一层**可验证 shipped-path 证据**，同时保持 stop-line truthful。

## Current truth

- exact-match public `POST /api/v1/data/export` ingress: Rust
- exact-match public `GET /api/v1/data/export/{job_id}/download` ingress: Rust
- Rust 已有 export start / worker execute / archive pack / cleanup primitive
- truthful artifact-worker published baseline / rollback pair for
  `blackbox-rust-export-worker` 已通过 `v0.2.12` / `v0.2.13` 闭合，且对应
  published-tag restart drill 已记录 image-tag rollback target
- isolated local repo-head Rust export live proof 已记录
- isolated local repo-head export rollback discoverability supplement 已记录
- published `v0.2.13` exact-match artifact-worker smoke / same-artifact rollback
  truth 已记录：`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json`
  证明 published exact-match export/backup green，
  `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json`
  记录 same-artifact Python rollback discoverability，且 worker-down /
  rust-only exact-match candidate evidence 也已记录
- published rust-only writer-attribution truth 已记录：
  `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json`
  证明 export job `dec6b422-735a-4eb3-9287-f7130923f9e9` 的 filename /
  download byte count 在 Rust trigger、job status、export history、download
  之间对齐，且 Python API/worker 不在运行 snapshot 中
- 2026-04-29 acceptance-gap truth 已记录：
  `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json`
  明确 published rollback export job `9c21314f-9ada-4b8b-b0f9-fb867118ea04`
  与 rust-only writer-attribution export job
  `dec6b422-735a-4eb3-9287-f7130923f9e9` 是分层证据，不能合并成 final
  Python stop-writing acceptance
- Python 仍保留 rollback target、storage/artifact owner truth、以及旧 owner chain reference
- 当前 repo 已有 mixed old/new compatibility evidence，但仍**不是**
  completion-grade published/shipped rollback proof，也不是 Python stop-writing
  proof

## Non-claims

This plan is **not**:

- export storage/artifact ownership handoff proof
- Python stop-writing proof
- rollback discoverability after a real handoff
- external storage sign-off
- Phase 5 decommission
- Python retirement

## Still missing

1. shipped-path Rust-produced export artifact proof bundle under the normal export root
2. Python rollback target after a real export handoff can still list/read/download the Rust-produced artifact
3. Python stop-writing proof for export artifact creation
4. completion-grade published/shipped rollback proof for that same export handoff
5. external storage verdict for the claimed export transfer

## Execution slices

### E1.1 Freeze the exact shipped owner boundary

Keep these rows/claims aligned:

- ingress owner: Rust exact-match trigger + download
- archive/discoverability owner: Python
- rollback target: Python

Do not regress wording back to “public owner flip not yet landed” when the narrower truth is now “ingress landed, storage/artifact owner not landed.”

### E1.2 Capture one shipped-path Rust write proof

Minimum target:

- one export artifact produced under `storage/exports/<user_id>/<job_id>.tar.gz`
- proof that the producer path is the Rust shipped exact-match lane, not compatibility-only tooling
- associated `async_jobs` closeout evidence
- explicit distinction between:
  - already-closed artifact-worker published baseline / rollback pair
  - local repo-head live proof / rollback supplement
  - the still-missing shipped-path write / stop-writing / completion-grade rollback proof

Likely touchpoints:

- `rust/crates/api-shell/src/public_api/backup.rs`
- `rust/crates/api-shell/src/candidate_write.rs`
- `backend/app/routers/backup.py`
- `backend/app/services/backup_catalog.py`

### E1.3 Capture rollback/discoverability proof shape

Before any handoff claim, define and then execute a proof that Python can still:

- list export history
- resolve job status / `download_ready`
- serve the Rust-produced archive after rollback

The proof must be post-handoff / post-rollback evidence, not reuse the same-stack compatibility drill as a substitute.
The proof must also stay distinct from:

- the already-closed `v0.2.12` / `v0.2.13` published artifact-worker pair
- the existing local repo-head rollback-discoverability supplement at
  `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`

### E1.4 Sync docs/audits/tests after the proof exists

Once E1.2/E1.3 are real, update:

- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/phase5-decommission-blockers-20260329.md`
- `docs/backend-rust/verification-evidence.md`
- related audit scripts / docs tests

Keep non-claims explicit until stop-writing proof and external sign-off also exist.

## Verification targets

- focused Rust tests for export runtime / archive / cleanup
- Python contract tests for export history / job status / download discoverability
- `python3 scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir <dir>`
- `git diff --check`

## Exit conditions for this subplan

This subplan is only truly complete when all are true:

1. one shipped-path Rust-produced export artifact is evidenced
2. Python rollback can still list/read/download that artifact after a real handoff
3. Python stop-writing proof for export artifact creation exists
4. completion-grade published/shipped rollback proof exists for that same artifact path
5. external storage sign-off does not leave the export transfer pending

Until then, this file remains execution prep only.
