# Verification evidence for worker-3 backend-rust docs lane

Date: 2026-03-25
Worker: worker-3

## Commands run

### Grounding current runtime topology

- `nl -ba backend/app/main.py | sed -n '41,90p;131,170p'`
- `nl -ba Dockerfile | sed -n '1,120p'`
- `nl -ba docker-entrypoint.sh | sed -n '1,120p'`
- `nl -ba nginx.conf | sed -n '1,120p'`
- `nl -ba docker-compose.yml | sed -n '1,220p'`
- `nl -ba docker-compose.dev.yml | sed -n '1,220p'`

### Grounding job/runtime semantics

- `nl -ba backend/app/taskiq_broker.py | sed -n '1,80p'`
- `nl -ba backend/app/taskiq_scheduler.py | sed -n '1,80p'`
- `rg -n "TaskiqMessage|lpush\(|kiq\(|LabelScheduleSource|
  memory_writeback_task|export_user_task|restore_user_task"
  backend/app`
- `nl -ba backend/app/services/chat.py | sed -n '186,270p;941,1005p'`
- `nl -ba backend/app/routers/conversations.py | sed -n '70,110p;480,560p'`
- `nl -ba backend/app/routers/memory.py | sed -n '900,980p'`
- `nl -ba backend/app/models/token_usage.py | sed -n '1,180p'`

### Grounding verification seed material

- `nl -ba backend/app/services/provider_validation.py | sed -n '1,180p'`
- `nl -ba backend/tests/unit/services/test_provider_validation.py | sed -n '1,260p'`
- `nl -ba backend/tests/unit/services/test_memory_rebuild.py | sed -n '1,260p'`
- `nl -ba backend/tests/api/test_backup_router.py | sed -n '1,220p'`
- `rg -n "message_start|token_usage|memory_update|image_job|
  text/event-stream|EventSourceResponse|SSE" backend/tests
  backend/app/routers backend/app/services`
- `rg -n "golden|corpus|fixture|transcript|parity|shadow|
  dual-run|mirror|Apalis|ADR|job semantics|deploy split"
  backend frontend tests e2e .`

### Fresh verification on current branch state

- `cargo test --manifest-path rust/Cargo.toml`
- `cargo check --manifest-path rust/Cargo.toml --all-targets`
- `cargo clippy --manifest-path rust/Cargo.toml
  --all-targets --all-features -- -D warnings`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `cd backend && uv run --python
  /opt/homebrew/opt/python@3.13/libexec/bin/python3
  --with-requirements requirements-test.txt pytest tests/contracts -q`
- `cd backend && uvx ruff check tests/contracts`
- `npx -y markdownlint-cli@0.39
  docs/backend-rust/README.md
  docs/backend-rust/deploy-split-review.md
  docs/backend-rust/verification-evidence.md`

### Environment checks

- `command -v python && python --version && command -v uv || true
  && command -v ruff || true`
- `ls backend/.venv 2>/dev/null || true`

## Results summary

- PASS: current deploy topology is single-image, multi-process, and not yet split
- PASS: current `/api` control plane does not yet support Python/Rust ownership split
- PASS: job/runtime semantics exist in code today and justify a dedicated ADR gate
- PASS: test seeds exist for provider validation, AsyncJob
  behavior, and chat SSE events
- PASS: shared truth-source corpus now exists under
  `backend/tests/contracts/**` and
  `backend/tests/fixtures/rust_parity/**`
- PASS: `cargo test --manifest-path rust/Cargo.toml`
  passed on the current worktree, including fixture-backed
  tests for runtime contracts, auth parity, memory retrieve
  parity, provider validation, provider model policy, and
  api-shell read-only endpoints
- PASS: `cargo check --manifest-path rust/Cargo.toml
  --all-targets` passed on the current worktree
- PASS: `cargo clippy --manifest-path rust/Cargo.toml
  --all-targets --all-features -- -D warnings` passed
- PASS: `cd backend && uv run --python
  /opt/homebrew/opt/python@3.13/libexec/bin/python3
  --with-requirements requirements-test.txt pytest
  tests/contracts -q` passed with `36` contract tests green
- PASS: `cd backend && uvx ruff check tests/contracts` passed
- PASS: `cargo fmt --manifest-path rust/Cargo.toml --all
  --check` passed
- PASS: `markdownlint` passed for the backend-rust docs set
- NOTE: `uv run --with-requirements requirements-test.txt
  pytest tests/contracts -q` selected Python 3.10 by
  default and failed before test execution because
  `app/constants.py` imports `enum.StrEnum`; pinning the repo
  to Python 3.13 made the contract suite runnable

## Worker-2 Phase 3 prerequisite docs evidence (2026-03-26)

### Grounding job/runtime semantics for approval-grade ADR content

- `rg -n "taskiq|ListQueueBroker|LabelScheduleSource|AsyncJob|JobStatus|`
  `enqueue|kiq\(|scheduler|schedule" backend/app backend/tests |`
  `head -n 300`
- `nl -ba backend/app/taskiq_broker.py | sed -n '1,120p'`
- `nl -ba backend/app/taskiq_scheduler.py | sed -n '1,80p'`
- `nl -ba backend/app/constants.py | sed -n '70,125p'`
- `nl -ba backend/app/models/token_usage.py | sed -n '54,130p'`
- `nl -ba backend/app/services/chat.py | sed -n '940,1005p'`
- `nl -ba backend/app/routers/memory.py | sed -n '628,690p;821,850p'`
- `nl -ba backend/app/services/memory_rebuild.py | sed -n '148,170p;`
  `630,705p'`
- `nl -ba backend/app/services/moments.py | sed -n '490,560p'`
- `nl -ba backend/app/services/diary.py | sed -n '382,470p'`
- `nl -ba backend/app/routers/admin.py | sed -n '188,208p'`
- `nl -ba backend/app/services/error_log.py | sed -n '1,120p'`

### Grounding storage/artifact ownership for approval-grade ADR content

- `rg -n "storage/|backup|export|restore|uploads|artifact|AsyncJob|`
  `download|MessageMedia|upload" backend/app backend/tests`
  `docker-compose.yml | head -n 300`
- `nl -ba backend/app/services/backup.py | sed -n '56,185p'`
- `nl -ba backend/app/services/backup_catalog.py | sed -n '144,348p'`
- `nl -ba backend/app/services/backup_restore.py | sed -n '178,230p;`
  `371,460p'`
- `nl -ba backend/app/services/media.py | sed -n '90,170p'`
- `nl -ba backend/app/routers/backup.py | sed -n '63,170p;242,290p'`
- `nl -ba backend/app/deps.py | sed -n '45,70p'`

### Docs verification

- `git diff -- docs/backend-rust/job-semantics-adr-template.md`
  `docs/backend-rust/storage-migration-adr-template.md`
  `docs/backend-rust/shadow-mirror-policy.md`
  `docs/backend-rust/rollback-drill-plan.md docs/backend-rust/README.md`
- `npx -y markdownlint-cli@0.39 docs/backend-rust/README.md`
  `docs/backend-rust/job-semantics-adr-template.md`
  `docs/backend-rust/storage-migration-adr-template.md`
  `docs/backend-rust/shadow-mirror-policy.md`
  `docs/backend-rust/rollback-drill-plan.md`
  `docs/backend-rust/verification-evidence.md`

### Results summary (worker-2)

- PASS: job semantics ADR now maps current Python queue/runtime behavior,
  enqueue durability boundary, idempotency by domain, cron uniqueness
  requirement, failure visibility, and rollback semantics.
- PASS: storage migration ADR now maps
  uploads/exports/backups/restore/cleanup ownership,
  filesystem compatibility rules, rollback discoverability,
  and cleanup-handoff gating.
- PASS: `shadow-mirror-policy.md` now exists and explicitly scopes allowed
  shadow-safe traffic, exclusions, redaction rules,
  and verdict artifact locations.
- PASS: `rollback-drill-plan.md` now exists and defines trigger conditions,
  switch steps, post-rollback proof, and evidence bundle requirements
  without deploy-split bypass.
- PASS: modified backend-rust docs pass markdown lint.

## Leader Phase 3 candidate-write evidence (2026-03-26)

### Commands run (leader)

- `rg -n "memory-writeback-chunks|plan_candidate_memory_writeback_chunks|`
  `CandidateMemoryWritebackChunking|plan_memory_writeback_chunks" .`
- `nl -ba backend/app/services/rag/writeback.py | sed -n '146,400p'`
- `nl -ba backend/app/services/rag/embedding.py | sed -n '1,140p'`
- `nl -ba backend/app/services/rag/compressor.py | sed -n '1,130p'`
- `nl -ba backend/app/services/table_fill.py | sed -n '1793,1845p'`
- `nl -ba backend/app/services/chat.py | sed -n '996,1008p'`
- `nl -ba backend/app/taskiq_broker.py | sed -n '1,21p'`
- `nl -ba rust/crates/api-shell/src/candidate_write.rs | sed -n '703,725p'`
- `nl -ba rust/crates/provider-gateway/src/lib.rs | sed -n '1,10p'`
- `nl -ba rust/crates/provider-gateway/src/model_policy.rs | sed -n '60,113p'`
- `nl -ba rust/crates/provider-gateway/src/validation.rs | sed -n '26,141p'`
- `rg -n "async fn (embed|generate)|\\.embed\\(|\\.generate\\(|struct .*Adapter|`
  `trait .*Adapter" rust/crates -g '!target'`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `cargo test --manifest-path rust/Cargo.toml -q`
- `cd backend && .venv/bin/pytest tests/contracts/test_chat_sse_contracts.py`
  `tests/unit/rag/test_chunker.py tests/unit/rag/test_writeback.py -q`
- `git diff --check`

### Results summary (leader)

- PASS: the obsolete `memory-writeback-chunks` candidate-write route / client /
  type surface is fully removed from the repo.
- PASS: current candidate-write bridge uses `prepare`, vector `store`, and
  progress writes as the active Rust memory writeback primitives.
- PASS: chat now enqueues memory writeback through Rust when
  `RUST_RUNTIME_MODE=candidate_write`, but the Rust queue payload still targets
  Python TaskIQ task
  `app.services.rag.writeback:memory_writeback_task`.
- PASS: the actual memory writeback consumer owner therefore remains Python
  TaskIQ, not Rust.
- PASS: `writeback.py` still keeps the live `embed_texts`, `run_compression`,
  and `auto_fill_if_due` stages on the Python side.
- PASS: `rust/crates/provider-gateway` currently exposes policy / validation
  only; workspace search found no Rust-side live `embed` / `generate` adapter
  runtime.
- PASS: focused regression remains green after dead-path cleanup:
  `cargo fmt --check`, `cargo test -q`, focused backend pytest, and
  `git diff --check`.

## Leader Phase 3 writeback embedding-lane evidence (2026-03-26)

### Commands run (leader)

- `cargo fmt --manifest-path rust/Cargo.toml --all`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
- `cargo check --manifest-path rust/Cargo.toml --all-targets`
- `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py -q`
- `git diff --check`

### Results summary (leader)

- PASS: Rust `api-shell` now exposes
  `/_internal/candidate-write/memory-writeback-embed`.
- PASS: the new Rust memory writeback embedding lane resolves embedding runtime,
  executes provider embedding calls, validates / locks `AICharacter`
  `embedding_model` + `embedding_dim`, and writes token usage ledger rows.
- PASS: in `candidate_write` mode, Python
  `app.services.rag.writeback.memory_writeback_task` no longer calls Python
  `embed_texts(...)`; it now calls Rust internal endpoint
  `memory-writeback-embed`.
- PASS: focused Rust regression is green:
  `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
  with `34 passed`.
- PASS: focused backend regression is green:
  `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py -q`
  with `6 passed`.
- PASS: `cargo check --manifest-path rust/Cargo.toml --all-targets`
  passes after the embedding-lane integration.
- PASS: `git diff --check` remains clean after this slice.

### Phase interpretation

- This slice does **not** complete Phase 3.
- It does prove that Rust now owns the writeback `embedding` execution lane.
- The remaining main blockers are:
  1. Python TaskIQ still owns dequeue / consumer ownership
  2. compression and auto-fill still stay on Python generate-dependent paths

## Leader Phase 3 compression text-lane evidence (2026-03-26)

### Commands run (leader)

- `cargo fmt --manifest-path rust/Cargo.toml --all`
- `cargo check --manifest-path rust/Cargo.toml --all-targets`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-provider-gateway -q`
- `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py -q`
- `git diff --check`

### Results summary (leader)

- PASS: Rust `provider-gateway` now includes `text_runtime.rs` and exports
  a text-generation runtime scaffold for text-capable providers.
- PASS: Rust `api-shell` candidate-write now includes a reusable
  `text-generate` primitive wired to the Rust text runtime lane.
- PASS: Python `app.services.rag.compressor._summarize(...)` now calls Rust
  `text-generate` when `RUST_RUNTIME_MODE=candidate_write`.
- PASS: focused Rust regression is green:
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
    with `34 passed`
  - `cargo test --manifest-path rust/Cargo.toml -p blackbox-provider-gateway -q`
    with `19 passed`
- PASS: focused backend regression is green:
  `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py -q`
  with `14 passed`
- PASS: `cargo check --manifest-path rust/Cargo.toml --all-targets`
  still passes after the text-generate integration.
- PASS: `git diff --check` remains clean after this slice.

### Phase interpretation

- This slice still does **not** complete Phase 3.
- It does prove that Rust now owns:
  1. writeback `embedding` execution
  2. compression-adjacent `text-generate` execution
- The remaining main blockers are now narrower:
  1. Python TaskIQ still owns dequeue / consumer ownership
  2. auto-fill orchestration / table_fill-all path still remains on Python

## Leader Phase 3 table-fill text-lane evidence (2026-03-26)

### Commands run (leader)

- `cd backend && .venv/bin/pytest tests/unit/services/test_table_fill_autofill.py`
  `tests/unit/rag/test_writeback.py tests/unit/rag/test_compressor.py -q`
- `git diff --check`

### Results summary (leader)

- PASS: Python `app.services.table_fill.generate_fill_instructions(...)`
  now reuses Rust `text-generate` when
  `RUST_RUNTIME_MODE=candidate_write`.
- PASS: prompt assembly and response parsing stay on the existing Python truth
  source; only the generate transport moved to Rust in this slice.
- PASS: token usage still records through the shared Python runtime path by
  converting Rust response metadata into `UsageInfo`.
- PASS: focused backend regression is green:
  `cd backend && .venv/bin/pytest tests/unit/services/test_table_fill_autofill.py`
  `tests/unit/rag/test_writeback.py tests/unit/rag/test_compressor.py -q`
  with `18 passed`
- PASS: `git diff --check` remains clean after this slice.

### Phase interpretation

- This slice still does **not** complete Phase 3.
- It does prove that Rust now owns three live candidate-write primitives that
  the Python memory-writeback lane reuses:
  1. writeback `embedding`
  2. compression-adjacent `text-generate`
  3. table-fill / auto-fill generate-adjacent `text-generate`
- The remaining main blockers are now:
  1. Python TaskIQ still owns dequeue / consumer ownership
  2. table-fill application / auto-fill orchestration still remain Python-owned

## Leader Phase 3 writeback compression-primitive evidence (2026-03-26)

### Commands run (leader)

- `cargo check --manifest-path rust/Cargo.toml --all-targets`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
- `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py`
  `tests/unit/services/test_table_fill_autofill.py -q`
- `git diff --check`

### Results summary (leader)

- PASS: Rust `api-shell` now exposes a
  `/_internal/candidate-write/memory-writeback-compress` primitive.
- PASS: the new Rust compression primitive owns DB-side updates for:
  - `memory_world_anchor.recent_life_track`
  - `memory_characters.recent_dynamics`
  - their associated `version = version + 1` write semantics
- PASS: Python `app.services.rag.writeback.memory_writeback_task(...)` now calls
  Rust compression in `candidate_write` mode instead of Python
  `run_compression(...)`.
- PASS: focused Rust regression is green:
  `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
  with `34 passed`
- PASS: focused backend regression is green:
  `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py`
  `tests/unit/services/test_table_fill_autofill.py -q`
  with `19 passed`
- PASS: `cargo check --manifest-path rust/Cargo.toml --all-targets`
  remains green after the compression primitive landed.
- PASS: `git diff --check` remains clean after this slice.

### Phase interpretation

- This slice still does **not** complete Phase 3.
- It does prove that Rust now owns these live writeback execution primitives:
  1. `prepare`
  2. `embed`
  3. `compress`
  4. vector `store`
  5. progress snapshot / pubsub writes
- The remaining main blockers are now even narrower:
  1. Python TaskIQ still owns dequeue / consumer ownership
  2. table-fill application / auto-fill orchestration still remain Python-owned

## Leader Phase 3 writeback consumer-ownership slice evidence (2026-03-26)

### Commands run (leader)

- `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py -q`
- `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py`
  `tests/unit/services/test_table_fill_autofill.py -q`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
- `cargo check --manifest-path rust/Cargo.toml --all-targets`
- `bash -n docker-entrypoint.sh scripts/dev-start-mac.sh`
  `scripts/dev-stop-mac.sh scripts/lib/dev-mac-common.sh`
- `git diff --check`

### Results summary (leader)

- PASS: Rust candidate-write enqueue no longer targets the default Python
  TaskIQ queue; it now uses a dedicated memory-writeback queue configured via
  `RUST_MEMORY_WRITEBACK_QUEUE_NAME`.
- PASS: Rust `blackbox-api-shell` now supports a narrow
  `BLACKBOX_RUST_ROLE=memory-writeback-worker` mode that blocks on the
  dedicated queue and runs unified
  `execute_memory_writeback(...)` for this domain only.
- PASS: Rust worker follow-up now explicitly re-enqueues a Python task
  `app.services.rag.writeback:memory_writeback_finalize_task` into the default
  TaskIQ queue only for the subset of statuses that still need Python
  table-fill semantics; terminal skipped/error statuses now close directly in
  the Rust worker without touching Python TaskIQ.
- PASS: Python now exposes `memory_writeback_finalize_task(...)`, which owns:
  - `auto_filling` progress
  - final result shaping for statuses that still require auto-fill follow-up
  - final `auto_fill` result payload
- PASS: finalize task preserves explicit old semantics:
  - skipped statuses go straight to `done/skipped`
  - `embedding_error` / `error` do not enter auto-fill
  - auto-fill failure surfaces as `partial_error`; no silent success
- PASS: focused backend regression is green:
  `cd backend && .venv/bin/pytest tests/unit/rag/test_writeback.py`
  `tests/unit/rag/test_compressor.py`
  `tests/unit/services/test_table_fill_autofill.py -q`
  with `23 passed`
- PASS: focused Rust regression is green:
  `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell -q`
  with `34 passed`
- PASS: `cargo check --manifest-path rust/Cargo.toml --all-targets`
  remains green after the worker/queue slice landed.
- PASS: control-plane shell syntax + diff hygiene remain green:
  `bash -n ...` and `git diff --check`

### Phase interpretation

- This slice advances Phase 3 materially but still does **not** complete it.
- It proves that Rust now owns the narrow memory-writeback consumer core:
  1. dedicated enqueue queue
  2. dequeue / worker execution
  3. unified writeback execute core
- Python still remains the owner for:
  1. table-fill application
  2. auto-fill orchestration
  3. final follow-up status shaping after Rust execute
- Interpretation update:
  - these Python-owned follow-up responsibilities are real, but
    `table-fill application / auto-fill orchestration` sits **outside** the
    currently approved Phase 3 allowed-domain boundary
  - the approved Phase 3 narrow slice is therefore materially implemented,
    while broader ownership expansion remains later-phase work

## Leader Phase 3 candidate-write contract confirmation (2026-03-26)

### Commands run (leader)

- `cd backend && .venv/bin/pytest tests/contracts/test_chat_sse_contracts.py -q`
  `-k 'basic_transcript_matches_fixture_under_candidate_write`
  `or memory_update_uses_candidate_write_lane'`

### Results summary (leader)

- PASS: candidate-write chat stream path still satisfies the basic SSE golden
  transcript under Rust-owned write-producing internals.
- PASS: candidate-write memory-update lane still emits the expected
  `memory_update` contract while using Rust enqueue for writeback.
- PASS: this provides fresh contract evidence that the currently approved
  Phase 3 allowed chat/message/token/writeback write-producing slice remains
  behaviorally aligned at the Python-visible SSE surface.

## Public auth gateway verification (operator checklist)

For repeatable steps to validate `/api/v1/auth/*` through `blackbox-gateway`
and `AUTH_API_UPSTREAM`, see
`docs/backend-rust/public-auth-gateway-verification.md`.

## Auth route-family retirement current evidence

Run
`python3 scripts/materialize_backend_rust_auth_hybrid_current.py`
to materialize `.omx/artifacts/auth-retirement-current/summary.json` for the
current auth end-state: `/api/v1/auth/*` stays on `AUTH_API_UPSTREAM` defaulting
to Rust, `rust/crates/api-shell/src/public_api/auth.rs` owns the public auth
handlers, and `backend/app/main.py` no longer mounts `auth.router`, so there is
no Python auth rollback target.

Run
`python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit`
to confirm `nginx.conf`, `docker-entrypoint.sh`,
`route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`,
`control-plane-rollback-runbook.md`, `auth-compat-gate-notes.md`, README, and
this verification map still agree on the Rust-owned auth route-family with no
Python auth rollback target.

This verification maps auth route-family retirement current truth only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove non-auth Python router retirement
- it does **not** prove storage/artifact handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Auth hybrid truth audit

Compatibility alias for the current auth route-family truth audit. The script
name remains `audit_backend_rust_auth_hybrid_truth.py` for older callers, but
its current success condition is Rust-owned `/api/v1/auth/*` with no mounted
Python auth rollback target, not the old Python-roll-backable hybrid state.

Run
`python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit`
to confirm `nginx.conf`, `docker-entrypoint.sh`,
`route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`,
`control-plane-rollback-runbook.md`, and `auth-compat-gate-notes.md` all keep
the auth route-family on `AUTH_API_UPSTREAM` while broader public `/api/`
stays on `DEFAULT_API_UPSTREAM`.

This verification maps auth hybrid truth audit compatibility only:

- current success condition is Rust-owned `/api/v1/auth/*` with no mounted
  Python auth rollback target
- it does **not** prove broad public `/api` cutover
- it does **not** prove non-auth Python router retirement
- it does **not** prove storage/artifact handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Approval/review blocker truth audit

Run
`python3 scripts/audit_backend_rust_approval_review_blocker_truth.py --artifacts-dir .omx/artifacts/approval-review-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md`,
`audit_backend_rust_phase_a_signoff_scaffolds.py`,
`audit_backend_rust_route_owner_artifact_readiness_truth.py`,
`audit_backend_rust_shadow_review_truth.py`,
`audit_backend_rust_storage_approval_readiness_truth.py`, plus the README and
verification summary layers still keep approval/review closure grounded as
Phase A scaffold, route-owner readiness, storage approval-readiness, and
shadow review pending-state truth only.

This verification maps approval/review blocker truth only:

- it does **not** prove external approver sign-off
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove external shadow review completion
- it does **not** prove live shadow enablement
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Reviewer-facing auth evidence audit

Run
`python3 scripts/audit_backend_rust_auth_review_evidence.py --artifacts-dir .omx/artifacts/auth-review-evidence-audit`
to confirm `route-owner-approval-packet-20260328.md` and
`phase5-decommission-blockers-20260329.md` name the compatibility audit
`audit_backend_rust_auth_hybrid_truth.py` as repo-backed Rust-owned auth
retirement evidence and explicitly record that no Python auth rollback target
is mounted.

This verification maps reviewer-facing auth evidence only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove non-auth Python router retirement
- it does **not** prove storage/artifact handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove live approver sign-off
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Auth-retirement blocker truth audit

Run
`python3 scripts/audit_backend_rust_auth_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/auth-retirement-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md`,
`audit_backend_rust_auth_hybrid_truth.py`, and
`audit_backend_rust_auth_review_evidence.py` plus the README and verification
summary layers record that the old auth-specific Python rollback blocker is
retired by current repo truth while broader Phase 5 blockers remain open.
The audit keeps reviewer-facing auth evidence and no Python auth rollback
target synchronized without implying any broader owner move.

This verification maps auth-retirement blocker truth only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove non-auth Python router retirement
- it does **not** prove storage/artifact handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Public backup-read gateway verification (operator checklist)

For repeatable steps to validate the narrow public backup-read GET family
through `blackbox-gateway` and `BACKUP_READ_API_UPSTREAM`, see
`docs/backend-rust/public-backup-read-gateway-verification.md`.

## Backup public-read hybrid truth audit

Run
`python3 scripts/audit_backend_rust_backup_public_read_hybrid_truth.py --artifacts-dir .omx/artifacts/backup-public-read-hybrid-truth-audit`
to confirm `nginx.conf`, `docker-entrypoint.sh`,
`route-owner-manifest-v0.md`, `public-backup-read-gateway-verification.md`,
`control-plane-rollback-runbook.md`, and
`backend/tests/integration/test_rust_public_backup_read_contract.py` still
agree on the narrow backup public-read/download/status GET-family boundary
rather than drifting into backup/export/restore write, restore/import runtime,
or storage/artifact ownership claims.

This verification maps backup public-read hybrid truth only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove backup/export/restore write ownership handoff
- it does **not** prove restore/import runtime closeout
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup public-read reviewer-facing evidence audit

Run
`python3 scripts/audit_backend_rust_backup_public_read_review_evidence.py --artifacts-dir .omx/artifacts/backup-public-read-review-evidence-audit`
to confirm `route-owner-approval-packet-20260328.md`,
`phase5-decommission-blockers-20260329.md`, and `docs/backend-rust/README.md`
still carry the repo-backed backup public-read hybrid truth as a narrow review
surface rather than narrating it as backup/export/restore write handoff,
restore/import runtime closeout, storage/artifact transfer, broad public
`/api` cutover, or Python retirement.

This verification maps reviewer-facing backup public-read evidence only:

- it does **not** prove backup/export/restore write ownership handoff
- it does **not** prove restore/import runtime closeout
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup public-read live rollback drill audit

Run
`python3 scripts/audit_backend_rust_backup_public_read_live_rollback.py --artifacts-dir .omx/artifacts/backup-public-read-live-rollback-audit`
to confirm `backup-public-read-live-rollback-drill-20260406.md`,
`route-owner-approval-packet-20260328.md`,
`phase5-decommission-blockers-20260329.md`,
`docs/backend-rust/public-backup-read-gateway-verification.md`, and
`docs/backend-rust/README.md` keep the recorded live rollback evidence grounded
as route-family-specific rollback/restore proof only.

This audit also keeps that rollback record scoped to the dedicated artifact-local
`blackbox-backup-read-rollback-drill` compose stack using
`compose-effective-baseline.env` / `compose-effective-rollback.env` at gateway
origin `http://127.0.0.1:4301`, distinct from the current
`blackbox-rust-drill` tmp cleanup probe.

This verification maps backup public-read live rollback evidence only:

- it does **not** prove backup/export/restore write ownership handoff
- it does **not** prove `GET /api/v1/data/export/{job_id}/download` / file-serving handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Gate B.5 release-proof verification

Run
`python3 scripts/audit_backend_rust_published_release_images.py --release-tag v0.2.9 --release-tag v0.2.11 --artifacts-dir .omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z`
to ground the published release image stop-line, then run
`python3 scripts/audit_backend_rust_gate_b5_release_proof.py --artifacts-dir .omx/artifacts/gate-b5-release-proof-audit`
to confirm the Gate B.5 summary docs still align with
`docs/backend-rust/deploy-unit-restart-drill-20260331.md` and
`docs/backend-rust/published-release-image-audit-20260401.md`.

This verification maps Gate B.5 release-proof evidence only:

- it does **not** prove a published-tag rollback rehearsal
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement
- it now proves the published release pair is ready and recorded for the
  auth-lane trio only, not broader public route-family handoff

That auth-lane conclusion must stay narrow. A newer artifact-worker-specific published-image audit now shows truthful published baseline/rollback coverage for `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags `v0.2.12` / `v0.2.13`, workflow success, and per-unit Docker manifests, and `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records image-tag rollback proof for those artifact-worker services. That release-pair closure still does not prove shipped-path Rust write ownership, Python stop-writing proof, or rollback discoverability after a real handoff.

## Deploy-unit restartability truth audit

Run
`python3 scripts/audit_backend_rust_deploy_unit_restartability_truth.py --artifacts-dir .omx/artifacts/deploy-unit-restartability-truth-audit`
to confirm `deploy-unit-restart-drill-20260331.md`,
`deploy-unit-inventory.md`, and `deploy-split-review.md` still keep the
recorded Gate B.5 drill grounded as service-scoped runtime-unit restartability
beneath the executable storage/artifact blocker decomposition plus local
distinct-image auth-lane follow-up only. The current deploy surface also
includes a `blackbox-rust-backup-worker` runtime target/service/release path,
but that is deploy plumbing only and does not close backup artifact ownership
or rollback-discoverability gates.

This verification maps deploy-unit restartability truth only:

- it does **not** prove a published-tag rollback rehearsal
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership transfer
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Phase A sign-off scaffold verification

Run
`python3 scripts/audit_backend_rust_phase_a_signoff_scaffolds.py --artifacts-dir .omx/artifacts/phase-a-signoff-scaffolds`
to confirm the route-owner packet, first shadow review packet, and job/storage
ADR metadata still keep pending approver fields explicit, including the storage
sign-off row’s cleanup-authority live field evidence, its current
`blackbox-rust-drill` tmp compose-stack scope, the same-stack degraded-at-probe
truth plus the later repaired live boot/repair context, the fresh healthy-at-
probe refresh, the current shared-storage visibility evidence, both
cleanup-authority audits, and the still-pending cleaner-handoff gating,
instead of drifting into approved-state narration.

This verification maps Phase A sign-off scaffolds only:

- it does **not** prove external approver sign-off
- it does **not** prove live shadow enablement
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Phase 5 blocker truth audit

Run
`python3 scripts/audit_backend_rust_phase5_blocker_truth.py --artifacts-dir .omx/artifacts/phase5-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md` still grounds the broad
public `/api` Rust-default ingress truth plus auth retirement,
approval/shadow-review, runtime/scheduler source-bound readiness, storage/artifact,
and broader expansion blockers in
`audit_backend_rust_broad_public_api_blocker_truth.py`,
`audit_backend_rust_auth_retirement_blocker_truth.py`,
`audit_backend_rust_auth_review_evidence.py`,
`audit_backend_rust_approval_review_blocker_truth.py`,
`audit_backend_rust_phase_a_signoff_scaffolds.py`, and
`audit_backend_rust_backup_public_read_review_evidence.py`,
`audit_backend_rust_memory_rebuild_phase_c_truth.py`,
`audit_backend_rust_backup_creation_cron_owner_truth.py`,
`audit_backend_rust_moments_diary_cron_owner_truth.py`,
`audit_backend_rust_table_fill_auto_fill_owner_truth.py`,
`audit_backend_rust_runtime_scheduler_blocker_truth.py`, and
`audit_backend_rust_storage_artifact_blocker_truth.py`, and
`audit_backend_rust_batch_a_live_candidate_selection.py`, and
`audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`, and
`audit_backend_rust_gate_b5_release_proof.py`, and
`audit_backend_rust_python_retirement_blocker_truth.py`, while keeping the same-stack
repaired cleanup live boot/repair operational context plus the fresh
healthy-at-probe refresh plus the current shared-storage visibility
evidence explicit as operational context only beneath the storage/artifact blocker
chain, while also keeping export-first candidate-selection and live-writer-feasibility
truth explicit beneath that same storage/artifact blocker chain, and while keeping the
runtime/scheduler handoff explicit as source-bound Rust-default readiness
through the G100 scheduler_owner / worker_owner current packets. The audit can
also surface `phase5_current_partial_progress` with
`phase5_completion_truth_ready=true`,
`phase_e_g_current_partial_progress_ready=true`,
`remaining_flow_plan_current_partial_progress_ready=true`,
`full_replacement_current_plan_partial_progress_ready=true`,
`full_replacement_current_plan_truth_ready=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`broad_api_readiness_gate_truth_ready=true`,
`phase_f_broad_cutover_ready=true`,
`leader_only_f3_cutover_allowed_now=true`, and
`phase_e_g_gap_closure_still_blocked=true` as approval-first planning truth
only plus bounded
runtime/storage/route-family prep context only while broad public `/api`
completion beyond ingress default, storage/artifact ownership handoff, and
Python retirement still blocked.

This verification maps Phase 5 blocker truth only:

- it does **not** prove Phase 5 decommission
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove external approver sign-off
- it does **not** prove Python retirement

## Runtime/scheduler blocker truth audit

Run
`python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md`,
`audit_backend_rust_memory_rebuild_phase_c_truth.py`,
`audit_backend_rust_backup_creation_cron_owner_truth.py`,
`audit_backend_rust_moments_diary_cron_owner_truth.py`,
`audit_backend_rust_table_fill_auto_fill_owner_truth.py`, plus the README and
verification summary layers still keep the job-runtime/scheduler blocker
wording synchronized as top-level aggregated blocker consistency only: the
landed Phase C memory/internal read parity slices plus backup creation / cron, moments/diary
cron, and table-fill / auto-fill remain explicit still-Python-owned
runtime/scheduler stop lines.

This verification maps runtime/scheduler blocker truth only:

- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove backup runtime migration to Rust
- it does **not** prove moments/diary cron runtime migration to Rust
- it does **not** prove Rust table-fill / auto-fill orchestration migration
- it does **not** directly prove live runtime ownership in broker, scheduler, or worker implementation files
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Runtime job queue contract truth audit

Run
`python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit`
to confirm `runtime_job_queue_contracts.rs`,
`runtime_job_queue_contracts_probe.rs`,
`runtime_job_queue_contracts.json`, reliable_queue.rs, scheduler_lock.rs, scheduler_lock_redis.rs, error_log_cleanup_plan.rs, error_log_cleanup_handoff_evidence.rs, worker_owner_flip_guard.rs, worker_handoff_evidence.rs, memory_rebuild_table_fill_handoff_evidence.rs, scheduler_handoff_evidence.rs, moments_diary_worker_contracts.rs, `candidate_write.rs`,
`backend/app/taskiq_broker.py`, `backend/app/taskiq_scheduler.py`,
`backend/app/routers/memory.py`, `backend/app/routers/backup.py`,
`backend/app/routers/admin.py`, `backend/app/services/rust_candidate_write.py`,
`backend/app/routers/moments.py`, `backend/app/services/backup_restore.py`, Python cron/task modules, the Rust API parity surface, README, and verification
summary still expose the current Phase 2 queue/task-name/idempotency/retry/visibility/dead-letter/rollback contract plus in-flight rollback policy and dual-completion stop-lines. The `runtime_job_queue_contracts_probe.rs` binary round-trips the typed Rust `RuntimeJobQueueContracts` payload and supports compact machine-readable JSON for evidence capture while remaining below runtime/scheduler handoff.
The reliable queue scaffold remains Phase 2 prep only, with a Redis reliable-queue adapter candidate now materializing ready/processing/dead-letter queue names plus available_at_epoch_ms-gated Lua claim, LREM ack, LPUSH retry/dead-letter plans, claim-cycle summaries that report the expired requeue batch before the next claim, a processing-deadline sorted-set index cleared on ack/retry/dead-letter, expired processing-payload requeue primitives including bounded batch drain, read-only depth snapshots for ready/processing/dead-letter/deadline lanes, and invalid-processing raw-payload dead-letter diagnostics below production worker adoption. The scheduler lock Redis adapter remains Phase 2 prep only and now materializes an owner-checked scheduler lock release plan that reads the current Redis owner and deletes the lock only when it still matches the acquired lease owner. The worker owner-flip guard is Phase 2 prep only and requires Rust worker readiness, reliable queue or visibility-timeout readiness, retry/dead-letter policy, Python old-consumer shutdown proof, queue drain observation, no-dual-consumer evidence, status closeout parity, in-flight rollback policy, and Python rollback target verification before any worker owner adoption. The error-log cleanup handoff evidence packet and worker handoff evidence packet are Phase 2 decision evidence only and requires ready/processing/processing-deadline/dead-letter/old-owner queue observation plus expired-processing requeue / claim-cycle evidence and no-dual-consumer evidence before any owner flip decision. The scheduler handoff evidence packet is Phase 2 decision evidence only and requires job-semantics approval evidence, live scheduler uniqueness observation with Redis SET PX NX acquisition plus duplicate-probe owner evidence and owner-checked release evidence, Python old-emitter shutdown evidence, no-dual-scheduler observation bound to the same schedule key and lock key, rollback behavior, in-flight duplicate policy, and rollback-target evidence before any backup/moments/diary Rust scheduler owner adoption. moments/diary worker contracts are Phase 2 prep only and materialize rust-moments-worker / rust-diary-worker envelopes plus reliable-queue message shapes, claim-inspection envelope validation, claim-result ack/retry/dead-letter plans, and claim-cycle expired-requeue inspection for rust.moments.publish.execute, rust.moments.ai_reply.execute, and rust.diary.generate.execute without enqueueing, worker execution, Redis claim/ack/retry/dead-letter mutation, LLM generation, AIMoment/AIMomentInteraction/AIDiaryEntry mutation ownership, Python worker shutdown, or scheduler/runtime ownership transfer. The separate `moments-diary-worker-claim-once` role is a Phase 2 candidate worker drill only: it is gated by candidate_write, `PYTHON_MOMENTS_WORKER_ENABLED=false`, `PYTHON_DIARY_WORKER_ENABLED=false`, and `RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED=true`, uses `BLACKBOX_RUST_WORKER_OWNER_ID` plus `RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES`, targets configured ready/processing/processing-deadline/dead-letter queues, requeues expired processing payloads and claims at most one ready payload per moments/diary lane for claim-cycle inspection summaries, and remains without ack/retry/dead-letter, LLM calls, AIMoment/AIMomentInteraction/AIDiaryEntry writes, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broadening /api, or Python retirement. The separate `maintenance-error-log-cleanup-worker-claim-once` role is a Phase 2 candidate worker drill only: it is gated by candidate_write, `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false`, and `RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true`, uses `BLACKBOX_RUST_WORKER_OWNER_ID` plus `RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES`, targets configured ready/processing/processing-deadline/dead-letter maintenance cleanup queues, requeues expired processing payloads and claims at most one ready Rust maintenance error-log cleanup envelope for inspection only, and remains without SQL deletes, ack/retry/dead-letter mutation, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broadening `/api`, or Python retirement. The separate `maintenance-error-log-cleanup-worker-dispose-once` role is a Phase 2 candidate worker disposition drill only: it is gated by candidate_write, `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=false`, and `RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true`, uses `BLACKBOX_RUST_WORKER_OWNER_ID` plus `RUST_ERROR_LOG_CLEANUP_WORKER_MAX_EXPIRED_REQUEUES`, targets configured ready/processing/processing-deadline/dead-letter maintenance cleanup queues, requeues expired processing payloads, claims at most one ready Rust maintenance error-log cleanup envelope, and records a deterministic execution-unavailable failure through retry/dead-letter mutation without SQL deletes or success ack, Python worker shutdown proof, no-dual-consumer production proof, broad admin ownership, scheduler ownership transfer, broadening `/api`, or Python retirement. The separate `moments-diary-worker-dispose-once` role is a Phase 2 candidate worker disposition drill only: it is gated by candidate_write, `PYTHON_MOMENTS_WORKER_ENABLED=false`, `PYTHON_DIARY_WORKER_ENABLED=false`, and `RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=true`, shares `BLACKBOX_RUST_WORKER_OWNER_ID` plus `RUST_MOMENTS_DIARY_WORKER_MAX_EXPIRED_REQUEUES`, targets configured ready/processing/processing-deadline/dead-letter queues, requeues expired processing payloads, claims at most one ready payload per moments/diary lane, and records a deterministic execution-unavailable failure through retry/dead-letter mutation without success ack, LLM calls, AIMoment/AIMomentInteraction/AIDiaryEntry writes, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broadening /api, or Python retirement. `.env.example` and `.env.dev.example` now expose RUST_MOMENTS_QUEUE_NAME, RUST_MOMENTS_DEAD_LETTER_QUEUE_NAME, RUST_DIARY_QUEUE_NAME, and RUST_DIARY_DEAD_LETTER_QUEUE_NAME so runtime metrics/config can observe those contract queues and the claim/disposition drill lanes without claiming moments/diary worker handoff. The export/backup/restore artifact workers and maintenance cleanup worker now materialize processing-deadline lease indexes, clear them on ack/retry/dead-letter paths, and requeue one expired processing payload before each blocking claim, while still stopping below live old-consumer shutdown, no-dual-consumer proof, queue-drain proof, and worker owner transfer. The error-log cleanup now has a Rust trigger/worker candidate path with processing-queue ack and retry/dead-letter queue materialization, candidate_write admin cleanup trigger delegates to Rust public cleanup route, candidate_write mode now skips Python cleanup worker deletion before opening a database session, while Python TaskIQ cleanup emitter fallback is opt-in rollback only, `PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned memory writeback execute consumer, `PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned due auto-fill finalize closeout, `PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned vectors-only memory rebuild worker, `PYTHON_MEMORY_REBUILD_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned table_fill/all memory rebuild worker, `PYTHON_MEMORY_REBUILD_EMITTER_ENABLED` provides a default-on future stop-writing control surface for Python memory rebuild emitters in the memory rebuild API and backup/restore vector-rebuild follow-up path, `PYTHON_BACKUP_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned backup artifact worker, `PYTHON_EXPORT_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned export artifact worker, and `PYTHON_RESTORE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned restore artifact worker, `PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED` provides a default-on future stop-writing control surface for Python backup/export/restore emitters before Python `AsyncJob` creation / TaskIQ enqueue, `PYTHON_MOMENTS_EMITTER_ENABLED` provides a default-on future stop-writing control surface for the moment comment AI-reply enqueue path, `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Python cleanup worker, and `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` now defaults off as opt-in rollback compatibility for the Python admin error-log cleanup emitter while real queue-drain, no-dual-consumer, and live operational promotion proof remain open.
The memory rebuild table_fill/all handoff evidence packet is source-bound current evidence for the Rust-owned table_fill/all default lane and records table-fill runtime parity evidence, finalize/token follow-up evidence, Python old-emitter shutdown evidence, queue partition observation, no-dual-consumer observation, in-flight rollback policy, and opt-in Python rollback target evidence without broadening scheduler/runtime, storage/artifact, public memory route, auto_fill_if_due, broad /api, or Python-retirement claims.
The cleanup handoff evidence packet is Phase 3 decision evidence only and the
candidate-write-only `/_internal/candidate-write/cleanup/handoff/evaluate`
route requires Rust write/discover proof and old-owner stop-writing proof for
backup, export, restore, and upload/media/generated-image artifact classes,
old-cleaner disablement proof, rollback discoverability after a real handoff,
and external storage sign-off before any cleanup authority transfer. It is not
a cleanup executor and does not disable Python cleanup, flip route-owner
manifest storage fields, complete storage/artifact handoff, broaden `/api`, or
retire Python.
`PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` provide default-on future stop-consuming control surfaces for Python moments publish/AI-reply and diary generation workers without proving worker shutdown.
The contract keeps Rust memory-writeback, vectors-only memory rebuild, export,
backup, moments/diary worker-contract, and maintenance cleanup worker queues distinct from the still-Python TaskIQ runtime domains, records drain/fail/requeue in-flight rollback policy for every domain, and marks dual-completion windows as forbidden contract state rather than live shutdown proof. `GET /runtime/metrics` now exposes read-only queue/processing/processing-deadline/dead-letter observations for the Rust memory-writeback, memory-rebuild, export, backup, moments, diary, maintenance cleanup, and shared Python TaskIQ queue names plus read-only scheduler-lock target observations for backup/moments/diary cron lease keys and Python runtime gate requested-state observations for worker, cron, and emitter gates, with `redis_not_configured` / `redis_error` statuses when live Redis depths or scheduler locks cannot be observed. The export/backup/restore artifact workers and maintenance cleanup worker now carry candidate
3-attempt retry/dead-letter envelope materialization plus processing-deadline
lease-index materialization/cleanup and one-expired-payload pre-claim requeue,
while still stopping below live operational promotion:
restore trigger now defaults to Rust `rust.restore.execute` through `RUST_RESTORE_EXECUTOR_ENABLED=true`;
Python `restore_user_task` remains opt-in rollback compatibility through `PYTHON_RESTORE_WORKER_ENABLED=true`,
and the Rust restore-worker default path emits `rust.restore.execute` into `rust-restore-artifact`; Python TaskIQ scheduler still owns
diary/moments/full cron evaluation, Rust vectors-mode and table_fill/all memory rebuild now default to Rust with Python rollback opt-in, and maintenance cleanup still needs live queue-drain / no-dual-consumer production evidence before broader owner-transfer claims.

Focused probe verification:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin runtime_job_queue_contracts_probe -- --nocapture`
- `cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin runtime_job_queue_contracts_probe -- --compact`

This verification maps runtime job queue contract truth only:

- it records `runtime_job_queue_contracts_probe.rs` typed/compact JSON serialization; it does **not** prove runtime/scheduler handoff, production queue wiring, live old-consumer shutdown, or Python retirement
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove restore storage/artifact ownership handoff
- it does **not** prove diary/moments scheduler owner transfer
- it does **not** prove auto_fill_if_due broad orchestration
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove production reliable-queue runtime integration
- it records Redis reliable-queue adapter claim/ack/retry/dead-letter plan shapes; it does **not** wire that adapter to production workers, replace current BRPOP/ListQueueBroker paths, prove live old-consumer drain, or retire TaskIQ/Python
- it does **not** prove production scheduler lock integration
- it records an owner-checked scheduler lock release plan shape; it does **not** prove production scheduler lock release integration
- it records worker owner-flip guard preconditions; it does **not** prove worker owner transfer, Python old-consumer shutdown, queue-drain proof, reliable-queue adapter production wiring, or live worker handoff
- it records error-log cleanup handoff evidence packet and worker handoff evidence packet shape; it does **not** prove worker handoff evidence completion, live old-owner shutdown, live queue drain, or no-dual-consumer production observation
- it records memory rebuild table_fill/all handoff evidence as source-bound current evidence for the Rust-owned table_fill/all default lane; it does **not** prove broad runtime/scheduler handoff from memory rebuild table_fill/all evidence, live old-emitter shutdown beyond source-bound evidence, or no-dual-consumer production observation
- it records scheduler handoff evidence packet shape, including Redis SET PX NX acquisition plus duplicate-probe owner evidence requirements for live uniqueness; it does **not** prove scheduler handoff evidence completion, live old-emitter shutdown, or same-schedule no-dual-scheduler production observation
- it records cleanup handoff evidence packet shape; it does **not** prove cleanup handoff evidence completion, old-cleaner disablement, rollback discoverability after real handoff, external storage sign-off, storage/artifact ownership handoff, or Python retirement
- it records per-domain in-flight rollback policy and forbidden dual-completion windows; it does **not** prove live drain, failover, requeue, or old-consumer shutdown execution
- it records runtime queue/processing/processing-deadline/dead-letter metric fields and queue names; it does **not** prove Python TaskIQ shutdown, old-consumer drain, live retry/drain drills, or production reliable-queue runtime integration
- it records runtime scheduler-lock metric fields and lock-key patterns for backup/moments/diary cron; it does **not** prove Python TaskIQ scheduler shutdown, live duplicate-suppression under production cron, old-emitter shutdown, or scheduler handoff
- it records Python runtime gate requested-state fields for worker/cron/emitter gates; it does **not** prove containers are stopped, queues are drained, old consumers are shut down, old emitters are shut down, or Python retirement
- it records that `PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED` defaults off as opt-in rollback compatibility for the Rust-owned memory writeback execute consumer, while `PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned due auto-fill finalize closeout; it does **not** prove broad runtime/scheduler handoff, auto_fill_if_due broad orchestration, storage/artifact handoff, or Python retirement
- it does **not** prove broad auto_fill_if_due orchestration from the Rust-owned memory writeback due-case finalize closeout
- it records that `PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED` defaults off as opt-in rollback compatibility for the Rust-owned vectors-only memory rebuild worker; it does **not** prove memory rebuild table-fill/all Python worker shutdown, live queue-drain proof, or Python retirement
- it records that `PYTHON_MEMORY_REBUILD_WORKER_ENABLED` defaults off as opt-in rollback compatibility for the Rust-owned table_fill/all memory rebuild worker; it does **not** prove memory rebuild table-fill/all Python worker shutdown
- it records that `PYTHON_MEMORY_REBUILD_EMITTER_ENABLED` defaults on and can skip Python memory rebuild emitters before AsyncJob creation / TaskIQ enqueue when explicitly disabled; it does **not** prove memory rebuild emitter shutdown
- it records that `PYTHON_BACKUP_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned backup artifact worker
- it records that `PYTHON_EXPORT_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned export artifact worker
- it records that `PYTHON_RESTORE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility for the Rust-owned restore artifact worker; it does **not** prove backup/export/restore broad worker shutdown
- it records that `RUST_RESTORE_EXECUTOR_ENABLED` now defaults on so exact-match restore triggers enqueue `rust.restore.execute` into `rust-restore-artifact`
- it records that `PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED` defaults on and can skip Python backup/export/restore emitters before AsyncJob creation / TaskIQ enqueue when explicitly disabled; it does **not** prove backup/export/restore emitter shutdown
- it records that `PYTHON_MOMENTS_EMITTER_ENABLED` defaults on and can skip the moment comment AI-reply enqueue path when explicitly disabled; it does **not** prove moment comment AI-reply emitter shutdown
- it records that `PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED` now defaults off and only re-enables the Python cleanup worker as opt-in rollback compatibility, and candidate_write mode can skip Python cleanup worker deletion before opening a database session; it does **not** prove live queue drain or no-dual-consumer production state
- it records that `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` now defaults off and only re-enables the Python admin error-log cleanup emitter as opt-in rollback compatibility; Python TaskIQ cleanup emitter fallback remains opt-in rollback only; it does **not** prove live emitter shutdown beyond this default-off compatibility gate
- it does **not** prove error-log cleanup Python worker shutdown
- it does **not** prove error-log cleanup emitter shutdown
- it records moments/diary worker contract envelopes, reliable-queue message shapes, idempotency keys, retry/dead-letter, and closeout owner requirements; it does **not** prove enqueueing, worker execution, LLM generation, AIMoment/AIMomentInteraction/AIDiaryEntry mutation ownership, Python worker shutdown, or scheduler/runtime ownership transfer
- it records gated `moments-diary-worker-claim-once` claim-cycle inspection for configured Rust moments/diary queues; it does **not** prove ack/retry/dead-letter mutation, LLM generation, AIMoment/AIMomentInteraction/AIDiaryEntry writes, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broad `/api` cutover, or Python retirement
- it records gated `maintenance-error-log-cleanup-worker-claim-once` claim inspection for the Rust maintenance cleanup queue with `RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED=true`; it does **not** execute SQL deletes, ack/retry/dead-letter mutation, prove Python worker shutdown, prove no-dual-consumer production state, transfer broad admin ownership, transfer scheduler ownership, broaden `/api`, or retire Python
- it records gated `maintenance-error-log-cleanup-worker-dispose-once` execution-unavailable failure disposition code for the Rust maintenance cleanup queue with `RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED=true`; it is limited to the candidate drill path and does **not** execute SQL deletes, success ack, prove Python worker shutdown, prove no-dual-consumer production state, transfer broad admin ownership, transfer scheduler ownership, broaden `/api`, or retire Python
- it records gated `moments-diary-worker-dispose-once` execution-unavailable failure disposition code for configured Rust moments/diary queues with `RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED=true`; it is limited to the candidate drill path and does **not** prove live Redis disposition, LLM generation, AIMoment/AIMomentInteraction/AIDiaryEntry writes, Python worker shutdown proof, no-dual-consumer production proof, scheduler/runtime ownership transfer, broad `/api` cutover, or Python retirement
- it records that `PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` default on and can skip Python moments publish/AI-reply and diary generation workers when explicitly disabled; it does **not** prove moments/diary Python worker shutdown
- it does **not** prove error-log cleanup handoff evidence completion, does **not** prove production export/backup/error-log cleanup stop-consuming
- it does **not** prove live Redis duplicate-suppression proof under production cron
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore no-dual-consumer migration evidence

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_no_dual_consumer_truth.py --artifacts-dir .omx/artifacts/restore-no-dual-consumer-truth`

Result:

- PASS: `RUST_RESTORE_EXECUTOR_ENABLED` now defaults on so exact restore triggers enqueue `rust.restore.execute` into `rust-restore-artifact` by default.
- PASS: `PYTHON_RESTORE_WORKER_ENABLED` now defaults off as opt-in rollback compatibility, and `test_restore_worker_disabled_skips_without_database` proves the `python_restore_worker_disabled` old-consumer shutdown guard short-circuits before `async_session()` and before `restore_from_backup(...)`. This is unit-level guard evidence only.
- PASS: the Rust restore trigger job-emitter and runtime queue contract keep
  `restore_start` / `restore_user_task` no-dual-consumer ownership explicit:
  `runtime_job_queue_contracts.rs` records `consumer_owner`,
  `dual_completion_window`, and rollback policy for the Python rollback-only runtime queue and Rust default restore queue.
- PASS: `storage_artifact_handoff_contracts.rs` keeps
  `restore_executor_live_handoff_evidence`,
  `python_old_restore_consumer_shutdown_proof`,
  `queue_drain_no_dual_consumer_observation`, and stage/rollback gates open.

This verification maps restore no-dual-consumer guard and default-runtime truth only:

- it records the default restore trigger/worker path as Rust via `RUST_RESTORE_EXECUTOR_ENABLED=true` and `rust.restore.execute`
- it records Python `restore_user_task` as default-disabled opt-in rollback compatibility
- it does **not** prove restore/import storage/artifact ownership handoff
- it does **not** prove backup/export/restore emitter shutdown
- it does **not** prove scheduler handoff
- it does **not** prove broad `/api` cutover
- it does **not** prove Python retirement
- it does **not** prove live queue-drain/no-dual observation for an already running deployment

## Restore handoff evidence proof-gate

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_handoff_evidence_truth.py --artifacts-dir .omx/artifacts/restore-handoff-evidence-truth-audit`

Result:

- PASS: `restore_handoff_evidence_packet_ready` and
  `restore_specific_handoff_evaluator_ready` are true only for the
  packet/proof-gate shape. `restore_handoff_evidence.rs`,
  `worker_handoff_evidence.rs`, and `worker_owner_flip_guard.rs` support the
  `restore_executor` domain and require Rust runtime evidence, reliable queue
  or visibility-timeout evidence, retry/dead-letter policy, Python
  old-consumer shutdown proof, queue drain/no-dual-consumer observation, status
  closeout parity, in-flight rollback policy, rollback-target evidence,
  stage-and-swap parity, import/restore closeout handoff, uploads extraction
  owner transfer, rollback after Rust restore effects, external storage
  sign-off, and route-owner manifest storage flip evidence before any owner
  flip decision.
- PASS: `restore_stage_swap_parity_truth_ready` now feeds this handoff packet
  as bounded proof-gate evidence: `stage_and_swap_parity_plan_ready=true` while
  `stage_and_swap_parity_ready=false`. This keeps the stage/swap parity packet
  available to restore handoff evaluation without turning it into live uploads
  extraction owner transfer.
- PASS: `restore_worker_runtime_unit_ready` records repo-side runnable restore
  worker unit evidence: `blackbox-rust-restore-worker` uses the
  `rust-restore-worker-runtime` Docker target, the entrypoint maps that runtime
  role to `BLACKBOX_RUST_ROLE=restore-worker`, and `main.rs` routes that binary
  role to `run_restore_worker`.
- PASS: `restore_executor_live_handoff_ready`,
  `python_old_restore_consumer_shutdown_proof_ready`,
  `queue_drain_no_dual_consumer_observation_ready`,
  `restore_runtime_handoff_ready`, `storage_artifact_handoff_ready`, and
  `python_retirement_ready` remain false.

This verification maps restore handoff evidence packet readiness only:

- it does **not** prove live old-consumer shutdown
- it does **not** prove queue drain/no-dual-consumer production observation
- it does **not** prove restore runtime handoff
- it does **not** prove restore/import closeout handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Restore stage-and-swap parity proof-gate

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_stage_swap_parity_truth.py --artifacts-dir .omx/artifacts/restore-stage-swap-parity-truth-audit`

Result:

- PASS: `restore_stage_swap_parity_truth_ready` records a stage/swap parity
  packet only. Rust `stage_restore_upload_files` validates archive readability,
  required `data.json`, and upload entry safety before touching scratch or
  uploads directories; it stages files under a canonical scratch root, swaps
  through request-scoped backup dirs, restores old uploads on unpack/swap
  failure, and keeps staged uploads visible even when best-effort backup
  cleanup fails.
- PASS: the internal `/_internal/candidate-write/restore/upload-stage` and
  `/_internal/candidate-write/restore/import-upload-stage` routes scope archive,
  stage, and backup paths by `user_id` plus `filename`, guard restore/import
  archive basenames before staging, and echo `user_id`/`filename` with
  `staged_files` plus `replaced_existing_uploads`.
- PASS: Python candidate-write and restore runtime code validates response
  shape, `user_id`/`filename` identity, staged file set, replacement flag, and
  staged-file visibility under the Python uploads directory before skipping
  fallback upload extraction. Invalid payloads, identity mismatch, drift,
  invisible files, and candidate failures fall back to Python upload extraction.
- PASS: restore runtime execute response preserves `staged_upload_files` plus
  `replaced_existing_uploads` from Rust `stage_restore_upload_files`, giving
  rollback-after-Rust-effects drills concrete upload-stage effect input without
  claiming a live owner transfer.
- PASS: `stage_and_swap_parity_plan_ready=true` while
  `stage_and_swap_parity_ready=false`,
  `uploads_extraction_owner_transfer_ready=false`,
  `rollback_after_rust_restore_effects_ready=false`,
  `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`, and `python_retirement_ready=false`.

This verification maps stage-and-swap parity planning only:

- it does **not** prove live uploads extraction owner transfer
- it does **not** prove restore runtime ownership handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore closeout plan parity proof-gate

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py --artifacts-dir .omx/artifacts/restore-closeout-plan-parity-truth-audit`

Result:

- PASS: `restore_closeout_plan_parity_truth_ready` records a non-mutating
  closeout plan parity packet only. Rust `restore_closeout_plan.rs` previews
  completed/failed AsyncJob closeout shape, failed error-message truncation, and
  restoring-to-active user status reset with `user_id`/`job_id` echo. The
  internal `/_internal/candidate-write/restore/closeout-plan` route exposes
  that shape without updating AsyncJob or User rows.
- PASS: Rust restore runtime completion path now uses the same
  `restore_closeout_plan.rs` planner before updating AsyncJob/user status, so
  the live Rust code path and the non-mutating candidate-write route share one
  closeout shape. This is still below owner-transfer evidence.
- PASS: Python `_validate_candidate_restore_closeout_plan` requires exact
  `user_id`/`job_id` identity, status reset values, and success/failure
  `job_closeout` shape before `_apply_restore_job_closeout` may use the
  candidate plan. Invalid or unavailable candidate plans fall back to Python
  restore closeout.
- PASS: `restore_status_closeout_parity_plan_ready=true` while
  `restore_status_closeout_parity_ready=false`,
  `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`, and `python_retirement_ready=false`.

This verification maps closeout plan parity only:

- it does **not** prove live restore/import status closeout handoff
- it does **not** prove restore runtime ownership handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore rollback policy proof-gate

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_rollback_policy_truth.py --artifacts-dir .omx/artifacts/restore-rollback-policy-truth-audit`

Result:

- PASS: `restore_rollback_policy_truth_ready` records a restore rollback
  policy packet only. The runtime contracts for
  `restore_trigger_to_python_taskiq` and `restore_artifact_execute` keep Python
  as rollback target and require drain/dead-letter behavior before widening
  restore executor ownership.
- PASS: `worker_owner_flip_guard.rs` requires in-flight rollback policy and
  rollback-target verification before the `restore_executor` domain can be
  owner-flipped, and `restore_handoff_evidence.rs` still requires
  rollback-after-Rust-effects evidence before restore runtime or storage
  ownership transfer.
- PASS: the restore trigger rollback runbook is route-specific: it rolls the
  exact restore trigger back to Python, keeps `DEFAULT_API_UPSTREAM` unchanged,
  and keeps import, restore worker/runtime closeout, archive/import execution,
  upload extraction, and storage/artifact ownership framed as Python-owned.
- PASS: `restore_after_effects_input_evidence_ready=true`; the restore execute
  response and closeout path preserve staged upload effect inputs for a future
  rollback-after-Rust-effects drill.
- PASS: `restore_in_flight_rollback_policy_plan_ready=true` while
  `restore_in_flight_rollback_policy_ready=false`,
  `rollback_after_rust_restore_effects_ready=false`,
  `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`, and `python_retirement_ready=false`.

This verification maps rollback policy planning only:

- it does **not** prove live rollback-after-Rust-effects evidence
- it does **not** prove restore runtime ownership handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore runtime live probe harness

Fresh verification command:

- `python3 scripts/run_backend_rust_restore_handoff_runtime_probe.py --compose-project blackbox-rust-drill --artifacts-dir /tmp/bb-progress-audits-now/restore-runtime-probe`
- `python3 scripts/prepare_backend_rust_tmp_drill_stack.py --artifacts-dir /tmp/bb-restore-handoff-prep-entrypoint-probe --rust-runtime-mode candidate_write --include-rust-artifact-worker-mounts --enable-rust-restore-executor --disable-python-restore-worker --emit-resolved-compose-storage-visibility --service-image blackbox-rust-restore-worker=local/blackbox-rust-restore-worker:entrypoint-probe`
- `docker compose -p blackbox-rust-drill --env-file /tmp/blackbox-rust-drill.env -f docker-compose.yml -f /tmp/blackbox-rust-drill.override.yml up -d blackbox-worker blackbox-rust-restore-worker`
- `python3 scripts/run_backend_rust_restore_handoff_runtime_probe.py --artifacts-dir /tmp/bb-restore-runtime-probe-entrypoint-image`

Result from the current live `blackbox-rust-drill` stack:

- PASS: the probe is executable and records Docker/Redis observation without
  executing restore/import work.
- PASS: `taskiq` and `rust-restore-artifact` queue depths were observable at
  depth `0`.
- PASS: after preparing the selected local drill env with
  `RUST_RESTORE_EXECUTOR_ENABLED=true` and `PYTHON_RESTORE_WORKER_ENABLED=false`,
  and using the local `local/blackbox-rust-restore-worker:entrypoint-probe`
  image wrapper, the live probe recorded `restore_worker_container_ready=true`,
  `python_old_restore_consumer_shutdown_proof_ready=true`,
  `queue_drain_no_dual_consumer_observation_ready=true`, and
  `restore_executor_live_handoff_ready=true`.
- NOTE: the `entrypoint-probe` image is a local wrapper around the Rust API
  binary with the restore-worker label/role env; this is not a published
  official restore-worker image proof.

This verification maps live observation readiness only:

- it does **not** execute restore/import work
- it does **not** prove status closeout parity
- it does **not** prove rollback after Rust restore effects
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove the published restore-worker image target
- it does **not** prove Python retirement

## Phase E current evidence packet materializer

Fresh verification command:

- `python3 scripts/materialize_backend_rust_phase_e_current_packets.py --restore-handoff-summary .omx/artifacts/current-packet-source-restore-handoff-20260602 --restore-live-probe-summary .omx/artifacts/restore-runtime-live-probe-current --media-owner-summary .omx/artifacts/current-packet-source-media-owner-20260602 --broad-api-summary .omx/artifacts/current-packet-source-broad-api-20260602 --public-route-family-summary .omx/artifacts/current-packet-source-public-route-family-20260602 --route-owner-schema-summary .omx/artifacts/current-packet-source-route-owner-schema-20260602 --storage-artifact-blocker-summary .omx/artifacts/current-packet-source-storage-artifact-20260602`
- `python3 scripts/audit_backend_rust_restore_handoff_evidence_truth.py --artifacts-dir .omx/artifacts/current-packet-after-materialize-restore-handoff-20260602`
- `python3 scripts/audit_backend_rust_media_owner_truth.py --artifacts-dir .omx/artifacts/current-packet-after-materialize-media-owner-20260602`
- `python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir .omx/artifacts/current-packet-after-materialize-cleanup-missing-20260602`
- `python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/current-packet-after-materialize-phase5-20260602`

Result:

- PASS: the materializer recreates the ignored fixed current packet inputs
  `.omx/artifacts/restore-handoff-current/summary.json` and
  `.omx/artifacts/media-current/summary.json` from fresh source summaries rather
  than committing runtime `.omx` state.
- PASS: `restore_handoff_evidence_current_ready=true` only after packet,
  restore-worker runtime unit, live probe observation, stage/swap plan,
  dependency-chain, and restore non-claim evidence refs are present.
- PASS: `media_current_ready=true` only after metadata-list exception,
  candidate_write helper boundary, route-family/storage boundary,
  dependency-chain, and media non-claim evidence refs are present.
- PASS: the downstream cleanup missing-primitives audit still keeps the global
  cleanup proof runner unsupported and still reports missing new-owner writes,
  old-owner stop-writing, old cleanup disablement, real rollback
  discoverability, and external sign-off.
- PASS: Phase 5 completion readiness remains false for broad public `/api`,
  auth retirement, runtime/scheduler handoff, storage/artifact handoff,
  approval/review closure, and Python retirement.

This verification maps fixed current evidence packet materialization only:

- it does **not** prove restore/import execution
- it does **not** prove restore runtime handoff
- it does **not** prove media generated-image/runtime handoff
- it does **not** prove media auto-tag/Vision side-effect ownership
- it does **not** prove broad storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore worker repo-target build probe

Fresh verification commands:

- `python3 scripts/run_backend_rust_restore_worker_repo_target_probe.py --artifacts-dir .omx/artifacts/restore-worker-repo-target-live-probe`
- `docker manifest inspect rust:1.90-slim`
- `docker build --build-arg RUST_BUILDER_IMAGE=rust:1.90-slim --target rust-restore-worker-runtime -t local/blackbox-rust-restore-worker:repo-target-probe .`
- `python3 scripts/prepare_backend_rust_tmp_drill_stack.py --artifacts-dir /tmp/bb-restore-handoff-prep-repo-target-blocked --rust-runtime-mode candidate_write --include-rust-artifact-worker-mounts --enable-rust-restore-executor --disable-python-restore-worker --emit-resolved-compose-storage-visibility --service-image blackbox-rust-restore-worker=local/blackbox-rust-restore-worker:repo-target-probe`
- `docker compose -p blackbox-rust-drill --env-file /tmp/blackbox-rust-drill.env -f docker-compose.yml -f /tmp/blackbox-rust-drill.override.yml up -d blackbox-worker blackbox-rust-restore-worker`
- `python3 scripts/audit_backend_rust_restore_worker_repo_target_probe_truth.py --artifacts-dir .omx/artifacts/restore-worker-repo-target-probe-truth-audit`

Result:

- PASS: `restore_worker_repo_target_runner_ready=true`; the runner now makes the
  repo-target image proof reproducible as build -> tmp stack image selection ->
  compose start -> restore handoff runtime probe, instead of relying on a
  hand-copied command sequence.
- PASS: `repo_target_runtime_shape_ready=true` is repo-shape evidence only:
  `Dockerfile` declares `rust-restore-worker-runtime`, compose points
  `blackbox-rust-restore-worker` at that build target by default, and the
  entrypoint maps the restore runtime role to `BLACKBOX_RUST_ROLE=restore-worker`.
- PASS: `repo_target_build_probe_recorded=true` records the attempted
  repo-native build/live drill and the precise external blocker.
- BLOCKED: `rust_builder_registry_metadata_ready=false`. Docker could not
  resolve the `rust:1.90-slim` builder image metadata from
  `registry-1.docker.io`; the current stderr is
  `Client.Timeout exceeded while awaiting headers`.
- BLOCKED: `repo_target_build_ready=false`. Docker build was skipped after the
  registry metadata preflight failed, so external registry/network
  unavailability is not misclassified as a repo-target build failure.
- PASS: `restore_worker_repo_target_readiness_ready=true`; the existing Rust
  materializer/probe pair `restore_worker_repo_target_readiness.rs` and
  `restore_worker_repo_target_readiness_probe.rs` is bound as Rust
  proof-shape evidence only and keeps restore runtime handoff, storage/artifact
  handoff, broad public `/api`, and Python retirement false.
- BLOCKED: `official_restore_worker_image_proof_ready=false`,
  `restore_runtime_handoff_ready=false`, `storage_artifact_handoff_ready=false`,
  and `python_retirement_ready=false`.

This verification maps the repo-target image proof boundary only:

- it does **not** prove the repo Dockerfile restore-worker image target
- it does **not** prove live old-consumer shutdown
- it does **not** prove queue drain/no-dual-consumer production observation
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore after-effects rollback acceptance proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py --artifacts-dir .omx/artifacts/restore-after-effects-rollback-acceptance-shape`

Result:

- PASS: `restore_after_effects_rollback_acceptance_shape_ready=true`.
- PASS: `proof_shape_audit_coverage_ready=true`; the required
  proof-shape audit coverage is indexed for all six restore after-effects
  evidence ids, and each indexed audit must carry the required dependency terms
  that bind execution effects, rollback visibility, no-dual observation,
  external sign-off, and manifest flip.
- PARTIAL CURRENT READY:
  `official_restore_worker_image_proof_ready=true`, scoped to current live
  restore-worker image/process proof from the execution packet, not repo-target
  build/registry proof.
- PARTIAL CURRENT READY:
  `rust_restore_execution_effects_packet_ready=true`.
- PARTIAL CURRENT READY:
  `same_effects_python_rollback_visibility_ready=true`.
- PARTIAL CURRENT READY:
  `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`.
- REQUIRED / MISSING:
  `external_storage_signoff_for_restore_transfer_ready=false`.
- REQUIRED / MISSING:
  `route_owner_manifest_restore_storage_flip_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `uploads_extraction_owner_transfer_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and `python_retirement_ready=false`.

The ready rows above are partial prerequisites only, backed by current ignored
evidence packets:

- `.omx/artifacts/restore-execution-effects-live-packet-current/summary.json`
- `.omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json`
- `.omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json`

This verification defines the acceptance shape only:

- it does **not** prove rollback after Rust restore effects
- it does **not** prove uploads extraction owner transfer
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore execution effects packet proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_execution_effects_packet_truth.py --artifacts-dir .omx/artifacts/restore-execution-effects-packet-truth-audit`

Result:

- PASS: `restore_execution_effects_packet_truth_ready=true`.
- PASS: `rust_restore_execution_effects_packet_shape_ready=true`.
- PASS: Rust restore execute response now carries `user_id` and `filename`
  directly alongside `job_id`, so the closeout/result payload can identify the
  same restore execution without relying only on the queue envelope.
- REQUIRED LIVE PACKET FIELDS: `user_id`, `job_id`, `filename`, `status`,
  `staged_upload_files`, `replaced_existing_uploads`, `queued_rebuild_jobs`,
  `warnings`, `error`, `closeout_result`, and `closeout_error_message`.
- BLOCKED: `rust_restore_execution_effects_packet_ready=false`.
- BLOCKED: `official_restore_worker_image_proof_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `uploads_extraction_owner_transfer_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and `python_retirement_ready=false`.

This verification defines the restore execution effects packet shape only:

- it does **not** prove live Rust restore execution
- it does **not** prove rollback after Rust restore effects
- it does **not** prove uploads extraction owner transfer
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

Current live packet materializer:

- `python3 scripts/materialize_backend_rust_restore_execution_effects_live_packet.py --job-status-json .omx/artifacts/restore-execution-effects-live-source-20260602/job-status.json --worker-image local/blackbox-rust-restore-worker:live-current-20260602 --worker-status "Up ... (healthy)" --restore-queue-depth 0 --restore-dead-letter-depth 0 --queue-injection-method manual_restore_execute_envelope`
- Output: `.omx/artifacts/restore-execution-effects-live-packet-current/summary.json`
- PASS: current live packet sets `official_restore_worker_image_proof_ready=true`.
- PASS: current live packet sets `rust_restore_execution_effects_packet_ready=true`
  for the restore execution-effects packet only.
- BOUNDARY: packet source is a manual `rust.restore.execute` envelope, so it
  does **not** prove public restore trigger enqueue routing.
- BOUNDARY: it does **not** prove broad `/api` restore routing.
- BOUNDARY: it does **not** prove rollback after Rust restore effects,
  uploads extraction owner transfer, restore runtime handoff,
  storage/artifact ownership handoff, or Python retirement.

## Restore same-effects Python rollback visibility proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py --artifacts-dir .omx/artifacts/restore-same-effects-python-rollback-visibility-truth-audit`

Result:

- PASS: `restore_same_effects_python_rollback_visibility_truth_ready=true`.
- PASS: `same_effects_python_rollback_visibility_shape_ready=true`.
- REQUIRED LIVE VISIBILITY FIELDS: `user_id`, `job_id`, `filename`,
  `staged_upload_files`, `replaced_existing_uploads`,
  `queued_rebuild_jobs`,
  `python_rollback_route_target`, `python_visible_upload_paths`,
  `fallback_reextraction_observed`, and `orphan_upload_paths_observed`.
  The visible paths are computed from the same Python upload root, so missing
  files or path escapes stay visible as packet mismatch instead of being hidden
  behind fallback extraction.
- BLOCKED: `same_effects_python_rollback_visibility_ready=false`.
- BLOCKED: `rust_restore_execution_effects_packet_ready=false`.
- BLOCKED: `official_restore_worker_image_proof_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `uploads_extraction_owner_transfer_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and `python_retirement_ready=false`.

This verification defines the same-effects Python rollback visibility proof
shape only:

- it does **not** prove same-effects Python rollback visibility
- it does **not** prove rollback after Rust restore effects
- it does **not** prove uploads extraction owner transfer
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

Current same-effects visibility packet materializer:

- `python3 scripts/materialize_backend_rust_restore_same_effects_visibility_packet.py --uploads-dir /tmp/blackbox-rust-drill/storage/uploads/c056cac0-74f1-43d2-b199-7725d062d9d2 --output .omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json`
- Output:
  `.omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json`
- PASS: current packet sets
  `same_effects_python_rollback_visibility_ready=true` for the same-effects
  Python rollback visibility gate only.
- PASS: current packet inherits
  `official_restore_worker_image_proof_ready=true` and
  `rust_restore_execution_effects_packet_ready=true` from the current live
  restore execution-effects packet.
- BOUNDARY: packet source depends on the current manual
  `rust.restore.execute` envelope execution-effects packet, so it does **not**
  prove public restore-trigger enqueue routing.
- BOUNDARY: it does **not** prove broad `/api` restore routing.
- BOUNDARY: it does **not** prove final rollback after Rust restore effects,
  uploads extraction owner transfer, restore runtime handoff,
  storage/artifact ownership handoff, or Python retirement.

## Restore no-dual / duplicate-closeout after rollback proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py --artifacts-dir .omx/artifacts/restore-no-dual-closeout-after-rollback-truth-audit`

Result:

- PASS: `restore_no_dual_closeout_after_rollback_truth_ready=true`.
- PASS:
  `no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready=true`.
- REQUIRED LIVE OBSERVATION FIELDS: `user_id`, `job_id`,
  `rollback_event_id`, `rust_consumer_identity`,
  `python_consumer_identity`, `python_consumer_stopped`,
  `rust_consumer_single_owner`, `old_owner_queue_name`,
  `old_owner_domain_depth`, `rust_ready_queue_depth`,
  `rust_processing_queue_depth`, `same_effects_visibility_packet_ref`,
  `python_visible_upload_paths`, `async_job_closeout_writer`,
  `async_job_closeout_count`, `pre_rollback_async_job_status`, and
  `post_rollback_async_job_status`.
- BLOCKED:
  `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false`.
- BLOCKED: `queue_drain_no_dual_consumer_observation_ready=false`.
- BLOCKED: `restore_executor_live_handoff_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and `python_retirement_ready=false`.

Current packet materialization commands:

- `python3 scripts/run_backend_rust_restore_exact_route_rollback_event.py --output .omx/artifacts/restore-trigger-local-rollback-event-current/summary.json`
- `python3 scripts/run_backend_rust_restore_handoff_runtime_probe.py --compose-project blackbox-rust-drill --artifacts-dir .omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed --require-live-handoff`
- `python3 scripts/materialize_backend_rust_restore_no_dual_closeout_observation_packet.py --output .omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json`
- `python3 scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py --artifacts-dir .omx/artifacts/restore-no-dual-closeout-after-rollback-current-audit`

Current packet result:

- PASS: `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`.
- PASS: `queue_drain_no_dual_consumer_observation_ready=true`.
- PASS: `restore_executor_live_handoff_ready=true`.
- STILL BLOCKED: `rollback_after_rust_restore_effects_ready=false`,
  `restore_runtime_handoff_ready=false`, `storage_artifact_handoff_ready=false`,
  and `python_retirement_ready=false`.
- BOUNDARY: rollback event proves only exact scratch gateway
  `/api/v1/data/restore` restore-trigger route rollback to Python while broad
  `/api/` remains Python default; it does **not** prove public restore-trigger
  enqueue routing or broad `/api` restore routing.

This verification defines the no-dual / duplicate-closeout after rollback proof
shape only:

- it does **not** prove no-dual-consumer observation through rollback
- it does **not** prove duplicate-closeout absence after rollback
- it does **not** prove live rollback after Rust restore effects
- it does **not** prove restore executor live handoff
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore external storage sign-off proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_external_storage_signoff_truth.py --artifacts-dir .omx/artifacts/restore-external-storage-signoff-truth-audit`

Result:

- PASS: `restore_external_storage_signoff_truth_ready=true`.
- PASS: `external_storage_signoff_for_restore_transfer_shape_ready=true`.
- REQUIRED SIGN-OFF FIELDS: `external_storage_approver_identity`,
  `verdict`, `verdict_date`, `approved_restore_transfer_boundary`,
  `accepted_restore_artifact_classes`, `accepted_upload_effect_paths`,
  `restore_execution_effects_packet_ref`,
  `same_effects_visibility_packet_ref`,
  `no_dual_closeout_observation_ref`,
  `fallback_reextraction_observed`, `orphan_upload_paths_observed`,
  `remaining_preconditions`, and
  `route_owner_manifest_restore_storage_flip_ref`.
- REQUIRED DEPENDENCY CHAIN: the sign-off shape is bound to the same
  restore execution effects packet, same-effects Python rollback visibility
  packet, and no-dual / duplicate-closeout observation for the accepted upload
  effect paths; it cannot be satisfied by a standalone approval note.
- PARTIAL CURRENT DEPENDENCY ROWS:
  `partial_restore_signoff_dependency_rows_ready=true`,
  `rust_restore_execution_effects_packet_ready=true`,
  `same_effects_python_rollback_visibility_ready=true`, and
  `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`.
  These are partial prerequisites only, not external approver sign-off.
- BLOCKED: `external_storage_signoff_for_restore_transfer_ready=false`.
- BLOCKED: `external_storage_signoff_verdict_ready=false`.
- BLOCKED: `route_owner_manifest_restore_storage_flip_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and `python_retirement_ready=false`.

This verification defines the restore external storage sign-off proof shape
only:

- it does **not** prove external approver sign-off
- it does **not** prove a live restore execution effects packet
- it does **not** prove same-effects Python rollback visibility
- it does **not** prove no-dual-consumer or duplicate-closeout observation
  after rollback
- it does **not** prove restore storage/artifact owner transfer
- it does **not** prove rollback after Rust restore effects
- it does **not** prove restore runtime handoff
- it does **not** prove route-owner manifest storage flip
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Restore route-owner manifest storage flip proof shape

Fresh verification command:

- `python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py --artifacts-dir .omx/artifacts/restore-manifest-storage-flip-truth-audit`

Result:

- PASS: `restore_manifest_storage_flip_truth_ready=true`.
- PASS: `restore_manifest_storage_flip_readiness_ready=true`.
- PASS: `route_owner_manifest_restore_storage_flip_shape_ready=true`.
- RUST READINESS MATERIALIZER:
  `rust/crates/api-shell/src/restore_manifest_storage_flip_readiness.rs`.
- RUST READINESS PROBE:
  `rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs`.
- REQUIRED MANIFEST FLIP FIELDS: `route_family`, `traffic_owner`,
  `db_write_owner`, `job_emitter_owner`, `scheduler_owner`,
  `storage_artifact_owner`, `rollback_target`, `accepted_evidence_refs`,
  `restore_execution_effects_packet_ref`,
  `same_effects_visibility_packet_ref`,
  `no_dual_closeout_observation_ref`, `accepted_upload_effect_paths`,
  `fallback_reextraction_observed`, `orphan_upload_paths_observed`,
  `approval_ref`, `audit_command`, and `stop_line`.
- REQUIRED DEPENDENCY CHAIN: the manifest flip proof shape must inherit the
  same restore execution effects packet, same-effects Python rollback visibility
  packet, no-dual / duplicate-closeout observation, accepted upload effect paths,
  and fallback/orphan observations accepted by the external storage sign-off.
- PARTIAL CURRENT DEPENDENCY ROWS:
  `partial_restore_signoff_dependency_rows_ready=true`,
  `rust_restore_execution_effects_packet_ready=true`,
  `same_effects_python_rollback_visibility_ready=true`, and
  `no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`.
  These are partial prerequisites only, not route-owner manifest storage flip.
- BLOCKED: `route_owner_manifest_restore_storage_flip_ready=false`.
- BLOCKED: `external_storage_signoff_for_restore_transfer_ready=false`.
- BLOCKED: `rollback_after_rust_restore_effects_ready=false`.
- BLOCKED: `restore_runtime_handoff_ready=false`,
  `storage_artifact_handoff_ready=false`,
  `broad_public_api_cutover_ready=false`, and
  `python_retirement_ready=false`.

This verification defines the restore route-owner manifest storage flip proof
shape only:

- it does **not** prove route-owner manifest storage flip
- it does **not** prove external storage sign-off
- it does **not** prove a live restore execution effects packet
- it does **not** prove same-effects Python rollback visibility
- it does **not** prove no-dual-consumer or duplicate-closeout observation
  after rollback
- it does **not** prove rollback after Rust restore effects
- it does **not** prove restore runtime handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Phase D memory_rebuild table_fill/all apply-plan prep evidence

Run
`python3 scripts/audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py --artifacts-dir .omx/artifacts/phase-d-memory-rebuild-table-fill-all-runtime-prep-truth-audit`
to confirm `memory_table_fill_apply_plan.rs`, `memory_table_fill_response_parser.rs`,
`memory_table_fill_apply_runtime.rs`, `memory_table_fill_sql_repository.rs`,
`memory_table_fill_finalize_plan.rs`,
`memory_rebuild_queue_partition_plan.rs`, `backend/app/services/table_fill.py`,
`backend/app/services/memory_rebuild.py`, `backend/app/services/rag/writeback.py`,
`runtime_domain_ownership.rs`, `memory-rebuild-runtime-phase-c-blockers-20260331.md`,
`job-semantics-adr-template.md`, and
`phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md` still keep the
remaining `table_fill` / `all` lane as prep-only. The Rust apply plan records
typed-field extraction, chat-summary metadata merge, source-message union,
per-instruction create/update/delete action planning, audit patch shape,
skipped-instruction errors, and rollback-on-error expectations without executing SQL
or taking production runtime ownership. It also records a prep-only embedding
text parity contract for the Python vectorized table builders (`characters`,
`tasks`, `events`) without calling an embedding provider or writing embedding
columns. The response parser records legacy JSON and CoAT `<tableEdit>` parsing plus apply-request assembly, and
`/_internal/candidate-write/memory-table-fill-parse` exposes that parser as an
internal primitive and Python's candidate-write table-fill generate path now
uses it after Rust text generation. Rust text generation writes the
candidate-mode `table_fill` token-usage ledger entry, and Python no longer does
a duplicate candidate-path `safe_record_usage(...)` write; the default
non-candidate table-fill generate path still records usage through Python. The
parser itself still avoids LLM calls, token writes, queue changes, public route
registration, SQL execution, Rust apply execution, or production owner
transfer. The
repository-neutral apply runtime service executes insert/update/delete result
shaping, source-message union, audit commands, skipped-instruction results, and
rollback hooks. The SQLx repository covers builtin/custom memory table
insert/update/delete query shapes and memory audit-log writes.
`memory_table_fill_embedding_runtime.rs` now records the repository-neutral
side-effect contract needed before vectorized table-fill apply can leave
Python: provider embedding gateway calls, embedding dimension lock,
`token_usage_ledger` write, and embedding column update commands, and `candidate_write.rs`/`app.rs` now expose it as
`/_internal/candidate-write/memory-table-fill-embedding`; it still avoids public
`/api/v1/memory` routing, table_fill/all queue cutover, and production owner
transfer.
`backend/app/services/table_fill.py::apply_fill_instructions(...)` now has a
candidate-write-only bridge to the Rust apply primitive for non-vectorized
instructions and for vectorized `characters` / `tasks` / `events` when
source-message metadata gives the embedding call conversation attribution. Rust
apply responses return write-side `typed_fields`, and Python passes those values
to the internal Rust embedding primitive before returning the apply result. When
vectorized candidate apply lacks attribution context, Python still falls back to
its existing auto-embedding path; the default/non-candidate mutation loop remains
Python-owned. The Python memory rebuild table-fill loop now forwards
source-message ids to `apply_fill_instructions(...)` for single-conversation
batches only, so candidate-write rebuild batches with unambiguous attribution
can exercise the same Rust apply + embedding path while mixed-conversation
windows stay on Python. Rust now also exposes
`/_internal/candidate-write/memory-table-fill-batch-plan`, backed by
`memory_table_fill_batch_plan.rs`, to mirror Python warm-up/window batch
cadence in candidate mode; Python validates the Rust ranges against its local
fallback and falls back on malformed or drifted payloads. `candidate_write.rs`
plus `app.rs` now expose internal
`/_internal/candidate-write/memory-table-fill-parse` and
`/_internal/candidate-write/memory-table-fill-apply` primitives behind the
candidate_write ownership gate, without adding a Redis queue, public
`/api/v1/memory` route, broad production rebuild owner flip, or Python
retirement. The finalize plan records `table_fill` token attribution
and writeback-finalize/auto-fill progress/result semantics; `candidate_write.rs`
plus `app.rs` expose it as an internal
`/_internal/candidate-write/memory-table-fill-finalize-plan` primitive, and
Python `memory_writeback_finalize_task(...)` can use that primitive after
Python-owned `auto_fill_if_due(...)` runs to shape progress/result status. This
still does not run auto-fill in Rust or replace Python follow-up ownership.
The queue partition plan records the vectors-only Rust lane, future dedicated `table_fill` / `all` Rust queue names,
required old-emitter shutdown evidence, no-dual-consumer checks, rollback
targets, and in-flight handling requirements without changing live producers or
consumers.

This verification maps table-fill/all apply-plan prep only:

- it does **not** prove production memory_rebuild table_fill/all application runtime integration
- it does **not** prove production table-fill/all owner transfer; Rust embedding execution is only integrated behind candidate_write when vectorized apply has conversation attribution, and Python fallback remains required for unattributed/default paths
- it does **not** prove full/default table-fill token usage ownership or full/default auto-fill orchestration migration
- it does **not** prove table_fill/all memory rebuild runtime migration
- it does **not** prove live queue partition cutover, old-emitter shutdown, or rollback proof
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Phase D memory route-family contract truth audit

Run
`python3 scripts/audit_backend_rust_memory_route_family_contract_truth.py --artifacts-dir .omx/artifacts/memory-route-family-contract-truth-audit`
to confirm `memory_route_family_contracts.json`,
`memory_route_family_contracts.rs`, Rust parity payload wiring,
`backend/app/routers/memory.py`, `backend/app/main.py`, the memory retrieve and
table-fill error fixtures, `runtime_domain_ownership.rs`,
`runtime_job_queue_contracts.rs`,
`backend/tests/docs/test_audit_backend_rust_memory_route_family_contract_truth.py`,
`route-owner-manifest-v0.md`, and
`phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md` still keep
G043 memory public route-family retirement as contract/control-plane/runtime
helper truth beneath the broad Python-owned `/api` lane. The audit records that
memory public route-family traffic for vector list/page/detail, table-scheme
list/CRUD/default materialization, table-fill generate/apply, table-fill scheme
list/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel,
writeback status polling/progress SSE, health/audit/visibility support,
memory record CRUD/search/AI-update, and exact vector-clear DELETE is
gateway-routed to Rust with no mounted Python memory rollback target. Memory
public route-family retirement keeps vector list/page/detail, table-scheme
list/create/update/delete/duplicate/default materialization, table-fill
generate/apply prompt/context loading, parser/application response shaping,
token ledger best effort, audit rows, and best-effort structured-memory
embedding side effects Rust-owned with no mounted Python memory rollback target,
while auto_fill_if_due orchestration, writeback finalize/result shaping, and
table_fill/all worker orchestration outside exact vector-clear DELETE,
table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes,
auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel
control-plane, writeback status polling and writeback-progress SSE routes,
health/audit/visibility support routes, and memory record CRUD/search/AI-update
remain Python-owned/nonclaims through the broad default lane.
Rust coverage remains limited to retrieve contract truth, table-fill error
materializers, vectors-only memory rebuild runtime/control-plane helpers,
memory writeback internals, memory GET/OPTIONS gateway exceptions, exact vector-clear DELETE, table-scheme CRUD, table-fill scheme/block writes, auto-fill config GET/PUT, health/audit/visibility support routes, and memory record CRUD/search/AI-update in
`rust/crates/api-shell/src/public_api/memory.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, and `nginx.conf`.

This verification maps memory route-family contract truth only:

- it does **not** prove auto_fill_if_due orchestration, writeback finalize/result shaping, or table_fill/all worker ownership transfer beyond exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update
- it does **not** prove table-fill default scheme creation/legacy block patch transfer
- it does **not** prove table_fill/all memory rebuild runtime migration
- it does **not** prove writeback finalize/result shaping follow-up transfer
- it does **not** prove scheduler ownership transfer
- it does **not** prove broad public /api cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## Broad public `/api` blocker truth audit

Run
`python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit`
to confirm `nginx.conf`, `docker-entrypoint.sh`, `docker-compose.yml`,
`.env.example`, `.env.dev.example`, `backend/app/main.py`,
`route-owner-manifest-v0.md`, `public-auth-gateway-verification.md`,
`public-backup-read-gateway-verification.md`, and
`phase5-decommission-blockers-20260329.md` keep the broad public `/api`
Rust-default cutover executable. `nginx.conf` still points broad
`location /api/` at `DEFAULT_API_UPSTREAM`; `DEFAULT_API_UPSTREAM` now defaults
to Rust; DEFAULT_API_UPSTREAM now defaults to Rust, so the default public `/api` gateway surface lands on Rust;
default public `/api` gateway surface lands on Rust, while
explicit DEFAULT_API_UPSTREAM override remains the rollback knob. The emitted
Phase F readiness matrix must keep `phase_f_broad_cutover_ready=true` and
`leader_only_f3_cutover_allowed_now=true` for public ingress only. It can also
surface P0-P3 status current partial-progress context through
`phase5_blocker_current_partial_progress` as blocker burn-down context only with
`broad_api_readiness_current_partial_progress_ready=true` and
`broad_api_readiness_gate_truth_ready=true`, while storage/artifact ownership
handoff, runtime/scheduler handoff, approval/review closure, and Python
retirement remain blocked.

This verification maps broad public `/api` Rust-default ingress truth only:

- it does **not** prove restore/import runtime closeout
- it does **not** prove auth retirement
- it does **not** prove backup/export/restore write ownership handoff
- it does **not** prove remaining runtime/storage approval
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove scheduler/runtime handoff
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Route-family production flip gate truth audit

Fresh verification on 2026-05-17:

- `python3 scripts/audit_backend_rust_route_family_flip_gate_truth.py --artifacts-dir .omx/artifacts/route-family-flip-gate-truth-audit`

Result:

- PASS: every route-family row has a per-family flip gate that requires the
  Phase 1 DB/migration gate, the Phase 3 G004 schema-only route-owner proof,
  and the Phase 6 observability/security gate before `cutover_ready` may become
  true.
- PASS: job-dependent route-family rows require the Phase 2 runtime/scheduler
  gate before any job or scheduler owner change.
- PASS: all route-family rows remain `cutover_ready=false`, and broad public
  `/api` remains on `DEFAULT_API_UPSTREAM`.

This verification maps per-family flip gate truth only. Phase 6
observability/security gate is still pending, so this does not flip production
traffic or write ownership.

- it does **not** prove route-family owner transfer
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove Python retirement

## Route-owner manifest schema truth audit

Fresh verification on 2026-05-17:

- `python3 scripts/audit_backend_rust_route_owner_manifest_schema_truth.py --artifacts-dir .omx/artifacts/route-owner-manifest-schema-truth-audit`

Result:

- PASS: `public_route_family_contracts.rs` and
  `public_route_family_migration_contracts.json` expose machine-verifiable row
  schema fields for `route_family`, `traffic_owner`, `db_owner`, `job_owner`,
  `storage_owner`, `rollback_target`, `nginx_env_knob`, `audit_command`,
  `phase_gate`, `readiness_mode`, `route_owner_approval`,
  `job_semantics_approval`, `storage_migration_approval`,
  `shadow_review_approval`, and `stop_line`.
- PASS: `route-owner-manifest-v0.md` points to the machine-readable schema truth
  and records the alias mapping from `db_owner` / `job_owner` / `storage_owner`
  to the existing owner columns; readiness uses existing labels
  `disabled` / `shadow` / `candidate_write` / `rust_owner`, and approval state is explicit before owner movement.
- PASS: audit_command scripts exist, every row carries a concrete
  `nginx_env_knob`, and observability/security rows keep row-level audit
  commands plus stop-lines for auth, error-report, admin audit/error-log, and
  provider validation boundaries.

This verification maps schema-only G004 route-owner proof only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove route-family owner transfer
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove Python retirement

## Public route-family matrix truth audit

G038 media route-family matrix refresh: Rust-owned no-rollback route families: auth, exact error-report create, token usage public read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, admin, moments/diary public HTTP, and calendar month/festival GET/OPTIONS plus anniversary writes. Rust-owned no-rollback route families also include character memory-toggle writes and character list/detail GET/POST/PATCH/DELETE plus exact DELETE/create/update. hybrid exceptions remain for memory GET/OPTIONS plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update; media metadata-list/upload/file-serving/delete, moments/diary public HTTP reads/manual generation/like/comment writes, sticker CRUD/search/match plus POST/OPTIONS auto-tag, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python media/diary/moments/sticker/admin rollback target. media metadata-list/upload/file-serving/delete gateway exceptions are implemented in `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`, while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, broad public `/api`, runtime/scheduler handoff, and Python retirement remain nonclaims.

G032 admin route-family matrix refresh: Rust-owned no-rollback route families: auth, exact error-report create, token usage public read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, admin, moments/diary public HTTP, and calendar month/festival GET/OPTIONS plus anniversary writes. Rust-owned no-rollback route families also include character memory-toggle writes and character list/detail GET/POST/PATCH/DELETE plus exact DELETE/create/update. hybrid exceptions remain for memory GET/OPTIONS plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, memory record CRUD/search/AI-update, media metadata-list/upload/file-serving/delete, and moments/diary GET/OPTIONS reads plus moments like/comment POST/OPTIONS writes; admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python admin rollback target. admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, cleanup trigger POST, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now Rust-owned with no mounted Python admin rollback target for system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail in `rust/crates/api-shell/src/public_api/admin.rs` and `rust/crates/api-shell/src/public_api/mod.rs`.

Run
`python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-audit`
to confirm `public_route_family_contracts.rs`,
`public_route_family_migration_contracts.json`, Rust `public_api` modules,
`backend/app/main.py`, `nginx.conf`, `docker-entrypoint.sh`,
`route-owner-manifest-v0.md`, and
`audit_backend_rust_broad_public_api_blocker_truth.py` still expose the Phase 4
remaining public route-family matrix as parity/rollback prep only. The matrix
keeps current gateway-routed Rust public traffic limited to Rust-owned
no-rollback route families: auth, exact error-report create, token usage public
read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings,
admin, moments/diary public HTTP, and calendar month/festival GET/OPTIONS plus anniversary writes. Rust-owned no-rollback route families also include character memory-toggle writes and character list/detail GET/POST/PATCH/DELETE plus exact DELETE/create/update. memory public route-family is Rust-owned with no mounted Python memory rollback target; public `/api/v1/data` read/status/download plus exact backup/export/restore/import ingress routes are Rust-owned with no mounted Python `/api/v1/data` public ingress rollback target; media metadata-list/upload/file-serving/delete, moments/diary public HTTP reads/manual generation/like/comment writes, sticker CRUD/search/match plus POST/OPTIONS auto-tag, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus
system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE,
cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python media/diary/moments/sticker/admin rollback target. auto_fill_if_due plus table_fill/all worker
runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions remain Python-owned residuals. production gateway traffic
remains Python-owned outside the listed exceptions;
conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS,
messages/branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS,
delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions are gateway-routed to
Rust, including conversation-delete cleanup parity, non-streaming branch-switch/edit/delete/delete-from
ownership, and chat-import parser/merge parity, while message send/regenerate SSE is
gateway-routed to Rust-owned; auto_fill_if_due plus table_fill/all worker
orchestration/writeback finalize/result shaping outside exact vector-clear DELETE,
table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes,
auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel
control-plane, health/audit/visibility support routes, and memory record
CRUD/search/AI-update,
media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership,
moments/diary scheduler/runtime ownership, remaining simple CRUD, while admin /api/v1/admin* is Rust-owned with no mounted Python admin rollback target and narrow maintenance cleanup runtime is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; scheduler ownership outside maintenance cleanup and non-maintenance runtime transfer remain explicit nonclaims;
media metadata-list/upload/file-serving/delete no-mounted-Python-rollback route-family in
`rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`,
moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target plus direct Rust public HTTP route registration in
`rust/crates/api-shell/src/public_api/diary.rs`, `rust/crates/api-shell/src/public_api/moments.rs`, and `rust/crates/api-shell/src/public_api/mod.rs` below route-family-complete ownership,
and admin GET/PATCH/OPTIONS system-settings, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now rollback-scoped Rust gateway exceptions for system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail in
`rust/crates/api-shell/src/public_api/admin.rs` and `rust/crates/api-shell/src/public_api/mod.rs` below admin write/runtime ownership.

G048 public route-family matrix after broad public `/api` Rust default cutover:
broad public `/api` now lands on Rust through `DEFAULT_API_UPSTREAM`, while
route-family exact/regex exceptions remain executable beneath the Rust default.
default public `/api` gateway traffic lands on Rust via DEFAULT_API_UPSTREAM.
The matrix still binds Rust-owned no-rollback public route families and the
remaining runtime/storage residuals without treating them as Python public
ingress rollback targets.

This verification maps public route-family matrix truth only:

- it does **not** prove restore/import runtime closeout
- it does **not** prove route-family owner transfer
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## Calendar route-family contract prep truth audit

Run
`python3 scripts/audit_backend_rust_calendar_contract_prep_truth.py --artifacts-dir .omx/artifacts/calendar-contract-prep-truth-audit`
to confirm `calendar_contracts.json`,
`rust/crates/api-shell/src/calendar_contracts.rs`,
`rust/crates/api-shell/src/public_api/calendar.rs`, `nginx.conf`, Rust parity
payload wiring, `backend/app/routers/calendar.py`, `backend/app/main.py`,
`route-owner-manifest-v0.md`, and the public route-family matrix expose the
calendar month/festival GET/OPTIONS and anniversary-write Rust route-family plus direct Rust calendar route registration without claiming broad cutover. The `/api/v1/calendar month/festival reads` and `/api/v1/calendar anniversary writes` rows remain `cutover_ready=false` while recording `readiness_mode=route_family_retired_python_rollback`, and the Python app has no mounted Python calendar rollback target. Calendar month/festival GET/OPTIONS reads and anniversary write routes now land on Rust without a mounted Python calendar rollback target, but Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership, broad public `/api` cutover, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked.

This verification maps calendar route-family Python rollback retirement truth only:

- it records direct Rust sidecar calendar route registration plus nginx regex routing for month/festival reads and anniversary writes
- it records that `backend/app/main.py` no longer imports or mounts `calendar.router`
- it does **not** prove broad public `/api` cutover
- it does **not** prove Vision auto-tag runtime transfer
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## Sticker route-family contract prep truth audit

Run
`python3 scripts/audit_backend_rust_sticker_contract_prep_truth.py --artifacts-dir .omx/artifacts/sticker-contract-prep-truth-audit`
to confirm `sticker_contracts.json`,
`rust/crates/api-shell/src/sticker_contracts.rs`,
`rust/crates/api-shell/src/public_api/stickers.rs`, Rust parity payload wiring,
`backend/app/routers/stickers.py`, `backend/app/schemas/sticker.py`,
`backend/app/services/sticker.py`, `backend/app/main.py`, `route-owner-manifest-v0.md`, and the public
route-family matrix expose a Rust-owned `/api/v1/stickers` route-family for pack/sticker/search/match handlers plus POST/OPTIONS `/api/v1/stickers/auto-tag` routes to Rust. The `/api/v1/stickers` row is `readiness_mode=route_family_retired_python_rollback` and `cutover_ready=false` with pending
route-owner, job-semantics, storage-migration, and shadow-review approvals.
Sticker gateway exceptions do not transfer generated-image media runtime, broad MediaAsset
storage/artifact ownership, broad public `/api`, runtime/scheduler handoff, approval/review closure, or
Python retirement.

This verification maps sticker route-family truth only:

- it records Rust-owned `/api/v1/stickers` route-family routing for sticker CRUD/search/match and POST/OPTIONS `/api/v1/stickers/auto-tag` routes to Rust
- it does **not** prove generated-image media runtime ownership
- it does **not** prove broad MediaAsset storage/artifact ownership transfer
- it does **not** prove broad public `/api` cutover
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## Error report contract truth audit

Run
`python3 scripts/audit_backend_rust_error_report_contract_truth.py --artifacts-dir .omx/artifacts/error-report-contract-truth-audit`
to confirm `error_report_contracts.json`,
`rust/crates/api-shell/src/error_report_contracts.rs`, Rust parity payload
wiring, `rust/crates/api-shell/src/public_api/error_reports.rs`,
`backend/app/routers/error_reports.py`, `backend/app/schemas/error_log.py`,
`backend/app/services/error_log.py`, `backend/app/models/error_log.py`,
`route-owner-manifest-v0.md`, and the public route-family matrix still expose
the Rust-owned exact-match `/api/v1/error-reports` frontend create route-family
without widening it into long-tail admin error-log ownership. The
`/api/v1/error-reports` row is
`readiness_mode=route_family_retired_python_rollback` and
`cutover_ready=false` with no mounted Python error-report rollback target.
Error-report contract truth uses Python as a compatibility/reference comparison
for create-shape parity only and treats Python cleanup_error_logs_task as
compatibility/reference only, not a mounted rollback route target; it is not
long-tail admin error-log CRUD cutover, broad public `/api` cutover,
runtime/scheduler handoff outside maintenance cleanup, approval/review closure,
or Python retirement.

This verification maps error-report contract truth only:

- it does **not** prove long-tail admin error-log CRUD cutover
- it treats Python cleanup_error_logs_task as compatibility/reference only, not a mounted rollback route target
- it does **not** prove broad public `/api` cutover
- it does **not** prove runtime/scheduler handoff outside maintenance cleanup
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## User profile route-family retirement current evidence

Run
`python3 scripts/audit_backend_rust_user_profile_contract_truth.py --artifacts-dir .omx/artifacts/user-profile-contract-truth-audit`
to confirm `user_profile_contracts.json`,
`rust/crates/api-shell/src/user_profile_contracts.rs`, Rust parity payload
wiring, `rust/crates/api-shell/src/public_api/user_profiles.rs`,
`backend/app/routers/user_profiles.py`, `backend/app/schemas/user_profile.py`,
`backend/app/services/user_profile.py`, `backend/app/main.py`,
`route-owner-manifest-v0.md`, and the public route-family matrix still expose
Rust-owned `/api/v1/user-profiles` CRUD/default route family truth with no
mounted Python user-profile rollback target. The `/api/v1/user-profiles` row
uses `readiness_mode=route_family_retired_python_rollback` and
`cutover_ready=false`, keeping broad public `/api` on `DEFAULT_API_UPSTREAM`.

This verification maps user-profile route-family retirement only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove non-user-profile Python router retirement
- it does **not** prove conversations/profile-binding semantics outside this route family
- it does **not** prove storage/artifact handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove approval/review closure
- it does **not** prove Python retirement

## Storage/artifact handoff matrix truth audit

Run
`python3 scripts/audit_backend_rust_storage_artifact_handoff_matrix_truth.py --artifacts-dir .omx/artifacts/storage-artifact-handoff-matrix-truth-audit`
to confirm `storage_artifact_handoff_contracts.rs`,
`storage_artifact_handoff_contracts.json`,
`storage_artifact_handoff_current_summary_probe.rs`, Rust parity payload wiring,
`phase5-decommission-blockers-20260329.md`, `route-owner-manifest-v0.md`,
`phase-e-storage-artifact-handoff-20260411.md`,
`phase-e-storage-artifact-handoff-execution-board-20260411.md`,
`audit_backend_rust_storage_artifact_blocker_truth.py`, and
`audit_backend_rust_cleanup_handoff_missing_primitives.py` still expose Phase E
storage/artifact handoff truth as blocker-burn-down prep only. The matrix keeps
export/backup narrow acceptance progress below handoff, while restore,
upload/media/generated-image, and cleanup authority remain Python-owned beyond
prep helpers; the cleanup row now records restore-stage and generated-image
retention candidate coverage as prep evidence only, and the upload/media row
records generated-image rollback visibility prepare evidence as prep-only
delete-request materialization rather than post-handoff rollback visibility.
The current Rust summary materializer/probe is bound as blocked-current evidence
with `storage_artifact_handoff_current_rust_binding_ready=true`, while
`storage_artifact_handoff_ready=false` and
`external_storage_signoff_verdict_ready=false` remain explicit.
It also surfaces restore partial prerequisite rows:
`restore_artifact_partial_prerequisites_ready=true`,
`rust_restore_execution_effects_packet_ready=true`,
`same_effects_python_rollback_visibility_ready=true`, and
`no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`; these are
partial restore prerequisites only, not storage/artifact handoff.

This verification maps storage/artifact handoff matrix truth only:

- it does **not** prove Phase E completion
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove route-owner manifest storage flip
- it does **not** prove external storage sign-off
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Storage/artifact split-gate truth audit

Run
`python3 scripts/audit_backend_rust_storage_artifact_split_gate_truth.py --artifacts-dir .omx/artifacts/storage-artifact-split-gate-truth-audit`
to confirm the G006 split gates stay independently machine-verifiable: export
and backup have narrow stop-writing plus same-artifact rollback evidence below
handoff; restore records a no-dual-consumer guard but keeps restore
worker/runtime/import closeout/uploads extraction Python-owned; restore handoff
evidence proof-gate is packet-only and keeps live restore handoff false; the
current handoff-matrix restore partial prerequisite summary can surface
`restore_artifact_partial_prerequisites_ready=true`,
`rust_restore_execution_effects_packet_ready=true`,
`same_effects_python_rollback_visibility_ready=true`, and
`no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true` as partial
restore prerequisites only; media keeps public upload/list/serve/delete and
generated-image storage Python-owned while recording generated-image rollback
visibility prepare evidence as prep-only materialization; cleanup authority and
external storage sign-off remain missing.

This verification maps storage/artifact split-gate truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove route-owner manifest storage flip
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Observability/security gate truth audit

Run
`python3 scripts/audit_backend_rust_observability_security_gate_truth.py --artifacts-dir .omx/artifacts/observability-security-gate-truth-audit`
to confirm the G007 observability/security gate stays independently
machine-verifiable: request-id propagation and unhandled-error persistence stay
machine-verifiable through `RequestContextMiddleware`, `ErrorLog`, runtime-state
`storage_owner` shape, runtime expected/unexpected fallback-route counts, runtime queue-name
visibility, safe auth config metadata, and exact error-report create contracts;
admin audit/error-log surfaces remain
bounded hybrid sidecars below broad runtime transfer beyond maintenance cleanup; provider custom
`base_url` validation stays public HTTPS-only, blocks localhost/private-network
targets, rejects embedded credentials, and keeps trusted success semantics
narrow; and credential crypto parity stays locked to AES-256-GCM with a 32-byte
base64 key, 12-byte nonce, base64(nonce+ciphertext+tag), and shared key-hint
contracts.

This verification maps observability/security gate truth only:

- it does **not** prove production security sign-off
- it does **not** prove auth route-family owner transfer
- it does **not** prove full provider/model/prompt/settings cutover
- it does **not** prove broad admin/runtime transfer beyond maintenance cleanup
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Broad API readiness gate truth audit

Run
`python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir .omx/artifacts/broad-api-readiness-gate-truth-audit`
to confirm G008 broad `/api` readiness remains a gate proof rather than a
Phase 5 completion claim: Phase 1-6 prerequisite gate artifacts are present and
machine-verifiable; all route-family rows keep rollback evidence, audit
commands, stop-lines, and `cutover_ready=false`; the route-family matrix still
passes; and broad public `/api` remains on `DEFAULT_API_UPSTREAM` while
DEFAULT_API_UPSTREAM now defaults to Rust. It can also surface broad public API
blocker current partial-progress context through
`p0_p3_status_current_partial_progress` with
`broad_api_readiness_current_partial_progress_ready=true`,
`broad_api_readiness_gate_truth_ready=true`,
`phase_f_broad_cutover_still_blocked=true`, and
`leader_only_f3_cutover_still_blocked=true` while storage/artifact ownership
handoff, runtime/scheduler handoff, approval/review closure, and Python
retirement remain blocked.

This verification maps broad API readiness gate truth only:

- it does **not** prove broad public `/api` ingress is enough for Phase 5 completion
- it does **not** prove route-family owner transfer
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove Python retirement


## Phase 0/Task 2 no-overclaim command matrix — 2026-05-21

Scope: worker-1 verifier lane for the Phase 0 truth-freeze branch. This matrix
records commands that prove the current branch remains a ledger/audit update
only: no broad `/api` flip, no `DEFAULT_API_UPSTREAM` change, no Python
retirement, and no storage/runtime handoff claim.

| Check | Command | Expected proof / stop-line |
| --- | --- | --- |
| Route-owner/readiness ledger schema | `python3 scripts/audit_backend_rust_route_owner_manifest_schema_truth.py --artifacts-dir /tmp/worker1-task1-route-owner-schema` | PASS with `route_owner_manifest_schema_truth_ready=true`; rows expose `readiness_mode` plus approval fields, while `cutover_ready=false` and route-owner approval remains pending before movement. |
| Broad `/api` default blocker | `python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir /tmp/worker1-task1-broad-api` | PASS with `broad_public_api_blocker_truth_ready=true`; default public `/api` still lands on `DEFAULT_API_UPSTREAM` / Python and Rust routes remain narrow exceptions only. |
| Broad `/api` readiness gate | `python3 scripts/audit_backend_rust_broad_api_readiness_gate_truth.py --artifacts-dir /tmp/worker1-task2-broad-api-readiness` | PASS with `broad_api_readiness_gate_truth_ready=true`, `broad_api_cutover_ready=false`, `route_family_owner_transfer_ready=false`, and `python_retirement_ready=false`. |
| Phase 5 completion blocker truth | `python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir /tmp/worker1-task1-phase5` | PASS with `phase5_completion_truth_ready=true` while broad public API, auth retirement, runtime/scheduler handoff, storage/artifact handoff, approval/review closure, and Python retirement remain false. |
| Rust/shared fixture parity | `cargo test --manifest-path rust/Cargo.toml public_route_family_migration_contracts_match_shared_truth_source --quiet` | PASS; Rust route-family contract source matches the shared JSON fixture after ledger-field updates. |
| Formatting/type safety | `cargo fmt --manifest-path rust/Cargo.toml --all --check` and `cargo check --manifest-path rust/Cargo.toml --quiet` | PASS; ledger updates compile and formatting is unchanged. |
| Python docs tests availability | `python3 -m pytest backend/tests/docs/test_audit_backend_rust_route_owner_manifest_schema_truth.py backend/tests/contracts/test_public_route_family_migration_contracts.py -q` | FAIL/BLOCKED in this worker only because the plain Python 3.13 environment lacks `pytest`. |
| Python docs tests via pinned fallback | `cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest ../backend/tests/docs/test_audit_backend_rust_route_owner_manifest_schema_truth.py ../backend/tests/contracts/test_public_route_family_migration_contracts.py ../backend/tests/docs/test_audit_backend_rust_broad_api_readiness_gate_truth.py -q` | PASS (`14 passed`); temporary `.venv` and lockfile side effects must be removed/reverted after verification. |
| Diff hygiene | `git diff --check` | PASS; no whitespace errors. |

Explicit non-claims for this matrix:

- it does **not** prove broad public `/api` cutover
- it does **not** change `DEFAULT_API_UPSTREAM`
- it does **not** prove route-family owner transfer
- it does **not** prove runtime/scheduler handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Backup public-read shadow closeout verification

Run
`python3 scripts/audit_backend_rust_backup_shadow_closeouts.py --artifacts-dir .omx/artifacts/backup-shadow-closeouts-audit`
to confirm `backup-job-status-shadow-compare-closeout.md`,
`export-history-shadow-compare-closeout.md`, and
`backup-list-shadow-compare-closeout.md` still freeze those lanes as Rust
internal-control-plane-only stop lines beneath the executable storage/artifact
blocker decomposition in the README and verification map.

This verification maps backup public-read shadow closeouts only:

- it does **not** prove public `/api/v1/data` owner transfer
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove backup/export/restore runtime ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Memory rebuild Phase C truth audit

Run
`python3 scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py --artifacts-dir .omx/artifacts/memory-rebuild-phase-c-truth-audit`
to confirm `memory-rebuild-runtime-phase-c-blockers-20260331.md` still keeps
the vectors-only runtime cutover narrow across
`route-owner-approval-packet-20260328.md`,
`job-semantics-adr-template.md`, and
`phase5-decommission-blockers-20260329.md` beneath the executable
storage/artifact blocker decomposition.

This verification maps memory rebuild Phase C truth only:

- it does **not** prove full `memory_rebuild_runtime` domain handoff
- it does **not** prove full public `/api/v1/memory` route-family cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Phase C read internalization verification

Run
`cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest tests/contracts/test_provider_credential_read_contracts.py tests/contracts/test_model_preset_read_contracts.py tests/contracts/test_prompt_read_contracts.py tests/contracts/test_conversation_read_contracts.py tests/contracts/test_message_history_read_contracts.py -q`
plus:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell provider_credential_read -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell model_preset_read -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell prompt_read -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell conversation_read -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell message_history_read -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell parity_contracts -- --nocapture`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`

to confirm `phase-c-read-internalization-20260411.md` stays repo-backed as
internal parity / control-plane read truth only: provider credentials, model
presets, prompt template / scheme / settings-model reads, character reads,
conversation reads, and message-history reads are now fixture-backed in both
Python and Rust, while public route ownership remains on Python.

This verification maps full Phase C read/internalization truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove broad public `/api` cutover or Python retirement
- it does **not** prove ownership beyond the gateway-routed conversation/chat-import route-family
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Backup shadow owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_backup_shadow_owner_truth.py --artifacts-dir .omx/artifacts/backup-shadow-owner-truth-audit`
to confirm `route-owner-manifest-v0.md`, `deploy-split-review.md`,
`deploy-unit-inventory.md`, and `phase5-decommission-blockers-20260329.md`
still keep the backup public-read shadow lane grounded as Rust internal
control-plane beneath the exact Rust public `/api/v1/data` ingress rows and
executable storage/artifact blocker decomposition.

This verification maps backup shadow owner-boundary truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove backup/export/restore runtime ownership handoff
- it does **not** prove broad public `/api` completion
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Storage compatibility truth audit

Run
`python3 scripts/audit_backend_rust_storage_compatibility_truth.py --artifacts-dir .omx/artifacts/storage-compatibility-truth-audit`
to confirm `storage-mixed-old-new-artifact-drill-20260331.md`,
`storage-migration-adr-template.md`,
`route-owner-approval-packet-20260328.md`,
`rust/crates/api-shell/src/storage_compatibility_readiness.rs`,
`rust/crates/api-shell/src/bin/storage_compatibility_readiness_probe.rs`, and
`phase5-decommission-blockers-20260329.md` still keep the mixed old/new
storage drill grounded as compatibility-only Rust-materialized support for the
current Python-owned storage chain. The stop line includes
`storage_compatibility_rust_readiness_ready=true` while downstream ownership
and decommission gates stay false.

This verification maps storage compatibility truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof
- it does **not** prove external storage sign-off
- it does **not** prove route-owner manifest storage flip
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Cleanup-authority truth audit

Run
`python3 scripts/audit_backend_rust_cleanup_authority_truth.py --artifacts-dir .omx/artifacts/cleanup-authority-truth-audit`
to confirm `backend/app/config.py`, `backend/app/services/backup.py`,
`backend/app/services/backup_catalog.py`,
`storage-migration-adr-template.md`,
`storage-mixed-old-new-artifact-drill-20260331.md`,
`route-owner-approval-packet-20260328.md`,
`phase5-decommission-blockers-20260329.md`,
`control-plane-rollback-runbook.md`, and
`rollback-drill-dry-run-template.md` still keep cleanup authority grounded as a
Python-only stop line while the `PYTHON_STORAGE_CLEANUP_ENABLED` scaffold with
default `True` and `RUST_STORAGE_CLEANUP_OWNER_ENABLED` cleanup owner switch
with default `False` remain precondition helpers, not completed old-cleaner
disablement proof. The Rust cleanup retention execute
prep response now returns retained, removed, and skipped candidate lists plus
skip reasons for backup/export, restore-stage, and generated-image candidates,
and its cleanup summary now carries per-cleanup executable safety observations
for duplicate removed paths, removed-path scope confinement, same-user scope
enforcement, outside-scope skip counts, plus explicit orphan-metadata non-claim status. The
Python client rejects malformed candidate/skipped-entry shapes and missing or
overclaiming safety observations, so future no-duplicate-deletion and
rollback-discoverability checks can audit exact artifact identities instead of
relying on counts alone. This still does **not** prove DB metadata orphan
absence.

This verification maps cleanup-authority truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove a live Rust cleanup owner switch
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Cleanup-authority live field evidence audit

Run
`python3 scripts/audit_backend_rust_cleanup_authority_live_evidence.py --artifacts-dir .omx/artifacts/cleanup-authority-live-evidence-audit`
to confirm `cleanup-authority-live-field-evidence-20260407.md`,
`storage-migration-adr-template.md`,
`route-owner-approval-packet-20260328.md`,
`phase5-decommission-blockers-20260329.md`, `README.md`, and
`verification-evidence.md` still keep the recorded live worker-backed cleanup
execution grounded as present-state Python-owned evidence only, plus the later
same-stack repaired live boot/repair context.
That recorded probe is specific to the current `blackbox-rust-drill` tmp
compose stack, whose worker bind-mounts
`/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.
The same tmp stack previously recorded degraded siblings during the original
probe:
`blackbox-rust-drill-postgres-1` kept restarting with
`initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
and `blackbox-rust-drill-blackbox-api-1` kept restarting with
`socket.gaierror: [Errno -2] Name or service not known` in the current log
tail.
A later same-stack repair attempt recorded under
`.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`
re-materialized `/tmp/blackbox-rust-drill.env` and
`/tmp/blackbox-rust-drill.override.yml`; the helper summary itself still kept
setup/materialization-only stop lines false, and the repair log then
converged `blackbox-rust-drill-postgres-1` and
`blackbox-rust-drill-blackbox-api-1` back to healthy with
`Running database migrations...` and `/health` 200.
A fresh same-stack refresh recorded under
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`
reran the cleanup probe while `blackbox-rust-drill-postgres-1` and
`blackbox-rust-drill-blackbox-api-1` were both `running` with docker inspect
health `healthy`; postgres logs still retained the historical
`initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
while the current API tail no longer showed
`socket.gaierror: [Errno -2] Name or service not known`.

This verification maps cleanup-authority live field evidence only:

- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove any Rust cleanup path
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove external approver sign-off
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Cleanup-handoff feasibility truth audit

Run
`python3 scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py --artifacts-dir .omx/artifacts/cleanup-handoff-feasibility-truth-audit`
to confirm `backend/app/config.py`, `backend/app/services/backup.py`,
`backend/app/services/backup_catalog.py`,
`rust/crates/api-shell/src/cleanup_plan.rs`,
`rust/crates/api-shell/src/candidate_write.rs`,
`rust/crates/api-shell/src/cleanup_handoff_feasibility_readiness.rs`,
`rust/crates/api-shell/src/bin/cleanup_handoff_feasibility_readiness_probe.rs`,
`rust/crates/api-shell/src/bin/cleanup_handoff_current_summary_probe.rs`,
`storage-migration-adr-template.md`,
`storage-mixed-old-new-artifact-drill-20260331.md`,
`route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`,
`README.md`, and `verification-evidence.md` still keep cleanup handoff grounded
as a blocked future step rather than an executable current handoff path.
Today the repo records an operator-controlled
`PYTHON_STORAGE_CLEANUP_ENABLED` scaffold with default `True` plus a standalone
`RUST_STORAGE_CLEANUP_OWNER_ENABLED` cleanup owner switch with default `False`;
unit tests lock that Python cleanup only stops when that Rust-owner switch is
enabled in `candidate_write` mode, and that the disabled path still lets
`backup_user_task`, `backup_cron_task`, and `export_user_task` succeed with zero
cleaned artifacts without calling the old cleaner. Rust cleanup candidate
collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives and
export cleanup to `{job_id}.tar.gz` UUID archives, restore staging scratch dirs, and
generated-image upload candidates remain covered. Rust candidate
backup/export/restore-stage/generated-image retention execution is
candidate_write-gated prep with per-cleanup executable safety observations
whose observation says it does not prove DB metadata orphan absence, but still
no cleanup-handoff runner. The optional Rust cleanup-owner candidate scaffold
remains preparation-only context rather than live docker inspect evidence, the
optional resolved compose storage visibility remains scaffold-only compose
shape rather than live docker inspect evidence, and the optional live docker
inspect shared-storage mount evidence is mount evidence only rather than
artifact-write proof, Python stop-writing proof, rollback proof,
cleanup-handoff completion, or storage/artifact ownership transfer. No truthful
live cleanup-handoff proof runner can be claimed yet. The cleanup handoff
current summary probe materializes typed prerequisite evidence and compact JSON
for audit capture only; even with downstream reference options present it does
not prove live cleanup handoff and keeps storage/artifact handoff, broad `/api`,
and Python retirement false.
The same audit now also binds the existing Rust cleanup-handoff feasibility
readiness materializer/probe; the expected stop line is
`cleanup_handoff_feasibility_rust_readiness_ready=true`, while
cleanup authority handoff, old Python cleanup disablement, storage/artifact
handoff, route-owner manifest storage flip, external signoff, rollback after a
real handoff, broad `/api` cutover, Phase 5 decommission, and Python retirement
remain false.
`backup.py` now routes Python cleanup through `cleanup_old_backups_if_enabled`
and `cleanup_old_exports_if_enabled`,
`storage-mixed-old-new-artifact-drill-20260331.md` still says it does **not**
enable any Rust cleanup path, and `route-owner-manifest-v0.md` still keeps
storage/artifact owner = Python. That scaffold is not old-cleaner disablement
proof or cleanup-handoff completion, so no truthful live cleanup-handoff proof
runner can be claimed yet.

This verification maps cleanup-handoff feasibility truth only:

- it records cleanup handoff current summary probe serialization; it does **not** prove live cleanup handoff
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove cleanup-handoff owner path
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Cleanup-handoff missing-primitives audit

Run
`python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir .omx/artifacts/cleanup-handoff-missing-primitives-audit`
to confirm `storage-migration-adr-template.md`,
`storage-mixed-old-new-artifact-drill-20260331.md`,
`cleanup-authority-live-field-evidence-20260407.md`,
`route-owner-approval-packet-20260328.md`,
`phase5-decommission-blockers-20260329.md`,
`prepare_backend_rust_tmp_drill_stack.py`, and `verification-evidence.md`
still keep the current `blackbox-rust-drill` tmp stack scoped as operational
context only rather than a truthful cleanup-handoff proof runner. The audit now
also binds `cleanup_missing_primitives_readiness_probe.rs` and requires
`cleanup_missing_primitives_readiness_probe_ready=true` as Rust blocker-shape
evidence only; this proves neither cleanup handoff nor storage handoff nor
Python retirement, even after the repo-side helper gained an optional Rust
cleanup-owner candidate mount scaffold. The current cleanup flags are still
precondition helpers only:
`PYTHON_STORAGE_CLEANUP_ENABLED` remains default `True`, and
`RUST_STORAGE_CLEANUP_OWNER_ENABLED` remains default `False`; enabling the Rust
cleanup-owner switch in `candidate_write` can only support future owner-switch
evidence and does not prove old-cleaner disablement or cleanup-handoff
completion. The Rust cleanup handoff evaluator now requires a per-artifact
`old_cleanup_path_disabled_observations` matrix with both old-cleaner-disabled
evidence and no-duplicate-deletion/orphan evidence for every cleanup artifact
class; a legacy aggregate cleanup-disablement reference alone remains
insufficient. The evaluator also returns a per-artifact
`artifact_class_evidence` readiness matrix, so partial backup/export/restore/
upload evidence can be tracked as evidence-status rows without implying global
cleanup-handoff readiness. The Python candidate_write client now validates that
matrix plus the Phase 3 non-claim stop-line before accepting cleanup handoff
evaluator responses, which keeps future proof runners from trusting malformed
or owner-transfer-shaped evidence packets. The restore handoff evidence proof-gate
is packet-only and does not prove live old-consumer shutdown, queue drain, or
cleanup/storage owner transfer. Today this audit must still report
`proof_runner_supported =
false` plus the exact five missing primitives:

- new owner writes every artifact class
- old owner stops creating new artifacts
- old cleanup path disablement
- rollback discoverability after a real handoff
- external storage sign-off

Its ready-now next steps stay equally narrow: keep the current tmp stack framed
as operational context only, treat the optional Rust cleanup-owner candidate
mount scaffold, optional Rust artifact-worker storage scaffold, and optional
resolved compose storage visibility as preparation context rather than live
docker inspect evidence or owner-switch proof, keep the generated compose
result framed as scaffold-only compose shape instead of live docker inspect
evidence, then
record real owner-write proof, old-owner stop-writing proof, live old-cleaner
disablement proof, a real post-handoff rollback/discoverability drill, and the
external storage verdict before any truthful cleanup-handoff rollback support
claim.

This verification maps cleanup-handoff missing primitives only:

- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove any Rust cleanup path
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove external approver sign-off
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

`python3 scripts/audit_backend_rust_cleanup_handoff_backup_packet_truth.py --artifacts-dir .omx/artifacts/cleanup-handoff-backup-packet-truth-audit`
now builds the backup/export cleanup handoff evidence packet from the existing
Phase E backup stop-writing, same-artifact Python rollback, disabled
cleanup-window, export stop-writing, and export same-artifact Python rollback
artifacts. The generated packet can populate the complete
`artifact_class_evidence` row for `backup_artifact` plus `export_artifact`
write/rollback/stop-writing evidence. Its export cleanup-disabled live precheck
records that the cleanup-owner switch skips synthetic backup/export cleanup, but
the accepted Rust-only export artifact is absent from the checked live stacks.
The fresh cleanup-owner export cleanup-disabled candidate runner creates a newly
generated Rust export artifact, runs the same-artifact cleanup-owner skip probe,
and proves it remains listable/downloadable. It is not the published
stop-writing acceptance artifact, so it remains a partial evidence packet only:

- it does **not** prove cleanup-handoff completion
- it does **not** prove export cleanup-path disablement
- it does **not** prove export/restore/upload artifact-class cleanup handoff readiness
- it does **not** prove global rollback discoverability after a real handoff
- it does **not** prove external storage sign-off
- it does **not** prove route-owner manifest storage flip
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Media/image owner-boundary truth audit

G038 media route-family checkpoint evidence: `backend/app/main.py` no longer imports or includes `media.router`; `backend/app/routers/media.py` is compatibility/reference only, while gateway-routed Rust GET/OPTIONS `/api/v1/media`, POST/OPTIONS `/api/v1/media/upload`, and UUID GET/DELETE/OPTIONS `/api/v1/media/{media_id}` remain in `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`. This does not prove generated-image runtime ownership, media auto-tag/Vision side-effect ownership, broad storage/artifact handoff, broad `/api` cutover, Phase 5 decommission, or Python retirement.


Run
`python3 scripts/audit_backend_rust_media_owner_truth.py --artifacts-dir .omx/artifacts/media-owner-truth-audit`
to confirm `backend/app/services/chat.py`,
`backend/app/services/image_gen.py`,
`backend/app/routers/media.py`,
`backend/app/services/media.py`,
`backend/app/models/media.py`,
`backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`,
`route-owner-manifest-v0.md`, and
`phase5-decommission-blockers-20260329.md` still keep the media/image pipeline
grounded as generated-image/runtime plus storage residual truth while the public-route-family matrix row
records that the `/api/v1/media` row is `readiness_mode=route_family_retired_python_rollback` and `cutover_ready=false`
with gateway-routed Rust media metadata-list/upload/file-serving/delete as a no-mounted-Python-rollback route family and pending broad route-owner, job-semantics, storage-migration, and shadow-review approvals, while treating Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust
candidate_write metadata guard + storage-path materialization plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, and the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool plus generated-image link-failure rollback of the just-created Rust upload composite asset/file as prep only rather than drifting into
owner-transfer claims. The Rust upload composite prep now also has checksum/content SHA-256 matching plus a declared
common image/pdf/video/audio MIME unknown-signature guard for common PNG complete IHDR chunk boundary/JPEG SOF/GIF complete logical screen/WebP sized primary chunks/AVIF/PDF version line header plus known sized MP4 video ftyp boxes/M4A sized ftyp box/WebM EBML-sized DocType/Ogg page header plus laced payload/MP3 ID3v2 declared payload/MPEG frame-length/AAC ADTS frame header/WAV RIFF-sized fmt chunk/FLAC STREAMINFO block payload claims
while non-common types remain Python-libmagic-gated before production/candidate_write Rust upload composites.

This verification maps media/image owner-boundary truth only:

- it does **not** prove image job runtime ownership handoff
- it does **not** prove generated-image `MediaAsset` / `MessageMedia` ownership handoff
- it does **not** prove media auto-tag/Vision side-effect ownership
- it does **not** prove broad storage/artifact ownership handoff
- it does **not** prove `MessageMedia` ownership
- it does **not** prove generated-image storage ownership transfer
- it does **not** prove route-family-complete public media cutover for generated-image/runtime paths
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Export/restore owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_export_restore_owner_truth.py --artifacts-dir .omx/artifacts/export-restore-owner-truth-audit`
to confirm `backend/app/services/backup.py`,
`backend/app/services/backup_catalog.py`,
`backend/app/services/backup_restore.py`, and
`phase5-decommission-blockers-20260329.md` still keep export/restore runtime,
archive/storage visibility, and restore/import closeout grounded as Python-owned
truth rather than drifting into handoff claims. The focused restore_user_task
closeout regressions now pin completed/failed AsyncJob closeout as Python-owned
before any future restore runtime transfer.

This verification maps export/restore owner-boundary truth only:

- it does **not** prove backup/export/restore runtime ownership handoff
- it does **not** prove archive/storage ownership handoff
- it does **not** prove restore/import status closeout handoff
- it does **not** prove broad public `/api/v1/data` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup/restore vector-rebuild follow-up truth audit

Run
`python3 scripts/audit_backend_rust_backup_restore_followup_truth.py --artifacts-dir .omx/artifacts/backup-restore-followup-truth-audit`
to confirm `backend/app/services/backup_restore.py`,
`backend/app/services/rust_candidate_write.py`,
`rust/crates/api-shell/src/runtime_domain_ownership.rs`,
`route-owner-manifest-v0.md`,
`phase3-prereq-execution-plan.md`, and
`phase5-decommission-blockers-20260329.md` still keep the landed
`backup_restore_vector_rebuild_followup` anchor grounded as Rust internal
follow-up only beneath Python-owned archive/storage, restore/import closeout,
public `/api/v1/data`, and storage/artifact rollback truth.

This verification maps backup/restore vector-rebuild follow-up truth only:

- it does **not** prove backup/export/restore runtime ownership handoff
- it does **not** prove archive/storage ownership handoff
- it does **not** prove restore/import status closeout handoff
- it does **not** prove public `/api/v1/data` cutover
- it does **not** prove storage/artifact rollback handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

Current shared D2 runtime prep stays equally narrow: `backend/app/routers/backup.py`
still creates the public export/import `AsyncJob` records,
`backend/app/services/backup.py::export_user_task` still owns export job
status/result writes plus `_export_user_data/_write_archive/_uploads_dir`, and
`backend/app/services/backup_restore.py` still owns restore/import closeout
while the Rust `backup_restore_vector_rebuild_followup` anchor stays internal
only. This prep is **not** export runtime handoff, **not** restore runtime
handoff, **not** storage/artifact handoff, and **not** public `/api` cutover.

## Backup public-helper truth audit

Run
`python3 scripts/audit_backend_rust_backup_public_helper_truth.py --artifacts-dir .omx/artifacts/backup-public-helper-truth-audit`
to confirm `backend/app/routers/backup.py`,
`backend/app/services/rust_candidate_write.py`,
`rust/crates/api-shell/src/app.rs`,
`rust/crates/api-shell/src/public_api/backup.rs`,
`rust/crates/api-shell/src/public_api/mod.rs`,
`route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the Rust
backup helper contract catalogs still keep the backup public helper family
grounded as exact response materializers beneath the shipped narrow backup
public-read/download/status GET boundary while write/runtime/storage residuals
remain outside helper evidence.

This verification maps backup public-helper truth only:

- it does **not** prove backup/export/restore write ownership handoff
- it does **not** prove backup/export/restore runtime ownership handoff
- it does **not** prove export file-serving or archive/storage ownership handoff
- it does **not** prove restore/import executor handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup creation / cron owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-creation-cron-owner-truth-audit`
to confirm `backend/app/services/backup.py`,
`backend/app/services/backup_catalog.py`,
`backend/app/config.py`,
`backend/app/taskiq_scheduler.py`,
`rust/crates/api-shell/src/backup_cron_schedule.rs`,
`rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`,
`route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and
`phase3-prereq-execution-plan.md` still keep the current split boundary
grounded: exact-match public backup trigger plus candidate_write cron producer
delegation can now land on Rust, the cron producer branch validates the Rust
start response identity before reporting a success result, and the default-on
`PYTHON_BACKUP_CRON_ENABLED` gate provides a future old-emitter stop-writing
control surface. The Rust backup cron schedule plan is current Phase 2 prep only: it materializes Rust-side candidate
backup-start requests and scheduler lease input and the lease-gated dispatch
helper only allows candidate dispatch after an acquired scheduler lease
decision, while the scheduler owner-flip guard requires job-semantics approval,
live scheduler uniqueness proof, old-emitter shutdown proof, no-dual-scheduler
evidence, rollback behavior, in-flight duplicate policy, and Python rollback
target verification before any serial scheduler owner flip, without integrating
the scheduler, handing off backup artifacts, or retiring Python. Backup artifact
creation/cleanup/storage owner chain and scheduler wiring remain Python-owned /
Python-gated rather than drifting into owner-transfer claims.
The persistent gated Rust backup-cron scheduler runtime unit is now also
source-bound as runtime-unit readiness below scheduler owner transfer; it does
not prove old-emitter shutdown or no-dual-scheduler production proof.

This verification maps backup creation / cron owner-boundary truth only:

- it records that candidate dispatch only materializes after an acquired scheduler lease decision; it does **not** prove backup runtime migration to Rust
- it records that `PYTHON_BACKUP_CRON_ENABLED` defaults on and can skip Python backup cron when explicitly disabled; it does **not** prove old-emitter shutdown
- it does **not** prove backup artifact ownership handoff
- it does **not** prove scheduler owner transfer
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup creation cron live candidate-start evidence

Run `docs/backend-rust/backup-creation-cron-live-candidate-start-20260523.md`
for the exact live `docker compose exec` refresh command and cleanup sequence
that rebuilt `blackbox-api` from the current workspace, switched the live
client env to `candidate_write`, created a temporary user in the local dev DB,
and confirmed `create_candidate_backup_start(...)` returned a pending job
response before the temp job and temp user were removed.

This live evidence maps backup creation cron candidate-start proof only:

- it proves the live Rust candidate-write backup-start path can return a pending job response
- it proves the refreshed `blackbox-rust-drill` stack can expose the current `create_candidate_backup_start` implementation
- it does **not** prove backup cron ownership handoff
- it does **not** prove scheduler ownership transfer
- it does **not** prove backup artifact ownership handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Backup creation cron live duplicate-suppression observation

Run
`docs/backend-rust/backup-creation-cron-live-duplicate-suppression-20260523.md`
for the exact live Redis duplicate-probe commands against the current
`blackbox-rust-drill` Redis container and the still-running Python scheduler
container status.

This live evidence maps backup cron scheduler uniqueness observation only:

- it proves the live Redis lease rejects a second claim for the same backup
  cron scheduler key
- it proves the first lease holder remains current owner while the TTL is
  active
- it does **not** prove old-emitter shutdown
- it does **not** prove same-schedule no-dual-scheduler production observation
- it does **not** prove backup cron ownership handoff
- it does **not** prove scheduler ownership transfer
- it does **not** prove Python retirement

## Moments/diary cron live duplicate-suppression observation

Run
`docs/backend-rust/moments-diary-cron-live-duplicate-suppression-20260523.md`
for the exact live Redis duplicate-probe commands against the current
`blackbox-rust-drill` Redis container and the still-running Python scheduler
container status.

This live evidence maps moments/diary scheduler uniqueness observation only:

- it proves the live Redis lease rejects a second claim for the same moments
  cron scheduler key
- it proves the live Redis lease rejects a second claim for the same diary
  cron scheduler key
- it proves the first lease holder remains current owner while the TTL is
  active
- it does **not** prove old-emitter shutdown
- it does **not** prove same-schedule no-dual-scheduler production observation
- it does **not** prove moments cron ownership handoff
- it does **not** prove diary cron ownership handoff
- it does **not** prove scheduler ownership transfer
- it does **not** prove Python retirement

## Python cron live stop-writing evidence

Run `docs/backend-rust/python-cron-stop-writing-live-20260523.md` for the
exact live `docker exec` probe that ran the actual Python backup, moments, and
diary cron task entrypoints inside the live `blackbox-rust-drill` API
container with the cron gates disabled.

This live evidence maps Python cron stop-writing proof only:

- it proves the live Python backup cron task short-circuits with
  `python_backup_cron_disabled`
- it proves the live Python moments cron task short-circuits with
  `python_moments_cron_disabled`
- it proves the live Python diary cron task short-circuits with
  `python_diary_cron_disabled`
- it does **not** prove scheduler ownership transfer
- it does **not** prove same-schedule no-dual-scheduler production observation
- it does **not** prove Python worker shutdown
- it does **not** prove Python retirement

## Scheduler handoff evaluator live reachability

Run
`docs/backend-rust/scheduler-handoff-evaluator-live-reachability-20260523.md`
for the exact live Rust API refresh and internal-service probe that made
`/_internal/candidate-write/scheduler/handoff/evaluate` reachable in the
current `blackbox-rust-drill` stack.

This live evidence maps scheduler handoff evaluator reachability only:

- it proves the refreshed live Rust API answers the scheduler handoff evaluator
  route with HTTP 200
- it proves the evaluator keeps `scheduler_handoff_evidence_ready=false` when
  Python old-emitter shutdown proof and no-dual-scheduler evidence are missing
- it does **not** prove scheduler ownership transfer
- it does **not** prove old-emitter shutdown
- it does **not** prove same-schedule no-dual-scheduler production observation
- it does **not** prove Python worker shutdown
- it does **not** prove Python retirement

## Moments/diary cron owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-owner-truth-audit`
to confirm `backend/app/services/moments.py`,
`backend/app/services/diary.py`,
`backend/app/config.py`,
`backend/app/taskiq_scheduler.py`,
`backend/app/routers/diary.py`,
`rust/crates/api-shell/src/public_api/diary.rs`,
`backend/app/routers/moments.py`,
`rust/crates/api-shell/src/public_api/moments.rs`,
`rust/crates/api-shell/src/moments_diary_cron_schedule.rs`,
`rust/crates/api-shell/src/scheduler_owner_flip_guard.rs`,
`backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json`,
`route-owner-manifest-v0.md`, and
`phase3-prereq-execution-plan.md` still keep scheduled execution, cron
evaluation, auto-post/auto-generation semantics, cron generation, TaskIQ worker execution, and moments
AI-reply worker traffic grounded as Python-owned truth while manual HTTP diary/moments generation now routes through Rust-owned POST/OPTIONS gateway exceptions and the
`/api/v1/moments + /api/v1/diary` row remains `readiness_mode=public_http_route_family_retired_python_rollback` and `cutover_ready=false`
with pending route-owner, job-semantics, and shadow-review approvals, while Rust handles
GET/OPTIONS diary reads, POST/OPTIONS diary manual generation, moments feed/interactions reads, POST/OPTIONS moments manual generation, and like/comment POST/OPTIONS writes through narrow nginx
exceptions rather than cron/worker/scheduler owner-transfer claims. Rust moments/diary cron
schedule plan is Phase 2 prep only: it materializes candidate dispatch inputs
plus scheduler lease input and the lease-gated dispatch helper only allows
candidate dispatch after an acquired scheduler lease decision; the candidate
scheduler preview materializes Rust worker-message, worker-envelope,
reliable-queue message, and reliable-queue enqueue command-shape previews
without enqueueing workers, executing workers, or writing moments/diary records;
the gated enqueue-once role is candidate_write-only and requires explicit
PYTHON_MOMENTS_CRON_ENABLED=false, PYTHON_DIARY_CRON_ENABLED=false, and
RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED=true; it enqueues only lease-gated
reliable-queue messages to the configured Rust moments/diary queues and does
not execute workers, call LLMs, write AIMoment/AIDiaryEntry rows, prove Python
worker or scheduler shutdown, prove no-dual-consumer/no-dual-scheduler
production state, transfer scheduler/runtime ownership, broaden /api, or retire
Python; the gated duplicate-probe role is candidate_write-only and requires
explicit PYTHON_MOMENTS_CRON_ENABLED=false, PYTHON_DIARY_CRON_ENABLED=false,
and RUST_MOMENTS_DIARY_CRON_DUPLICATE_PROBE_ENABLED=true; it acquires each Rust
moments/diary scheduler lock once and immediately probes the same lock for
Redis duplicate suppression without reading candidates, enqueueing workers,
calling LLMs, writing AIMoment/AIDiaryEntry rows, proving Python TaskIQ
scheduler shutdown, proving no-dual-scheduler production state, transferring
scheduler/runtime ownership, broadening /api, or retiring Python; the scheduler
owner-flip guard requires job-semantics approval, live scheduler uniqueness
proof, old-emitter shutdown proof, no-dual-scheduler evidence, rollback
behavior, in-flight duplicate policy, and Python rollback target verification
before any serial scheduler owner flip; default-on
`PYTHON_MOMENTS_CRON_ENABLED` and `PYTHON_DIARY_CRON_ENABLED` gates provide
future old-emitter stop-writing control surfaces without replacing Python
scheduler/runtime ownership.
`PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` provide
default-on future stop-consuming control surfaces for Python moments publish /
AI-reply and diary generation workers without proving worker shutdown.

This verification maps moments/diary cron owner-boundary truth only:

- it records gateway-routed Rust diary GET/OPTIONS read traffic and POST/OPTIONS manual generation traffic; it is not cron generation or TaskIQ diary worker ownership
- it records gateway-routed Rust moments feed/interactions GET/OPTIONS, POST/OPTIONS manual generation, and like/comment POST/OPTIONS traffic; it is not cron generation, TaskIQ moment worker execution, or AI-reply worker ownership
- it records that candidate dispatch only materializes after an acquired scheduler lease decision; it does **not** prove moments cron runtime migration to Rust
- it records Rust worker-message, worker-envelope, reliable-queue message, and reliable-queue enqueue command-shape previews only; it does **not** prove worker enqueue or execution
- it records gated Rust reliable-queue enqueue-once for moments/diary cron; it does **not** prove worker execution, LLM calls, AIMoment/AIDiaryEntry row writes, Python worker or scheduler shutdown, no-dual-consumer/no-dual-scheduler production state, scheduler/runtime ownership transfer, broad `/api`, or Python retirement
- it records gated Rust duplicate-probe for moments/diary cron scheduler locks; it does **not** prove Python TaskIQ scheduler shutdown, no-dual-scheduler production state, scheduler/runtime ownership transfer, broad `/api`, or Python retirement
- it records that `PYTHON_MOMENTS_CRON_ENABLED` and `PYTHON_DIARY_CRON_ENABLED` default on and can skip their Python cron tasks when explicitly disabled; it does **not** prove old-emitter shutdown
- it records that `PYTHON_MOMENTS_WORKER_ENABLED` and `PYTHON_DIARY_WORKER_ENABLED` default on and can skip their Python moments/diary workers when explicitly disabled; it does **not** prove moments/diary Python worker shutdown
- it does **not** prove diary cron runtime migration to Rust
- it does **not** prove diary cron generation or TaskIQ diary worker handoff
- it does **not** prove moments cron generation, TaskIQ moment worker execution, or AI-reply worker ownership transfer
- it does **not** prove scheduler owner transfer
- it does **not** prove auto-post or auto-generation handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

Current shared Phase D cron-domain prep stays equally narrow: keep backup cron
and moments/diary cron in preparation-only status while
`job-semantics-adr-template.md`'s cron single-run semantics are turned into a
reviewable uniqueness-proof bundle naming the lease/lock owner, observation
command, and rollback behavior. That prep is **not** a serial owner flip,
**not** a scheduler handoff, and **not** additional Phase 5 progress.

## Table-fill / auto-fill orchestration owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-auto-fill-owner-truth-audit`
to confirm `backend/app/services/table_fill.py`,
`backend/app/services/rag/writeback.py`,
`backend/tests/unit/services/test_table_fill_autofill.py`,
`backend/tests/unit/rag/test_writeback.py`,
`route-owner-manifest-v0.md`,
`memory-rebuild-runtime-phase-c-blockers-20260331.md`,
`phase5-decommission-blockers-20260329.md`, and
`phase3-prereq-execution-plan.md` still keep table-fill / auto-fill trigger
gating, record mutation, and memory_writeback finalize follow-up grounded as
Python-owned truth rather than drifting into Rust application/orchestration
handoff claims.

This verification maps table-fill / auto-fill orchestration owner-boundary
truth only:

- it does **not** prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path
- it does **not** prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path
- it does **not** prove public auto_fill_if_due route cutover or broad table-fill orchestration cutover
- it does **not** prove scheduler, schema, or storage owner handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Long-tail CRUD owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_long_tail_crud_owner_truth.py --artifacts-dir .omx/artifacts/long-tail-crud-owner-truth-audit`
to confirm `backend/app/main.py`,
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
`phase3-prereq-execution-plan.md` keep current long-tail public route-family
retirement truth explicit: `backend/app/main.py` no longer imports or mounts the
long-tail public routers, and characters, calendar, stickers, user-profiles,
provider/model/prompt/settings, and exact `/api/v1/error-reports` create are
Rust-owned route families with no mounted Python rollback target.

This verification maps long-tail CRUD owner-boundary truth only:

- it does **not** prove generated-image/media Vision or broad storage/artifact ownership handoff
- it does **not** prove cron/TaskIQ diary or moments runtime handoff
- it does **not** prove auto_fill_if_due/table_fill-all/writeback finalize ownership transfer
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Admin owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_admin_owner_truth.py --artifacts-dir .omx/artifacts/admin-owner-truth-audit`
to confirm `backend/app/main.py`,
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
`phase3-prereq-execution-plan.md` now keep admin GET/OPTIONS reads plus the system-settings PATCH, error-log DELETE, cleanup trigger POST, task-default assignment PATCH, and narrow maintenance-worker cleanup runtime as Rust-owned admin route-family evidence with no mounted Python admin rollback target
while scheduler ownership, non-maintenance worker/runtime execution, storage/artifact handoff, admin/auth boundary merge, broad `/api`, and Python cleanup_error_logs_task compatibility/reference fallback remain explicit nonclaims
rather than drifting into Rust admin runtime/Python-retirement claims; `PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED` is a default-on compatibility control surface only, not emitter shutdown proof.

This verification maps admin owner-boundary truth only:

- it does **not** prove broad Rust admin write/runtime cutover
- it does **not** prove broad Rust admin runtime transfer beyond maintenance cleanup
- Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target
- it does **not** prove error-log cleanup emitter shutdown
- it does **not** prove admin/auth boundary merge
- it does **not** prove broader remaining-domain migration claim
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Provider credentials / validation owner-boundary truth audit

Run
`python3 scripts/audit_backend_rust_provider_credentials_owner_truth.py --artifacts-dir .omx/artifacts/provider-credentials-owner-truth-audit`
to confirm `backend/app/main.py`,
`backend/app/routers/providers.py`,
`backend/app/services/provider_validation.py`,
`backend/tests/api/test_providers_router.py`,
`backend/tests/contracts/test_provider_validation_contracts.py`,
`backend/tests/fixtures/rust_parity/provider_validation_contracts.json`,
`rust/crates/provider-gateway/src/validation.rs`,
`route-owner-manifest-v0.md`, and
`phase3-prereq-execution-plan.md` still keep provider credential CRUD and
stored-credential official validation grounded as a narrow Rust exception while
custom base_url probing and provider runtime migration remain out of scope.

This verification maps provider credentials / validation owner-boundary truth
only:

- it does **not** prove provider credential CRUD/official-validation exception into full provider runtime migration
- it does **not** prove Rust provider runtime migration
- it does **not** prove provider/auth boundary merge
- it does **not** prove broader remaining-domain migration claim
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Storage approval-readiness truth audit

Run
`python3 scripts/audit_backend_rust_storage_approval_readiness_truth.py --artifacts-dir .omx/artifacts/storage-approval-readiness-truth-audit`
to confirm `storage-migration-adr-template.md`,
`route-owner-approval-packet-20260328.md`,
`cleanup-authority-live-field-evidence-20260407.md`,
`scripts/audit_backend_rust_cleanup_authority_truth.py`,
`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, and
`phase5-decommission-blockers-20260329.md` still keep storage migration at
approval-ready plus approver-pending state, with cleanup authority still
frozen as a Python-owned stop line and the recorded live worker-backed cleanup
execution still framed as present-state Python ownership only, rather than
drifting into handoff claims.
The same audit now also binds the executable Rust approval-chain
materializer/probe pair
`rust/crates/api-shell/src/storage_approval_readiness.rs` and
`rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs`; the
expected Rust readiness stop line is
`storage_approval_rust_readiness_ready=true`, while the materializer and probe
still keep storage/artifact handoff, live cleanup handoff, broad `/api`
cutover, and Python retirement false.
This verification also keeps the reviewer-facing storage signoff chain honest
about the same `blackbox-rust-drill` tmp stack still having degraded postgres
and API siblings during that probe, while the later same-stack repaired live
boot/repair evidence remains operational context only rather than approval or
handoff proof. It also keeps the current shared-storage visibility
explicit: the Python storage-visible services and the current Rust services
all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in
`docker inspect`. The current same-stack
Python cleanup probe still remains present-state operational context only, not
rollback discoverability after a real handoff or a rollback-capable
control plane; that future claim still requires a dedicated post-handoff
cleanup rollback drill artifact.

This verification maps storage approval-readiness truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove external approver sign-off
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Tmp drill materialization helper

Run
`python3 scripts/prepare_backend_rust_tmp_drill_stack.py --artifacts-dir .omx/artifacts/backend-rust-tmp-drill-entrypoint --tmp-root .omx/artifacts/backend-rust-tmp-drill-entrypoint/tmp-root --env-output-path .omx/artifacts/backend-rust-tmp-drill-entrypoint/blackbox-rust-drill.env --override-output-path .omx/artifacts/backend-rust-tmp-drill-entrypoint/blackbox-rust-drill.override.yml`
to confirm the repo can re-materialize a compose-safe env file, tmp bind-mount
override, and exact `docker compose` start command for the current
`blackbox-rust-drill` recovery entrypoint without mutating the live `/tmp`
files during verification. Add
`--include-rust-cleanup-owner-candidate-mounts` when you need the optional
Rust cleanup owner candidate mount scaffold in that generated override shape,
add `--include-rust-artifact-worker-mounts` when you need the optional Rust
export/backup/restore artifact worker storage scaffold for a future isolated
shipped-worker write drill sharing the same tmp storage root across Rust public
artifact serving, Rust artifact workers, and Python rollback/discoverability
services,
add `--enable-rust-restore-executor --disable-python-restore-worker` when you
need the generated env file to express the restore handoff probe's candidate
Rust executor / old Python consumer shutdown intent,
and add `--emit-resolved-compose-storage-visibility` when you also need
`docker compose config --format json` to record resolved storage visibility for
that generated env/override pair, including
`rust_artifact_worker_storage_mount_services` and the broader
`rust_artifact_storage_mount_services` set. Add
`--emit-live-docker-inspect-storage-visibility` only after the matching
`docker compose up -d ...` command has started or recreated the tmp stack when
you need live docker inspect shared-storage mount evidence for the Python,
candidate Rust cleanup-owner, Rust public artifact-serving, and Rust artifact
worker containers.

This verification maps repo-side tmp drill entrypoint only:

- it does **not** prove same-stack postgres/bootstrap recovery
- it does **not** prove same-stack API recovery
- it does **not** prove live docker inspect evidence
- live docker inspect storage visibility, when emitted, proves mount visibility
  only
- it does **not** prove artifact writes
- it does **not** prove a live Rust cleanup owner switch
- it does **not** prove live shipped-worker artifact proof
- it does **not** prove Python stop-writing proof
- it does **not** prove rollback discoverability after a real handoff
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

The optional Rust cleanup owner candidate mount scaffold only makes the
repo-side override shape express candidate Rust storage visibility for future
drills. The optional Rust export/backup/restore artifact worker storage scaffold only
makes the repo-side override shape express the shared-storage precondition
across Rust public artifact serving, Rust artifact workers, and Python
rollback/discoverability services for a later isolated shipped-worker artifact
proof. The optional resolved compose storage visibility only records the
scaffold-only compose shape for that generated pair; none of these options by
itself flips owner truth, proves live shipped-worker artifact writes, proves
Python stop-writing, disables Python cleanup, or creates rollback evidence.
Treat optional resolved compose storage visibility as preparation context rather
than live docker inspect evidence or owner-switch proof. Treat optional live
docker inspect storage visibility as mount evidence only rather than
artifact-write proof, Python stop-writing proof, rollback proof, or
owner-switch proof.

## Batch A evidence packet materialization helper

Run
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode combined --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-combined --attempt-id combined-sample`
or
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode export-only --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-export --attempt-id export-sample`
or
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode backup-only --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-backup --attempt-id backup-sample`
to confirm the repo can materialize the current combined/export-only/backup-only
Batch A packet scaffold directly from the existing template/stub tree into a
dedicated artifact directory while keeping `candidate_ready = false` and
`ownership_handoff_claimable = false` in the generated packet summary layer.
This helper records scaffold-only packet preparation so a future live attempt
can start from copied files instead of reconstructing the tree by hand.

Run
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode combined --populate-current-owner-baseline --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-grounded --attempt-id grounded-sample`
to confirm the same helper can additionally ground the current repo owner
baseline into the generated packet: shared pre-switch owner truth, export/backup
pre-switch Python producer notes, per-class `rust-write-proof/published-baseline-status.md`, and rollback-grounding step files are
materialized from current repo truth while the readiness flags remain false.
That baseline also keeps the newer export truth explicit: repo-side Rust public
trigger/download contracts exist, and exact-match shipped trigger + download
ingress is now Rust while storage/artifact ownership still remains Python. The
same grounding now also keeps the truthful artifact-worker published baseline /
rollback pair `v0.2.12` / `v0.2.13` explicit for
`blackbox-rust-export-worker` / `blackbox-rust-backup-worker` while still
freezing its insufficiency for shipped-path write proof, Python stop-writing
proof, and real-handoff rollback discoverability. This grounding pass is still
repo-side baseline preparation only.

The companion Batch A first-live evidence shape and export-first instance shape
must keep the same boundary: repo-side Rust public export trigger/download
contracts may already exist before live evidence, but that presence alone is
still not shipped trigger/download owner-flip proof.

Run
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode combined --populate-current-owner-baseline --populate-local-artifact-baseline --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-local-artifact --attempt-id local-artifact-sample`
to confirm the helper can also ground the generated packet from the already-recorded
local repo-head Phase E export/backup live proof bundles plus the matching
rollback supplements: `rust-write-proof/{command,stdout,artifact-path,producer-identity,list-visibility-after-write}`
and the companion Python stop-writing / rollback follow-up leaves can now be
filled from those existing repo-local artifacts so the same export or backup
artifact stays traceable across trigger/poll/download/storage and rollback-side
discoverability files without rerunning the local stack. This grounding still
records repo-local bundle evidence only; it does **not** prove published/shipped
write ownership, Python stop-writing proof, completion-grade rollback proof,
storage/artifact handoff, Phase 5 decommission, or Python retirement.

Run
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode combined --populate-current-owner-baseline --populate-compatibility-probe --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-compatibility --attempt-id compatibility-sample`
or
`python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode export-only --populate-current-owner-baseline --populate-compatibility-probe --artifacts-dir .omx/artifacts/backend-rust-batch-a-evidence-packet-export-compatibility --attempt-id export-compatibility-sample`
to confirm the helper can also run the existing Rust
`storage_mixed_artifact_probe` and fill the compatibility-only
`rust-write-proof/{command,stdout,artifact-path,producer-identity,list-visibility-after-write}`
captures into the generated combined/export-only packet while all readiness flags remain
false. The same probe grounding can also fill the companion Python
stop-writing / rollback follow-up files as explicit not-attempted proof-shape
placeholders from that probe snapshot. This probe grounding still records
compatibility evidence only at a probe storage root, not a live owner flip.
When overriding `--probe-user-id` or `--probe-export-job-id`, both values must be UUIDs because the underlying `storage_mixed_artifact_probe` parses them with `Uuid::parse_str(...)`; invalid values now fail fast in the helper before any Rust subprocess is launched or any Batch A packet scaffold is materialized.

This verification maps repo-side Batch A packet scaffold materialization only:

- it does **not** prove live Batch A evidence
- it does **not** prove live Rust write proof
- it does **not** prove Python stop-writing proof
- it does **not** prove rollback discoverability after real handoff
- it does **not** prove rollback discoverability after a real handoff
- it does **not** prove rollback discoverability after real handoff
- it does **not** prove rollback discoverability after real handoff
- it does **not** prove completion-grade published/shipped rollback proof
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove cleanup-handoff completion
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Batch A live candidate selection audit

Run
`python3 scripts/audit_backend_rust_batch_a_live_candidate_selection.py --artifacts-dir .omx/artifacts/batch-a-live-candidate-selection-audit`
to confirm the current repo still selects exports as the first truthful Batch A
live owner-flip candidate: the export lane is still a single route-driven
export write path, while backups now have public/manual + cron producer
transfer on the shipped path but still keep backup archive/storage/cleanup
ownership plus rollback discoverability below handoff proof, and the landed
backup public-read hybrid remains read/control-plane context only.

This verification maps candidate selection only:

- it does **not** prove live Rust write proof
- it does **not** prove Python stop-writing proof
- it does **not** prove rollback discoverability after a real handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Batch A export-first live writer feasibility audit

Run
`python3 scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-export-first-live-writer-feasibility-audit`
to confirm exports may be the first truthful Batch A live owner-flip candidate
and the repo now has a real internal Rust export runtime primitive: `rust/crates/runtime-kernel/src/candidate_write.rs`
now exposes `export_artifact`, `rust/crates/api-shell/src/app.rs` now adds
`/_internal/candidate-write/export/start`, and the Rust runtime now has a
dedicated export worker lane that can write compatible export archives and
close `async_jobs`. Rust public API now also exposes a
public Rust `POST /api/v1/data/export` endpoint plus
`GET /api/v1/data/export/{job_id}/download`, and gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python for the shipped export path. Rust public trigger/download ingress and internal export runtime are landed, while Python still owns archive discoverability/storage owner chain and rollback target semantics beneath the same shipped-path split.

Focused repo-side runtime helper proofs for this same slice also include:

- `cd rust && cargo test -p blackbox-api-shell candidate_write_mode_executes_export_runtime_via_repo --quiet`
- `cd rust && cargo test -p blackbox-api-shell read_only_parity_blocks_export_runtime_execution --quiet`
- `cd rust && cargo test -p blackbox-api-shell write_export_archive_packs_data_json_and_upload_files --quiet`
- `cd rust && cargo test -p blackbox-api-shell cleanup_old_exports_removes_oldest_archives_beyond_keep_limit --quiet`
- `cd rust && cargo test -p blackbox-api-shell start_export_runtime_marks_job_failed_when_queue_enqueue_fails --quiet`
- `cd rust && cargo test -p blackbox-api-shell async_job_export_history --quiet` (locks completed export-history `download_ready=true` plus sanitized failed-export error materialization semantics)
- `cd rust && cargo test -p blackbox-api-shell public_api::backup --quiet` (includes completed export history `download_ready=true` plus sanitized failed-export error public-shape coverage)

These commands prove repo-side execute gating, archive packing, and export retention cleanup behavior, and export-history discoverability/materialization semantics only; they do **not** by themselves prove shipped storage/artifact handoff, Python stop-writing proof, or rollback discoverability after real handoff.

Isolated local repo-head Rust export live proof now also exists in `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`: local `blackbox-rust-api`, `blackbox-rust-export-worker`, and `blackbox-gateway` images can complete a gateway exact-match `POST /api/v1/data/export`, write `3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz` under the shared normal export root, and make `GET /api/v1/data/jobs/{job_id}`, `GET /api/v1/data/exports`, and `GET /api/v1/data/export/{job_id}/download` observe that Rust-produced archive as `completed` / `download_ready=true`. Local repo-head export rollback discoverability proof now also exists in `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`: after recreating only `blackbox-gateway` with rollback env pointing exact-match Rust upstreams back to Python, the separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download; after restoring the gateway baseline, those rollback-supplement checks still returned 200. truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill proves image-tag rollback across that artifact-worker pair. Historical wording remains useful as a stop-line reference: no truthful released pair or manifest-backed rollback target applied to `blackbox-rust-export-worker` in the older auth-lane-only `v0.2.9` / `v0.2.11` sense. These local proofs still record repo-head runtime and rollback-discoverability capability only; the published pair does **not** prove shipped-path Rust write ownership, Python stop-writing proof, storage/artifact handoff, or completion-grade published/shipped rollback proof.

Focused repo-local Rust-produced export archive/list/download parity also still exists for the still-Python-owned visibility surface: `backend/tests/unit/services/test_backup_service.py::TestRustCompatibleExportVisibility::test_probe_generated_export_archive_is_list_visible_and_download_ready` runs `storage_mixed_artifact_probe write-compatible-artifacts`, writes a Rust-compatible export archive under the normal export root, and then proves `list_export_records(...)` marks that archive `download_ready=true`. `backend/tests/api/test_backup_router.py::test_get_export_history_reads_rust_compatible_archive_from_normal_export_root` proves `GET /api/v1/data/exports` surfaces the same normal-root archive with `download_ready=true`, and `backend/tests/api/test_backup_router.py::test_download_export_reads_rust_compatible_archive_from_normal_export_root` proves the Python rollback target can still serve the compatible archive from the normal export root. This is repo-local compatibility-only parity beneath the current shipped-path split; it does **not** prove shipped storage/artifact handoff, Python stop-writing proof, or rollback discoverability after a real handoff.

This verification maps export-first live writer feasibility only:

- it does **not** prove published/shipped release-path artifact-worker proof
- it does **not** prove public Rust export route ownership handoff
- it does **not** prove Python stop-writing proof
- it does **not** prove a live owner flip
- it does **not** prove full storage/artifact handoff
- it does **not** prove rollback discoverability after real handoff
- it does **not** prove completion-grade published/shipped rollback proof
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Batch A backup-writer feasibility audit

Run
`python3 scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-backup-writer-feasibility-audit`
to confirm Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode, the shipped exact-match public
`POST /api/v1/data/backup` route plus `JobType.BACKUP` now exist, Rust now has
public/internal backup start materialization plus a `backup_artifact` candidate
domain, internal `backup_artifact` candidate domain plus backup start/execute queue and
worker plumbing beneath `/_internal/candidate-write/backup/start`, the cron
candidate branch now rejects mismatched Rust start responses before recording a
success result, and the remaining stop-line is storage/artifact proof plus
rollback discoverability rather than missing producer transfer.

Focused repo-local Rust-produced archive/list parity now also exists for the
still-Python-owned backup archive visibility surface:
`backend/tests/unit/services/test_backup_service.py::TestImportUserData::test_python_restore_and_discoverability_accepts_rust_compatible_artifacts`
executes `storage_mixed_artifact_probe`, whose `create_archive(...)` path now
reuses Rust `write_storage_archive(...)`, and then proves Python
`list_backups(...)` can discover the produced backup archive under the normal
shipped backup root.
`backend/tests/unit/services/test_backup_service.py::TestListBackups::test_lists_rust_compatible_archive_from_normal_backup_root`
keeps the pure Python list helper regression for a pre-placed compatible
archive, and
`backend/tests/api/test_backup_router.py::test_list_backups_reads_rust_compatible_archive_from_normal_backup_root`
proves `GET /api/v1/data/backups` surfaces that same archive layout through the
public Python list path. This is repo-local writer/list parity beneath the
post-producer-transfer boundary; it still does not claim live shipped-worker
handoff proof, backup artifact owner flip, Python stop-writing proof, or
rollback discoverability after a real handoff.

Isolated local repo-head Rust backup live proof now also exists in
`.omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json`:
after rebuilding the local `blackbox-rust-api` / `blackbox-rust-backup-worker`
images from current repo HEAD, the isolated `blackbox-phase-e-local-drill`
stack can complete a gateway exact-match `POST /api/v1/data/backup`, write
`2026-04-22.tar.gz` under the shared normal backup root, and make
`GET /api/v1/data/jobs/{job_id}` plus `GET /api/v1/data/backups` observe that
Rust-produced archive as `completed` / listed. This same local proof also
closed a narrower repo bug that had to be fixed first: Rust
`GET /api/v1/data/jobs/{job_id}` lookup was incorrectly filtering out `backup`
jobs, so `rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs` now
includes `backup` in the supported public job-type set instead of returning a
false `Async Job not found` for real backup jobs. Local repo-head backup rollback discoverability proof now also exists in `.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json`: after recreating only `blackbox-gateway` with rollback env pointing exact-match Rust upstreams back to Python, the separate rollback-supplement Rust-produced backup job returned 200 for job status, backup list, and restore trigger; after restoring the gateway baseline, the rollback-supplement job status and backup list checks still returned 200. truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill proves image-tag rollback across that artifact-worker pair. Historical wording remains useful as a stop-line reference: `blackbox-rust-backup-worker`: those historical `release.yml` revisions predate `rust-backup-worker-runtime`, so that artifact worker still has no truthful released pair or manifest-backed rollback target. These local proofs still record repo-head runtime and rollback-discoverability capability only; the published pair does **not** prove published/shipped backup write handoff, Python stop-writing proof, backup owner flip, or completion-grade published/shipped rollback proof.

This verification maps backup-writer feasibility only. It now includes branch-level candidate-write non-Python-writer guards for public/manual backup trigger and cron producer paths, but those guards are not final storage/artifact owner acceptance.

This verification maps backup-writer feasibility only:

- it does **not** prove backup runtime migration to Rust
- it does **not** prove backup artifact ownership handoff
- it does **not** prove scheduler owner transfer
- it does **not** prove Python stop-writing proof
- it does **not** prove rollback discoverability after a real handoff
- it does **not** prove completion-grade published/shipped rollback proof
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## Phase E Batch B restore/upload prep truth audit

Run
`python3 scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py --artifacts-dir .omx/artifacts/phase-e-batch-b-prep-truth-audit`
to confirm restore still keeps Python production traffic plus Python worker/runtime closeout while the Rust public restore trigger handler remains exact-match ingress/job-emitter only and rejects non-basename archive filenames before backup-list lookup/restore-start service lookup, restore_archive readability/import/profile/normalization/preflight/stage prep can inspect data.json, plan import table row counts plus rebuild character ids, user-profile retention, and Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields, validate uploads/ entry safety, merge archive/import/normalization/upload replacement risk into a non-mutating preflight summary, stage uploads through a deterministic stage/backup swap helper that validates `data.json` plus upload entry safety before touching stage/backup/uploads directories, and preflight completed/failed result/error_message closeout shape through restore_closeout_plan plus internal `/_internal/candidate-write/restore/closeout-plan` with `user_id`/`job_id` identity echo validation without updating AsyncJob rows, and candidate_write restore-start now delegates job creation and Python TaskIQ restore enqueue through Rust internal `/_internal/candidate-write/restore/start` and rejects non-basename archive filenames before ownership gate/service lookup/enqueue, while the Rust public restore trigger exact-match ingress/job-emitter handler also rejects non-basename archive filenames before backup-list lookup/restore-start service lookup, and internal `/_internal/candidate-write/restore/archive-preflight` exposes a non-mutating `.tar.gz` basename archive preflight summary below restore execution while internal `/_internal/candidate-write/restore/upload-stage` can stage uploads only under Python restore runtime after matched preflight and echoes `user_id`/`filename` so Python rejects mismatched stage responses; `restore_user_task`, `restore_from_backup(...)`, and request-scoped `import_user_data(...)` remain Python-owned, while upload/media still keeps Python-mounted route-family/generated-image ownership while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only across
`/api/v1/media`, `media.py`, and `image_gen.py`; Python byte-level MIME / dangerous-extension validation still gates production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust upload/delete composite helpers now add the dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common upload byte-signature mismatch guard for image/pdf/video/audio claims, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, and Rust applies the metadata guard and
materializes relative storage paths, exposes internal file write/delete/visibility, MediaAsset create/delete/list/lookup prep helpers, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, and upload create/delete composite prep helpers, and candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write branches can exercise Rust upload composite creation, generated-image candidate_write can exercise Rust MessageMedia link prep with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, generated-image link failure rolls back the just-created Rust upload composite asset/file, generated-image rollback visibility prepare evidence as prep-only delete-request materialization, and user-upload delete can exercise the Rust file+MediaAsset delete composite prep helper. Focused media-router regressions now also keep the
public list Rust truth plus Rust lookup+visibility-gated serve and Rust lookup-gated delete boundary grounded: candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete
remains below route-family ownership, successful candidate_write serve
gates the Rust lookup storage path through Rust visibility before Python FileResponse without a Python DB metadata read, and missing/user-mismatched candidate_write delete stops at the
Rust lookup ownership gate before composite delete. The restore-side Rust slices
in this family are now the internal `backup_restore_vector_rebuild_followup`
helper plus the candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus the internal `/_internal/candidate-write/restore/archive-preflight` adapter with `user_id`/`filename` identity echo validation plus Python `restore_from_backup(...)` non-mutating Rust-preflight-vs-Python archive/import/upload plan parity guard plus the internal `/_internal/candidate-write/restore/upload-stage` adapter with `user_id`/`filename` identity echo validation plus the internal `/_internal/candidate-write/restore/closeout-plan` adapter with `user_id`/`job_id` identity echo validation plus the public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep with `user_id`/`job_id` identity echo validation; all stay
beneath Python-owned restore/import worker closeout and storage semantics.
Python now also confirms matched Rust restore/import upload-stage file paths are visible under the Python uploads directory before skipping fallback extraction.

Focused repo-local compatibility coverage now also includes the restore ingress
acceptance boundary: `backend/tests/api/test_backup_router.py::test_trigger_restore_accepts_rust_compatible_archive_from_normal_backup_root`
proves `POST /api/v1/data/restore` accepts a Rust-compatible archive filename
when that archive is present under the normal shipped backup root, keeping the
current restore entry validation compatible with the Rust-shaped backup archive
layout. This is restore-entry discoverability/acceptance compatibility only; it
still does not claim restore runtime ownership handoff, restore/import status
closeout handoff, or rollback discoverability after a real handoff.

This verification maps Phase E Batch B restore/upload prep truth only:

- it does **not** prove restore runtime ownership handoff
- it does **not** prove restore/import status closeout handoff
- it does **not** prove upload/media runtime or storage ownership handoff
- it does **not** prove route-family-complete public-route-wired `MediaAsset` ownership
- it does **not** prove `MessageMedia` ownership
- it does **not** prove generated-image storage ownership transfer
- it does **not** prove Rust-side stage-and-swap parity
- it does **not** prove public `/api/v1/data` or `/api/v1/media` cutover; the exact restore trigger is only a narrow ingress/job-emitter exception
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Published Phase E artifact-worker smoke audit

Run
`python3 scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py --artifacts-dir .omx/artifacts/phase-e-published-artifact-worker-smoke-audit`
to confirm the stronger published Batch A artifact-worker truth: `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` records that the published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run the exact-match export/backup paths green, `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for that same Batch A path, and the worker-down / rust-only exact-match drills keep the remaining gap explicit as historical published `v0.2.13` evidence: export/backup stayed green while `07-restore-trigger-for-backup.json` returned 502 before the current repo-head restore exact-match ingress/job-emitter cutover. Treat that 502 as historical evidence only, not current route-owner truth. The 2026-04-28 attribution rerun at `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json` additionally proves one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through public read surfaces while Python API/worker are absent. The 2026-04-29 acceptance-gap rerun at `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json` now records the two evidence layers separately: rollback discoverability uses export job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` and backup job `ffa2a505-060b-494a-8b37-a236a1b44f49`, while rust-only writer attribution uses export job `dec6b422-735a-4eb3-9287-f7130923f9e9` and backup job `c6c83981-d287-4f81-a9f9-2467fbe7297a`; final stop-writing acceptance, cleanup-coupled handoff acceptance, external storage sign-off, restore/upload/media handoff, cleanup-handoff proof, and Phase E completion remain missing; same backup filename/date is not enough to collapse those job ids into one acceptance artifact.

This verification maps published Phase E artifact-worker truth only:

- it does **not** prove final Phase E-wide Python stop-writing proof acceptance
- it does **not** prove cleanup-coupled backup handoff acceptance
- it does **not** prove restore/upload/media ownership handoff
- it does **not** prove cleanup-handoff proof
- it does **not** prove external storage sign-off
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Phase E export stop-writing acceptance audit

Run
`python3 scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py --artifacts-dir .omx/artifacts/phase-e-export-stop-writing-acceptance-audit`
to confirm the next narrow export-only acceptance step: export stop-writing
acceptance is now closed only for the published rust-only exact-match export
artifact. The accepted scope is export job
`dec6b422-735a-4eb3-9287-f7130923f9e9`,
`dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz`, 747 bytes, observed across the
published Rust trigger, job status, export history, and download while the
published runtime snapshot excludes `blackbox-api` and `blackbox-worker`. The
audit also checks the repo-side Python router boundary:
`test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue`
must keep proving that candidate-write export trigger handling does not create a
local Python `AsyncJob` and does not enqueue `export_user_task`.

This verification intentionally keeps the 2026-04-29 evidence-layer guard: the
published rollback discoverability job
`9c21314f-9ada-4b8b-b0f9-fb867118ea04` remains distinct from the rust-only
writer-attribution job `dec6b422-735a-4eb3-9287-f7130923f9e9`. Therefore this
closes export-only stop-writing acceptance but remains **not full Phase E storage/artifact handoff**.

This verification maps Phase E export stop-writing acceptance only:

- it does **not** prove backup cleanup-coupled handoff acceptance
- it does **not** prove completion-grade rollback/discoverability acceptance
  after real handoff
- it does **not** prove restore/upload/media ownership handoff
- it does **not** prove cleanup-handoff proof or old-cleaner disablement
- it does **not** prove external storage sign-off
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Phase E export rollback handoff acceptance audit

Run
`python3 scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py --artifacts-dir .omx/artifacts/phase-e-export-rollback-handoff-acceptance-audit`
to confirm the next export rollback handoff proof shape is explicit while still
not accepted. This audit is expected to pass when the same-artifact Python
rollback probe is indexed, but its summary must keep
`phase_e_export_rollback_handoff_acceptance_ready=false` until external sign-off
and manifest-flip evidence exist. It keeps the accepted export stop-writing
artifact `dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz` separate from the
published rollback prerequisite job `9c21314f-9ada-4b8b-b0f9-fb867118ea04`.

This verification records that the same accepted export artifact is now
Python-rollback discoverable via
`.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`,
but export rollback/discoverability handoff acceptance remains blocked by
external sign-off and route-owner manifest flip. External storage sign-off for
export transfer remains pending until a real verdict is recorded, and the
route-owner manifest can truthfully flip export storage/artifact ownership only
after that gate aligns.

This verification maps remaining acceptance gates only:

- it does **not** prove export rollback/discoverability handoff acceptance
- it does **not** prove full Phase E storage/artifact handoff
- it does **not** prove backup cleanup-coupled handoff acceptance
- it does **not** prove cleanup-handoff proof or old-cleaner disablement
- it does **not** prove external storage sign-off
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Phase E backup stop-writing acceptance audit

Run
`python3 scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py --artifacts-dir .omx/artifacts/phase-e-backup-stop-writing-acceptance-audit`
to confirm the next narrow backup-only acceptance step: backup stop-writing
acceptance is now closed only for the published rust-only exact-match backup
artifact. The accepted scope is backup job
`c6c83981-d287-4f81-a9f9-2467fbe7297a`, `2026-04-27.tar.gz`, 747 bytes,
observed across the published Rust trigger, job status, and backup list while
the published runtime snapshot excludes `blackbox-api` and `blackbox-worker`.
The audit also checks both repo-side non-Python writer boundaries:
`test_trigger_backup_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue`
must keep proving public/manual backup trigger handling does not create a local
Python `AsyncJob` or enqueue `backup_user_task`, and
`test_candidate_write_cron_delegates_to_rust_backup_start` must keep proving the
cron candidate branch does not call Python `create_backup(...)` or backup
cleanup.

This verification intentionally keeps the 2026-04-29 same-filename guard: the
published rollback backup job `ffa2a505-060b-494a-8b37-a236a1b44f49` remains
distinct from the rust-only writer-attribution job
`c6c83981-d287-4f81-a9f9-2467fbe7297a` even though both use the date-based
`2026-04-27.tar.gz` filename. Therefore this closes backup-only stop-writing
acceptance but remains **not full Phase E storage/artifact handoff**, and backup
cleanup-coupled handoff acceptance remains pending.

This verification maps Phase E backup stop-writing acceptance only:

- it does **not** prove backup cleanup-coupled handoff acceptance
- it does **not** prove completion-grade rollback/discoverability acceptance
  after real handoff
- it does **not** prove restore/upload/media ownership handoff
- it does **not** prove cleanup-handoff proof or old-cleaner disablement
- it does **not** prove external storage sign-off
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Phase E backup cleanup-coupled handoff acceptance audit

Run
`python3 scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py --artifacts-dir .omx/artifacts/phase-e-backup-cleanup-coupled-handoff-acceptance-audit`
to confirm the next proof shape is explicit while still not accepted. This audit
is expected to pass when the same-artifact Python rollback/restore probe is
indexed, but its summary must keep
`phase_e_backup_cleanup_coupled_handoff_acceptance_ready=false` until cleanup
disablement, cleanup-window safety, and sign-off evidence exist. It keeps the
accepted backup baseline scoped to the published rust-only exact-match backup
job `c6c83981-d287-4f81-a9f9-2467fbe7297a` and keeps the published rollback job
`ffa2a505-060b-494a-8b37-a236a1b44f49` as a distinct evidence layer even though
both use the date-based `2026-04-27.tar.gz` filename.

This verification records that the same accepted backup artifact is now
Python-rollback discoverable via
`.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`,
old cleanup disabled after backup owner transfer is now proved via
`.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`,
and no duplicate deletion or orphaned metadata across the cleanup window is now
proved. backup cleanup-coupled handoff acceptance remains blocked by external
sign-off; external storage sign-off still pending unless actually received.

This verification maps remaining acceptance gate only:

- it does **not** prove backup cleanup-coupled handoff acceptance
- it does **not** prove full Phase E storage/artifact handoff
- it does **not** prove completion-grade rollback/discoverability acceptance
  after real handoff
- it does **not** prove cleanup-handoff proof or old-cleaner disablement
- it does **not** prove external storage sign-off
- it does **not** prove Phase E completion
- it does **not** prove Python retirement

## Storage/artifact blocker truth audit

Run
`python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py \
--artifacts-dir .omx/artifacts/storage-artifact-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md` plus
`audit_backend_rust_storage_compatibility_truth.py`,
`audit_backend_rust_cleanup_authority_truth.py`,
`audit_backend_rust_cleanup_authority_live_evidence.py`,
`audit_backend_rust_media_owner_truth.py`,
`audit_backend_rust_export_restore_owner_truth.py`, and
`audit_backend_rust_backup_restore_followup_truth.py`, and
`audit_backend_rust_backup_public_read_review_evidence.py`, and
`audit_backend_rust_backup_public_read_live_rollback.py`,
`audit_backend_rust_storage_approval_readiness_truth.py`,
`audit_backend_rust_phase_e_batch_b_prep_truth.py`, and
`audit_backend_rust_cleanup_handoff_missing_primitives.py` still keep the Phase 5
storage/artifact blocker decomposed into executable Python-owned stop lines,
including the recorded current worker-backed cleanup field evidence plus the
later same-stack repaired live boot/repair operational context plus the fresh
healthy-at-probe refresh from
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`.
It also keeps `audit_backend_rust_batch_a_live_candidate_selection.py` plus
`audit_backend_rust_batch_a_export_first_live_writer_feasibility.py` nested as
export-first candidate-selection and live-writer-feasibility truth only, and
now also keeps `audit_backend_rust_batch_a_backup_writer_feasibility.py`
nested as backup-writer feasibility truth only, not live writer or handoff
proof, and `audit_backend_rust_phase_e_batch_b_prep_truth.py` nested as the
Batch B restore/upload Python-owner stop-line only, with the restore-start helper rejecting non-basename archive filenames before ownership gate/service lookup/enqueue and Rust public upload resolving common image/pdf/video/audio byte signatures before the DB boundary, while generated-image runtime/storage side effects remain pending and the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, and Rust metadata guard + storage-path
materialization plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, and the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool plus generated-image link-failure rollback of the just-created Rust upload composite asset/file below route-family ownership handoff; not restore runtime, import closeout,
upload/media route-family ownership, byte-level MIME detection handoff, `MessageMedia` ownership, media route-family-complete upload/delete/list ownership, or generated-image handoff proof. Repo-side Rust public export trigger/download contracts may now exist,
but gateway exact-match public trigger + download traffic can now land on Rust
while storage/artifact ownership remains Python for the shipped export path, so the shipped storage/artifact handoff is still incomplete.
Backups remain the second Batch A class. public/manual backup trigger transfer is now landed on the shipped exact-match path: shipped `POST /api/v1/data/backup` route plus `JobType.BACKUP` now exist, `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode, `backup_artifact` candidate domain plus backup start/execute queue/worker plumbing are landed beneath `/_internal/candidate-write/backup/start`, repo-local Rust-produced backup archive/list parity exists through the shared Rust archive writer, and branch-level candidate-write guards now skip Python AsyncJob/TaskIQ enqueue/archive/cleanup emission for manual + cron producer paths. final Python stop-writing acceptance, live shipped-worker archive handoff proof, storage/artifact handoff, and rollback discoverability after a real handoff remain missing. This storage/artifact blocker framing still keeps the narrower repo truth that manual + cron backup producer transfer, repo-local archive/list parity, and branch-level non-Python-writer guards are landed beneath `audit_backend_rust_batch_a_backup_writer_feasibility.py`, while the broader blocker remains below handoff proof. It also keeps the current
same-stack Python cleanup probe framed as
present-state operational context only, not rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.
It also keeps the current shared-storage visibility explicit: earlier
live-field evidence recorded Python-visible storage mounts, and the tmp-drill
helper can now materialize the optional Rust cleanup-owner / artifact-worker
mount shape, emit resolved compose storage visibility, and emit live docker
inspect shared-storage mount evidence after the tmp stack is recreated with
that override. It also keeps the current shared-storage visibility
explicit: the Python storage-visible services and the current Rust services
all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in
`docker inspect`. The optional Rust cleanup-owner candidate scaffold
remains preparation-only context, the optional resolved compose storage
visibility remains scaffold-only compose shape rather than live docker inspect
evidence, and the optional live docker inspect shared-storage mount evidence is
mount evidence only rather than artifact-write proof, Python stop-writing proof,
rollback proof, cleanup-handoff completion, or storage/artifact ownership
transfer. The optional Rust cleanup owner candidate mount scaffold only makes the
repo-side override shape express candidate Rust storage visibility for future
drills. The optional Rust export/backup/restore artifact worker storage scaffold only
makes the repo-side override shape express the shared-storage precondition
across Rust public artifact serving, Rust artifact workers, and Python
rollback/discoverability services for a later isolated shipped-worker artifact
proof. The optional resolved compose storage visibility only records the
scaffold-only compose shape for that generated pair; none of these options by
itself flips owner truth, proves live shipped-worker artifact writes, proves
Python stop-writing, disables Python cleanup, or creates rollback evidence. That
live mount evidence remains mount visibility only, not live shipped-worker
artifact proof, Python stop-writing proof, rollback discoverability after a real
handoff, storage/artifact handoff, or owner-switch proof.
The fresh healthy-at-probe refresh remains operational context only.
The current handoff-matrix restore partial prerequisite rows may now surface as
`restore_artifact_partial_prerequisites_ready=true`,
`rust_restore_execution_effects_packet_ready=true`,
`same_effects_python_rollback_visibility_ready=true`, and
`no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true`; these are
partial restore prerequisites only, not storage/artifact handoff, not
route-owner manifest storage flip, and not Python retirement.
The same blocker audit now also binds
`storage_artifact_handoff_current_summary_probe.rs` as blocked-current compact
JSON only, not storage/artifact handoff, route-owner manifest storage flip,
external storage sign-off, broad `/api` cutover, or Python retirement.

This verification maps storage/artifact blocker truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove cleanup-handoff / old-cleaner-disablement proof completion
- it does **not** prove a live Rust cleanup owner switch
- it does **not** prove media/image runtime or storage ownership handoff
- it does **not** prove backup/export/restore runtime or archive/storage
  ownership handoff
- it does **not** prove external approver sign-off
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Narrow rollback/switch truth audit

Run
`python3 scripts/audit_backend_rust_narrow_rollback_truth.py --artifacts-dir .omx/artifacts/narrow-rollback-truth-audit`
to confirm `route-owner-switch-live-exercise-20260328.md`,
`chat-message-stream-rollback-drill-20260328.md`,
`token-usage-rollback-drill-20260328.md`,
`memory-writeback-rollback-drill-20260328.md`,
`rollback-drill-plan.md`, `control-plane-rollback-runbook.md`,
`route-owner-approval-packet-20260328.md`, and
`phase5-decommission-blockers-20260329.md` still keep the recorded switch and
rollback evidence grounded as narrow operator-exercisable confidence beneath
the executable storage/artifact blocker decomposition only.

This verification maps narrow rollback/switch truth only:

- it does **not** prove broad public `/api` cutover
- it does **not** prove approved route-owner / rollback-owner sign-off
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove public SSE route ownership transfer
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Route-owner artifact readiness truth audit

Run
`python3 scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py --artifacts-dir .omx/artifacts/route-owner-artifact-readiness-truth-audit`
to confirm `route-owner-approval-packet-20260328.md`,
`control-plane-rollback-runbook.md`, `rollback-drill-plan.md`, and
`route-owner-switch-live-exercise-20260328.md` still keep the route-owner /
rollback-owner artifact set grounded as approval-ready with external verdict
pending beneath the executable storage/artifact blocker decomposition only
while the route-owner / storage sign-off row remains pending-state repo truth.
The same-stack repaired cleanup live boot/repair operational context stays
confined to that still-pending row.

This verification maps route-owner artifact readiness truth only:

- it does **not** prove approved route-owner / rollback-owner sign-off
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Phase 3 execution-plan truth audit

Run
`python3 scripts/audit_backend_rust_phase3_execution_plan_truth.py --artifacts-dir .omx/artifacts/phase3-execution-plan-truth-audit`
to confirm `phase3-prereq-execution-plan.md` plus the README execution addendum
keep the main Phase 3 prerequisite ledger grounded as prerequisite ordering
and blocker framing only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth, with `audit_backend_rust_full_replacement_current_plan_truth.py`,
`full_replacement_current_plan_partial_progress`, and
`full_replacement_current_plan_partial_progress_ready=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`phase_f_broad_cutover_still_blocked=true`, and
`leader_only_f3_cutover_still_blocked=true` preserved as bounded
runtime/storage/route-family prep context only.

This verification maps Phase 3 execution-plan truth only:

- it does **not** prove an approved Phase 3 cutover design review
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove approved route-owner / rollback-owner sign-off
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Phase E/G gap truth audit

Run
`python3 scripts/audit_backend_rust_phase_e_g_gap_truth.py --artifacts-dir .omx/artifacts/phase-e-g-gap-truth-audit`
to confirm `remaining-flow-ralplan-20260331.md`,
`remaining-flow-prd-execution.md`,
`remaining-flow-test-spec-execution.md`,
`audit_backend_rust_remaining_flow_plan_truth.py`,
`phase5-decommission-blockers-20260329.md`, `route-owner-manifest-v0.md`,
`storage-migration-adr-template.md`,
`storage-mixed-old-new-artifact-drill-20260331.md`,
`route-owner-approval-packet-20260328.md`, and the README/verification
summary layers still keep `remaining_flow_plan_truth_ready=true`,
`remaining_flow_plan_current_partial_progress`,
`phase5_completion_truth_ready=true`,
`phase_e_g_current_partial_progress_ready=true`,
`remaining_flow_plan_current_partial_progress_ready=true`,
`phase_e_g_gap_closure_still_blocked=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`phase_f_broad_cutover_still_blocked=true`,
`leader_only_f3_cutover_still_blocked=true`,
`full_replacement_current_plan_partial_progress`, and
`storage_artifact_partial_progress` explicit as approval-first planning truth
only plus bounded runtime/storage/route-family prep context only. Phase E
exact remaining gaps therefore stay explicit as rollback discoverability after
 a real handoff remains unproven, old-cleaner disablement remains unrecorded,
cleanup authority single-chain transfer stays pending, and external storage
sign-off is still missing, while Phase G exact remaining gaps still keep broad
public `/api`, job runtime/scheduler, storage/artifact ownership migration,
approval/review closure, and Python retirement blocked by current repo truth.
The current same-stack Python cleanup probe still remains present-state operational context only, not rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.

This verification maps Phase E/G gap truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove old-cleaner disablement proof completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Phase 5 completion readiness truth audit

Run
`python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/phase5-completion-readiness-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md`,
`route-owner-manifest-v0.md`, `audit_backend_rust_phase_e_g_gap_truth.py`,
`audit_backend_rust_route_owner_artifact_readiness_truth.py`,
`audit_backend_rust_phase5_blocker_truth.py`, plus the README and verification
summary layers keep the simple completion-readiness answer executable. broad public `/api` ingress now defaults to Rust. Broad
public `/api` ingress now defaults to Rust and there is no mounted public Python
router rollback target, runtime/scheduler ownership is source-bound ready, but storage/artifact
ownership, approval/review closure, Rust-only production verification, and
Python retirement are still blocked by current repo truth. The audit can also surface `storage_artifact_partial_progress`
with `restore_artifact_partial_prerequisites_ready=true`, plus
`phase_e_g_current_partial_progress`, `remaining_flow_plan_current_partial_progress`,
`phase5_completion_truth_ready=true`, `phase_e_g_current_partial_progress_ready=true`,
`remaining_flow_plan_truth_ready=true`,
`full_replacement_current_plan_partial_progress_ready=true`,
`full_replacement_current_plan_truth_ready=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`broad_api_readiness_gate_truth_ready=true`, `phase_f_broad_cutover_ready=true`,
`leader_only_f3_cutover_allowed_now=true`, and
`phase_e_g_gap_closure_still_blocked=true`, as approval-first planning truth only
plus bounded runtime/storage/route-family prep context only while
storage/artifact ownership handoff remains false.

This verification maps Phase 5 completion readiness truth only:

- it does **not** prove restore/import runtime closeout
- it does **not** prove public Python router rollback restoration
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Python-retirement blocker truth audit

Run
`python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit`
to confirm `phase5-decommission-blockers-20260329.md`,
`audit_backend_rust_broad_public_api_blocker_truth.py`,
`audit_backend_rust_auth_retirement_blocker_truth.py`,
`audit_backend_rust_runtime_scheduler_blocker_truth.py`,
`audit_backend_rust_storage_artifact_blocker_truth.py`,
`audit_backend_rust_approval_review_blocker_truth.py`, and
`audit_backend_rust_phase5_completion_readiness_truth.py` plus the README and
verification summary layers still keep Python retirement blocked by current repo
truth. Broad public `/api` ingress now defaults to Rust and there is no mounted
public Python router rollback target, but the audit can also surface
`phase_e_g_current_partial_progress`, `remaining_flow_plan_current_partial_progress`,
`phase5_completion_truth_ready=true`, `phase_e_g_current_partial_progress_ready=true`,
`remaining_flow_plan_truth_ready=true`,
`full_replacement_current_plan_partial_progress_ready=true`,
`full_replacement_current_plan_truth_ready=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`broad_api_readiness_gate_truth_ready=true`, `phase_f_broad_cutover_ready=true`,
`leader_only_f3_cutover_allowed_now=true`, and
`phase_e_g_gap_closure_still_blocked=true` as approval-first planning truth only
plus bounded runtime/storage/route-family prep context only. The audit can also
surface Phase 5 `storage_artifact_partial_progress` with
`restore_artifact_partial_prerequisites_ready=true`; this remains partial storage
blocker burn-down only while `storage_artifact_handoff_ready=false` and
`python_retirement_ready=false`.

This verification maps Python-retirement blocker truth only:

- it does **not** prove broad public `/api` ingress cutover is enough for retirement
- it does **not** prove public Python router rollback restoration
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove approval/review closure
- it does **not** prove Phase 5 decommission
- it does **not** prove completed Python retirement
- it does **not** prove Phase 5 blocker closure

## Remaining-flow plan truth audit

Run
`python3 scripts/audit_backend_rust_remaining_flow_plan_truth.py --artifacts-dir .omx/artifacts/remaining-flow-plan-truth-audit`
to confirm `remaining-flow-ralplan-20260331.md`,
`remaining-flow-prd-execution.md`,
and `remaining-flow-test-spec-execution.md`,
`audit_backend_rust_route_owner_artifact_readiness_truth.py`,
`audit_backend_rust_phase5_completion_readiness_truth.py`,
`audit_backend_rust_full_replacement_current_plan_truth.py`, plus the README
execution addendum stay grounded as approval-first planning truth only while
the route-owner / storage sign-off row remains pending-state repo truth.
`full_replacement_current_plan_partial_progress` and
`full_replacement_current_plan_partial_progress_ready=true`,
`broad_api_readiness_current_partial_progress_ready=true`,
`phase_f_broad_cutover_still_blocked=true`, and
`leader_only_f3_cutover_still_blocked=true` can appear here as bounded
runtime/storage/route-family prep context only.

This verification maps remaining-flow plan truth only:

- it does **not** prove completed Phase A approval/review closeout
- it does **not** prove completed Phase B auth/session hybrid closeout
- it does **not** prove Gate B.5 remaining rollback/release-proof closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Phase E / Batch A plan truth audit

Run
`python3 scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py --artifacts-dir .omx/artifacts/phase-e-batch-a-plan-truth-audit`
to confirm `phase-e-storage-artifact-handoff-execution-board-20260411.md`,
`p5-storage-artifact-handoff-implementation-plan-20260409.md`,
`p5-storage-artifact-inventory-board-20260409.md`,
`p5-storage-artifact-batch-a-exports-backups-20260409.md`, and
`p5-storage-artifact-batch-a-evidence-command-board-20260409.md` plus the README
and verification summary layers still keep this lane grounded as Phase E
planning / evidence-prep truth only: per-artifact owner freeze, exports +
backups first batch, the already-landed exact-match public Rust export
trigger/download ingress split without archive/storage handoff claims, and the
sharper current blocker that the published rollback pair still does not extend to `blackbox-rust-export-worker` in the old auth-lane-only sense, because `rust-export-worker-runtime` / `rust-backup-worker-runtime` required their own later published pair. Current truth now records that truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the published-tag restart drill now proves image-tag rollback across `rust-export-worker-runtime` / `rust-backup-worker-runtime` release targets, while real Rust write proof, Python stop-writing proof, rollback discoverability after real handoff, and external storage sign-off still remain open. The local rollback supplements also stay scoped as separate rollback-supplement artifacts rather than the same artifacts as the local live proof bundles.

This verification maps Phase E / Batch A plan truth only:

- it does **not** prove storage/artifact ownership handoff
- it does **not** prove cleanup-handoff completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement



## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Provider/model/prompt F-B contract truth audit

Run
`python3 scripts/audit_backend_rust_provider_model_prompt_contract_truth.py --artifacts-dir .omx/artifacts/provider-model-prompt-contract-truth-audit`
to confirm `provider_model_prompt_contracts.json`,
`provider_model_prompt_contracts.rs`,
`rust/crates/api-shell/src/public_api/prompts.rs`, `rust/crates/api-shell/src/public_api/providers.rs`, Rust parity payload wiring,
`backend/app/main.py`, `nginx.conf`, `docker-entrypoint.sh`,
`backend/app/services/rust_candidate_write.py`,
`backend/app/services/provider_validation.py`,
`rust/crates/provider-gateway/src/validation.rs`,
`route-owner-manifest-v0.md`, and the public route-family matrix still keep
F-B provider/model/prompt/settings direct read/write-prep sidecars plus the provider credential list/detail/create/delete/official-validation, prompt variables/templates/blocks/schemes method-gated exceptions with default template/scheme scaffolding side effects plus render-preview POST/OPTIONS gateway exception, and model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions as contract truth only beneath the broad
Python-owned `/api` lane. Provider custom base_url validation remains
public HTTPS-only, blocks localhost/private-network targets, rejects embedded
credentials, and keeps trusted success semantics narrow. In exact audit terms:
custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards; custom base_url validation blocks
localhost/private-network targets; custom base_url validation rejects embedded
credentials.

This verification maps provider/model/prompt F-B contract truth only:

- it records gateway-routed provider credential list/detail/create/delete/official-validation, prompt variables/templates/blocks/schemes GET/POST/PATCH/DELETE/OPTIONS method-gated exceptions, render-preview POST/OPTIONS gateway exception, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, and model-preset CRUD/validation plus settings assignment PATCH gateway exception registration; it includes a prompt variables catalog GET/OPTIONS gateway exception and Rust default prompt scaffolding auto-create/self-heal on template/scheme GET reads and does not transfer settings assignment full settings ownership, broad provider/model/settings write ownership, or residual prompt/model traffic outside the listed prompt method-gated exceptions
- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts` route-family cutover beyond variables/template/block/scheme method-gated exceptions, render-preview POST/OPTIONS, plus default scaffolding side effects
- it does **not** prove public `/api/v1/prompt-schemes` route-family cutover beyond method-gated list/create/detail/update/delete and bound-character exceptions plus default scheme scaffolding side effects
- it does **not** prove public `/api/v1/model-presets` or `/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Character/conversation F-C contract truth audit

Run
`python3 scripts/audit_backend_rust_character_conversation_contract_truth.py --artifacts-dir .omx/artifacts/character-conversation-contract-truth-audit`
to confirm `character_conversation_contracts.json`,
`character_conversation_contracts.rs`,
`rust/crates/api-shell/src/public_api/characters.rs`,
`rust/crates/api-shell/src/public_api/conversations.rs`,
`character_read_contracts.rs`,
`conversation_read_contracts.rs`, `message_history_read_contracts.rs`, Rust
parity payload wiring, `backend/app/main.py`,
`backend/app/routers/characters.py`, `backend/app/routers/conversations.py`,
`backend/app/routers/chat_import.py`, `nginx.conf`, `docker-entrypoint.sh`,
`backend/app/services/rust_candidate_write.py`, `route-owner-manifest-v0.md`,
`phase-c-read-internalization-20260411.md`, and the public route-family matrix
still keep F-C character/conversation/message-history as contract truth only
beneath the broad Python-owned `/api` lane. The audit records that the character memory-toggle write hybrid exception now lands on Rust, gateway-routed Rust GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions exist for
`/api/v1/characters`, character create/update/exact DELETE are Rust-owned among character writes, and the DELETE boundary is frozen as Python `_load_owned_character_or_404(...)` owner gating plus candidate_write preflight invokes Rust internal `/_internal/characters/delete-boundary/preflight` before Python rollback `db.delete/commit`, a single Rust sidecar `DELETE FROM ai_characters WHERE id = $1 AND user_id = $2` shape, and DB-level `ondelete=CASCADE` inventory for prompt, memory, conversation, diary/moment, vector, calendar, auto-fill, and generic memory dependents. Public `/api/v1/characters` create/update and exact DELETE are gateway-routed to Rust, and public
`/api/v1/conversations` DELETE plus POST/OPTIONS `/api/v1/conversations/{conversation_id}/import` are gateway-routed to Rust with cleanup/parser parity while SSE/streaming message sends and message send/regenerate are Rust-owned through the gateway exception;
conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages GET/POST/OPTIONS, branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, message-regenerate POST/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions are gateway-routed to Rust; conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages/branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions are gateway-routed to Rust.

This verification maps character/conversation F-C contract truth only:

- it records character memory-toggle write hybrid exception, gateway-routed Rust GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions, owned-delete permission gating, and DB-level cascade inventory, plus gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import exceptions; it is not broad public `/api` cutover, storage/artifact handoff, scheduler/runtime handoff, table_fill/all or writeback runtime ownership, approval/review closure, or Python retirement
- it now also records the non-mutating internal `/_internal/characters/delete-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/characters/delete-boundary/preflight` before Python rollback `db.delete/commit`, while that helper validates owned-character existence and delete/cascade metadata, but does not execute downstream cleanup deletes and does not transfer memory-write side-effect ownership beyond character row/default auto-fill config setup
- it now also records the non-mutating internal `/_internal/conversations/create-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/create-boundary/preflight` before Rust public `create_conversation` resolves user_profile_id ownership, inserts the `Conversation`, and materializes `ConversationResponse`, while that helper validates create-field allowlist and required `character_id` boundary only, but does not validate character ownership, does not resolve `user_profile_id`, does not insert rows, does not route gateway traffic by itself, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/delete-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/delete-boundary/preflight` before Python message-id inventory, `db.delete/commit`, `mark_memory_health_stale`, `delete_vectors_by_message_ids`, and `cleanup_table_memory_by_message_ids`, while that helper validates owned-conversation existence and cleanup metadata, but does not execute DELETE, does not collect message IDs, does not run memory/vector cleanup, does not add a gateway DELETE exception, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/update-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/update-boundary/preflight` before Rust public `update_conversation` performs owned-conversation gating, `user_profile_id` null/profile validation, sparse title/status/profile mutation, message count/profile-name lookup, and `ConversationResponse` materialization, while that helper validates owned-conversation existence plus sparse update-field allowlist only, but does not execute UPDATE, does not validate `user_profile_id` ownership, does not route gateway traffic by itself, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/branch-switch-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/branch-switch-boundary/preflight` after Python owned-conversation and message lookup but before Python `deactivate_siblings`, `msg.is_active`, `db.commit/db.refresh`, media enrichment, and `ConversationResponse` materialization, while that helper validates owned message-in-conversation existence only, but does not deactivate siblings, does not mark messages active, does not add a gateway branch-switch POST exception, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/message-delete-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/message-delete-boundary/preflight` after Python `_get_user_message` and owned-conversation lookup but before Python `msg.is_deleted`, `db.commit`, `mark_memory_health_stale`, `delete_vectors_by_message_ids`, and `cleanup_table_memory_by_message_ids`, while that helper validates owned message-in-conversation existence only, but does not set `is_deleted`, does not add a gateway message DELETE exception, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/message-batch-delete-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/message-batch-delete-boundary/preflight` after Python owned-conversation and anchor message lookup but before Python message-id inventory, `UPDATE messages SET is_deleted`, `db.commit`, `mark_memory_health_stale`, `delete_vectors_by_message_ids`, `cleanup_table_memory_by_message_ids`, and `BatchDeleteResult`, while that helper validates owned anchor message-in-conversation existence only, but does not collect message ids, does not update `is_deleted`, does not add a gateway delete-from exception, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/message-edit-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/message-edit-boundary/preflight` after Python `_get_user_message` but before Python content mutation, `db.commit/db.refresh`, media enrichment, and `MessageResponse` materialization, while that helper validates owned message existence plus the content edit-field allowlist only, but does not update message content, does not add a gateway message PATCH exception, and does not transfer chat-import/message/SSE ownership by itself
- it now also records the non-mutating internal `/_internal/conversations/message-send-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/message-send-boundary/preflight` after Python owned-conversation, content/sticker/media, parent, media, and sticker validation but before Rust public `send_message` inserts the user `Message`, Rust public `send_message` attaches `MessageMedia`, deactivates siblings, and Rust public `materialize_chat_sse_response` emits SSE, while that helper validates owned conversation, non-empty content/sticker/media, optional parent message, user-owned media assets, and sticker ownership only, but the preflight itself does not insert `Message`, does not attach `MessageMedia`, does not deactivate siblings, does not call `materialize_chat_sse_response`, does not emit SSE, and does not widen broad `/api` by itself
- it now also records the non-mutating internal `/_internal/conversations/message-regenerate-boundary/preflight` helper contract as prep-only evidence; candidate_write preflight invokes Rust internal `/_internal/conversations/message-regenerate-boundary/preflight` after Python `_get_user_message`, assistant-role rejection, and owned-conversation lookup but before Rust public `regenerate_message` assigns `regen_group_id`, marks the original inactive, commits, loads the parent message, and materializes SSE, while that helper validates owned assistant message plus parent-message gate only, but the preflight itself does not mutate regenerate state, does not call `materialize_chat_sse_response`, does not emit SSE, and does not widen broad `/api` by itself
- public `/api/v1/conversations` create/update/delete plus non-streaming branch-switch/message edit/delete/delete-from and chat-import are gateway-routed to Rust with cleanup/parser parity while SSE/streaming message sends and message regenerate are Rust-owned through the gateway exception
- it proves gateway-routed chat-import ownership for parser/merge parity
- it does **not** prove full public `/api/v1/characters` cutover beyond the rollback-scoped CRUD exception
- it does **not** prove manual downstream delete ownership beyond DB-level cascade inventory
- it does **not** prove memory-write ownership transfer beyond memory toggles
- it does **not** prove broad public `/api` cutover, storage/artifact handoff, scheduler/runtime handoff, `table_fill/all` or writeback runtime ownership, approval/review closure, or Python retirement; the `/api/v1/conversations` plus chat-import route-family is now Rust-owned with no mounted Python rollback target
- it proves gateway-routed branch-switch/message PATCH/message DELETE/message delete-from ownership for the non-streaming mutation subset
- it proves gateway-routed message send/regenerate SSE ownership
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement

## Character write contract truth audit

Run
`python3 scripts/audit_backend_rust_character_write_contract_truth.py --artifacts-dir .omx/artifacts/character-write-contract-truth-audit`
to confirm `character_write_contracts.json`,
`character_write_contracts.rs`, Rust parity payload wiring,
`backend/app/schemas/character.py`, `backend/app/routers/characters.py`,
`backend/app/services/rust_candidate_write.py`,
`rust/crates/api-shell/src/public_api/characters.rs`,
`rust/crates/api-shell/src/public_api/mod.rs`, `nginx.conf`,
`docker-entrypoint.sh`, `route-owner-manifest-v0.md`, and the public
route-family matrix now keep POST `/api/v1/characters` create and PATCH
`/api/v1/characters/{character_id}` update as Rust-owned rollback-scoped
character write traffic. The audit records create default repair, update
sparse/null semantics, memory-recall helper normalization, prompt default-
template/default-scheme scaffolding, template/scheme validation, `AICharacter`
writes, response materialization, and best-effort auto-fill config default
setup in the Rust public handlers while Python routers remain mounted for
rollback. Create/update candidate_write still invokes internal non-mutating
`/_internal/characters/create-boundary/preflight` and
`/_internal/characters/update-boundary/preflight` helpers: create validates
create-field allowlist plus required `name` before Rust default-scheme fill,
validation, insert, response materialization, and auto-fill side effects;
update validates owned-character existence plus sparse update-field allowlist
before Rust validation, mutation, and response materialization.

This verification proves character write contract transfer only:

- it records POST `/api/v1/characters` create and PATCH `/api/v1/characters/{character_id}` update request/default semantics plus internal create/update-boundary preflights; it proves character create/update Rust public route ownership
- it proves gateway-routed character POST/PATCH ownership through the method-gated nginx exact/regex exceptions while Python remains the rollback/direct-route owner
- it records that the create-boundary preflight validates create-field allowlist and required `name` before Rust public create performs default scheme fill, validation, insert, response materialization, and best-effort auto-fill config setup
- it records that the update-boundary preflight validates owned-character existence and sparse update-field allowlist before Rust public update executes validation, sparse mutation, and response materialization
- it does **not** prove memory-write side-effect ownership beyond character row/default auto-fill config setup
- it does **not** prove conversations/chat/SSE ownership
- it does **not** prove model-preset CRUD ownership
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement
- it does **not** prove storage/artifact ownership handoff

## Full replacement current-plan truth audit

Run
`python3 scripts/audit_backend_rust_full_replacement_current_plan_truth.py --artifacts-dir .omx/artifacts/full-replacement-current-plan-truth-audit`
to confirm `backend-rust-full-replacement-remaining-rust-first-plan-20260604.md`,
`route-owner-manifest-v0.md`, `phase5-decommission-blockers-20260329.md`,
`phase-e-storage-artifact-handoff-execution-board-20260411.md`,
`nginx.conf`, `docker-entrypoint.sh`, `docker-compose.yml`,
`backend/app/main.py`, `backend/app/taskiq_broker.py`,
`backend/app/taskiq_scheduler.py`,
`audit_backend_rust_broad_api_readiness_gate_truth.py`, `rust/Cargo.toml`,
`rust/crates/api-shell/src/main.rs`, and `rust/crates/api-shell/src/app.rs`
still keep the 2026-06-04 full-Rust replacement plan grounded in current repo
truth: broad public `/api` Rust-default ingress is explicit, the default public
gateway surface lands on Rust through `DEFAULT_API_UPSTREAM`, Python FastAPI
public routers are not mounted, Python TaskIQ files remain rollback/reference
evidence only, and
`broad_api_readiness_current_partial_progress` with
`broad_api_readiness_gate_truth_ready=true`,
`default_public_ingress_ready=true`, `broad_api_cutover_still_blocked=true`,
`route_family_owner_transfer_still_blocked=true`,
`phase_f_broad_cutover_ready=true`, and
`leader_only_f3_cutover_allowed_now=true` remains public ingress truth only, not
route-family owner transfer.
`full_replacement_current_plan_partial_progress` with
`phase5_completion_truth_ready=true` remains public ingress truth only plus
bounded storage/route-family/Python-retirement context only.
`storage_artifact_partial_progress` with
`restore_artifact_partial_prerequisites_ready=true` remains storage blocker
burn-down context only while storage/artifact handoff, approval/review closure,
route-family owner transfer, Phase 5 decommission, and Python retirement remain
blocked.

This verification maps the current full replacement plan truth only:

- it does **not** prove broad public `/api` ingress is enough for Phase 5 completion
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove route-family migration completion
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement

## P0-P3 repo-side status truth audit

Run
`python3 scripts/audit_backend_rust_p0_p3_status_truth.py --artifacts-dir .omx/artifacts/p0-p3-status-truth-audit`
to confirm `route-owner-approval-packet-20260328.md`,
`public-auth-gateway-verification.md`,
`published-release-image-audit-20260401.md`,
`memory-rebuild-runtime-phase-c-blockers-20260331.md`,
`phase5-decommission-blockers-20260329.md`,
`audit_backend_rust_route_owner_artifact_readiness_truth.py`, the repo-side
tmp drill entrypoint materialization from
`prepare_backend_rust_tmp_drill_stack.py`, and the README execution addendum
still keep the current P0-P3 repo-side status grounded beneath the executable
storage/artifact blocker decomposition while the repaired storage context
stays confined to the still-pending route-owner / storage sign-off row and the
broad public `/api` status is ingress-default only, while the
tmp drill helper stays framed as repo-side tmp drill entrypoint materialization
for recovery setup reproducibility only, not cleanup-handoff proof, and not
Phase 5 decommission. The audit can also surface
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

This verification maps P0-P3 repo-side status truth only:

- it does **not** prove completed Phase A external sign-off
- it does **not** prove completed Phase B auth retirement
- it does **not** prove Gate B.5 published-tag rollback closure
- it does **not** prove broad public `/api` completion beyond ingress default
- it does **not** prove same-stack postgres/bootstrap recovery
- it does **not** prove same-stack API recovery
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Dry-run readiness truth audit

Run
`python3 scripts/audit_backend_rust_dry_run_readiness_truth.py --artifacts-dir .omx/artifacts/dry-run-readiness-truth-audit`
to confirm `route-owner-switch-dry-run-template.md`,
`rollback-drill-dry-run-template.md`,
`control-plane-rollback-runbook.md`, `rollback-drill-plan.md`, and
`route-owner-approval-packet-20260328.md` still keep generated
preparation/readiness artifacts stay grounded beneath the executable
storage/artifact blocker decomposition only while the route-owner / storage
sign-off row remains pending-state repo truth.

This verification maps dry-run readiness truth only:

- it does **not** prove an approved route-owner / rollback-owner artifact
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove a recorded rollback drill with real operator names and timestamps
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Shadow review truth audit

Run
`python3 scripts/audit_backend_rust_shadow_review_truth.py --artifacts-dir .omx/artifacts/shadow-review-truth-audit`
to confirm `shadow-mirror-policy.md`,
`first-live-shadow-sample-set-packet-20260328.md`,
`route-owner-approval-packet-20260328.md`, and
`phase5-decommission-blockers-20260329.md` still keep the shadow review lane
grounded as review-ready and approver-pending only beneath the executable
storage/artifact blocker decomposition.

This verification maps shadow review truth only:

- it does **not** prove live shadow enablement
- it does **not** prove external approver review completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
- it does **not** prove Phase 5 blocker closure

## Rust runtime state public operational endpoint evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_state --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`

Result:

- PASS: Rust `GET /runtime/state` and the retained
  `GET /_internal/runtime-state` return the same runtime owner-state payload.
- PASS: the runtime-state payload reports global mode, current write owner,
  production-write allowance, candidate domains, per-domain ownership surfaces,
  and public route-family readiness flags (`disabled`, `shadow`,
  `candidate_write`, or `rust_owner`) derived from the existing route-family
  migration contracts.
- PASS: non-GET access to `/runtime/state` remains rejected with
  `405 Method Not Allowed`.

This verification maps Phase 1 observability/foundation only:

- it does **not** change `DEFAULT_API_UPSTREAM`
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove any new route-family owner flip
- it does **not** prove Python retirement

## Rust API shell config parity evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell config --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell candidate_write_config_reuses_api_shell_config_parity --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-auth crypto --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell provider_credential_write_sidecar_valid_requests_reach_db_pool_boundary --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell model_preset_validate_gateway_valid_request_reaches_db_pool_boundary --quiet`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `git diff --check`

Result:

- PASS: Rust `ApiShellConfig` now maps Python-compatible auth, provider,
  storage, Redis, and database env inputs through one testable config object.
- PASS: Python-style `postgresql+asyncpg://...` URLs normalize to the
  `postgres://...` form expected by Rust `sqlx`, while existing `postgres://`
  values remain accepted.
- PASS: auth config preserves `SECRET_KEY`, HS256 JWT TTLs, `BCRYPT_COST`, and
  Python-compatible AES-256-GCM `ENCRYPTION_KEY` validation.
- PASS: provider config preserves the Python `OPENAI_COMPAT_LITELLM_ENABLED`
  boolean semantics, and runtime/app state now receives provider/auth/storage
  settings from Rust config rather than scattered env reads.

This verification maps Phase 1 config parity only:

- it does **not** change `DEFAULT_API_UPSTREAM`
- it does **not** prove broad public `/api` cutover
- it does **not** prove provider credential sign-off or external provider reachability
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove runtime/scheduler handoff
- it does **not** prove Python retirement

## Rust runtime metrics observability evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_metrics --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_state --quiet`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `git diff --check`

Result:

- PASS: runtime owner-state payload construction moved into a dedicated Rust
  `observability` module instead of remaining embedded in `app.rs`.
- PASS: Rust `GET /runtime/metrics` reports global runtime mode, write owner,
  production-write allowance, route-family readiness counts, and ownership
  surface owner counts from the same source as `GET /runtime/state`.
- PASS: non-GET access to `/runtime/metrics` remains rejected with
  `405 Method Not Allowed`.

This verification maps Phase 1 observability/foundation only:

- it does **not** change `DEFAULT_API_UPSTREAM`
- it does **not** prove broad public `/api` cutover
- it does **not** prove runtime/scheduler handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove any new route-family owner flip
- it does **not** prove Python retirement

## Runtime queue in-flight rollback policy evidence

Fresh verification on 2026-05-22:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_job_queue_contracts --quiet`
- `cd backend && uv run --frozen --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 --with-requirements requirements-test.txt pytest tests/contracts/test_runtime_job_queue_contracts.py tests/docs/test_audit_backend_rust_runtime_job_queue_contract_truth.py -q`
- `python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit`

Result:

- PASS: `runtime_job_queue_contracts.rs` and `runtime_job_queue_contracts.json` now carry `in_flight_rollback_policy` and `dual_completion_window` for every runtime domain.
- PASS: key Rust-owned/candidate lanes require drain before rollback (`export`, `backup`, `maintenance cleanup`, `memory rebuild vectors`) while scaffolds stay `fail:` because they have no production in-flight work.
- PASS: dual-completion windows are explicitly forbidden for job id / schedule key / cleanup envelope identities before any future owner movement.

This verification maps Phase 2 runtime policy truth only:

- it does **not** prove live drain execution
- it does **not** prove production failover or requeue execution
- it does **not** prove old-consumer shutdown
- it does **not** prove production reliable-queue runtime integration
- it records Redis reliable-queue adapter claim/ack/retry/dead-letter plan shapes; it does **not** wire that adapter to production workers, replace current BRPOP/ListQueueBroker paths, prove live old-consumer drain, or retire TaskIQ/Python
- it does **not** prove scheduler ownership transfer
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Rust reliable queue scaffold evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell reliable_queue --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_job_queue_contracts --quiet`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `uv run --with-requirements backend/requirements.txt --with-requirements backend/requirements-test.txt python -m pytest backend/tests/contracts/test_runtime_job_queue_contracts.py backend/tests/docs/test_audit_backend_rust_runtime_job_queue_contract_truth.py -q`
- `python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit`
- `git diff --check`

Result:

- PASS: Rust reliable queue scaffold covers message validation, claim leases,
  acknowledgement targets, retry scheduling, lease expiry, and dead-letter
  disposition as pure contract code.
- PASS: runtime job queue contract truth now records the scaffold as Phase 2
  prep only and keeps existing Redis list / BRPOP workers as current production
  runtime and rollback path.
- PASS: docs/audit tests fail if the scaffold is silently wired to Redis/BRPOP
  production semantics without updating the contract boundary.

This verification maps Phase 2 reliable queue prep only:

- it does **not** prove production reliable-queue runtime integration
- it records Redis reliable-queue adapter claim/ack/retry/dead-letter plan shapes; it does **not** wire that adapter to production workers, replace current BRPOP/ListQueueBroker paths, prove live old-consumer drain, or retire TaskIQ/Python
- it does **not** replace TaskIQ
- it does **not** prove scheduler ownership transfer
- it does **not** prove restore executor ownership
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Rust scheduler lock scaffold evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell scheduler_lock --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_job_queue_contracts --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell parity_contracts_payload_reports_runtime_job_queue_boundaries --quiet`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `uv run --with-requirements backend/requirements.txt --with-requirements backend/requirements-test.txt python -m pytest backend/tests/contracts/test_runtime_job_queue_contracts.py backend/tests/docs/test_audit_backend_rust_runtime_job_queue_contract_truth.py -q`
- `python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit`
- `git diff --check`

Result:

- PASS: Rust scheduler lock scaffold covers request validation, deterministic
  domain-scoped lock keys, active-lock duplicate suppression, and expired-lock
  retry decisions as pure contract code.
- PASS: runtime job queue contract truth records the scheduler lock scaffold as
  Phase 2 prep only while Python TaskIQ scheduler remains the production and
  rollback path for diary/moments/full cron domains.
- PASS: docs/audit tests fail if the scheduler lock scaffold is silently wired
  to Redis/SET NX production semantics without updating the contract boundary.

This verification maps Phase 2 scheduler lock prep only:

- it does **not** prove production scheduler lock integration
- it does **not** prove live Redis duplicate-suppression proof under production cron
- it does **not** replace Python TaskIQ scheduler
- it does **not** transfer diary/moments/full cron ownership
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Rust scheduler lock Redis adapter evidence

Fresh verification on 2026-05-14:

- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell scheduler_lock_redis --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell scheduler_lock --quiet`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell runtime_job_queue_contracts --quiet`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell --quiet`
- `cargo fmt --manifest-path rust/Cargo.toml --all --check`
- `uv run --with-requirements backend/requirements.txt --with-requirements backend/requirements-test.txt python -m pytest backend/tests/contracts/test_runtime_job_queue_contracts.py backend/tests/docs/test_audit_backend_rust_runtime_job_queue_contract_truth.py -q`
- `python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit`
- `git diff --check`

Result:

- PASS: Rust scheduler lock Redis adapter materializes deterministic lock keys
  into `SET ... PX ... NX` write shape and keeps TTL positive.
- PASS: duplicate suppression reads current owner and `PTTL` after a failed
  `SET NX` without wiring any production cron domain to Rust.
- PASS: owner-checked release reads the current Redis owner and deletes the lock
  only when it still matches the acquired lease owner.
- PASS: docs/audit tests fail if the Redis adapter loses the `NX` condition or
  owner-checked release guard, or drifts into implicit scheduler ownership claims.

This verification maps Phase 2 scheduler lock Redis adapter prep only:

- it does **not** prove production scheduler lock integration
- it does **not** prove production scheduler lock release integration
- it does **not** prove live Redis duplicate-suppression proof under production cron
- it does **not** replace Python TaskIQ scheduler
- it does **not** transfer diary/moments/full cron ownership
- runtime/scheduler handoff is source-bound ready for the runtime lane only
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Rust table-fill batch-plan candidate primitive evidence

Fresh verification on 2026-05-16:

- `python3 -m py_compile backend/app/services/memory_rebuild.py backend/app/services/rust_candidate_write.py backend/tests/unit/services/test_memory_rebuild.py backend/tests/unit/services/test_rust_candidate_write.py scripts/audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py backend/tests/docs/test_audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py`
- `uv run --with-requirements backend/requirements.txt --with-requirements backend/requirements-test.txt python -m pytest backend/tests/unit/services/test_memory_rebuild.py backend/tests/unit/services/test_rust_candidate_write.py backend/tests/docs/test_audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py -q`
- `uv run --with-requirements backend/requirements.txt --with-requirements backend/requirements-test.txt python -m pytest backend/tests/docs/test_audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py -q`
- `cargo fmt --manifest-path rust/Cargo.toml -p blackbox-api-shell --check`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell --lib`
- `python3 scripts/audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py --artifacts-dir .omx/artifacts/phase-d-memory-rebuild-table-fill-all-runtime-prep-truth-latest`
- `git diff --check`

Result:

- PASS: `memory_table_fill_batch_plan.rs` mirrors Python `_build_table_fill_batches(...)`
  warm-up/window cadence as a pure candidate planning primitive.
- PASS: `/_internal/candidate-write/memory-table-fill-batch-plan` is gated to
  candidate_write mode and returns batch ranges plus a non-owner-flip stop-line.
- PASS: Python `memory_rebuild` validates the Rust batch ranges against its
  local fallback before use, and falls back on unavailable, malformed, or
  drifted Rust payloads.

This verification maps table-fill batch planning only:

- it does **not** enqueue table_fill/all rebuild jobs
- it does **not** run LLM generation or table-fill apply in Rust
- it does **not** prove production table_fill/all runtime ownership transfer
- it does **not** prove live queue partition cutover, old-emitter shutdown, or rollback proof
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement

## Rust table-fill apply partial-failure shape evidence

Fresh verification on 2026-05-16:

- `cargo fmt --manifest-path rust/Cargo.toml -p blackbox-api-shell --check`
- `cargo check --manifest-path rust/Cargo.toml -p blackbox-api-shell`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell --lib memory_table_fill_apply_runtime::tests::apply_runtime_python_compatible_failures_do_not_surface_record_ids -- --nocapture`

Result:

- PASS: Rust table-fill apply runtime now leaves failed instruction `record_id`
  empty for not-found and repository-error paths, matching Python
  `InstructionResult` partial-failure shape.
- PASS: the repository-neutral rollback hook remains present for repository
  errors without turning the Rust primitive into production owner.

This verification maps apply-result shape parity only:

- it does **not** prove live SQL transaction/commit/rollback parity
- it does **not** replace Python `apply_fill_instructions(...)` production ownership
- it does **not** prove table_fill/all memory rebuild runtime migration
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement


## DB / migration ownership truth evidence

Fresh verification on 2026-05-17:

- `python3 scripts/audit_backend_rust_db_migration_ownership_truth.py --artifacts-dir .omx/artifacts/db-migration-ownership-truth-audit`
- `cd backend && uv run --with-requirements requirements-test.txt python -m pytest tests/docs/test_audit_backend_rust_db_migration_ownership_truth.py -q`
- `git diff --check`

Result:

- PASS: `db-migration-ownership-adr-20260517.md` records that Alembic + Python SQLAlchemy `Base.metadata` remains the current schema migration truth.
- PASS: Rust SQLx direct-query usage is mapped as runtime query usage under route-owner/candidate-write gates, not migration ownership.
- PASS: future Rust schema ownership is blocked on SQLx drift checks, rollback-compatible migration policy, and explicit migration-owner approval.

This verification maps Phase 1 DB/migration ownership truth only:

- it does **not** prove Rust schema migration ownership transfer
- it does **not** prove broad public `/api` cutover
- it does **not** prove any new route-family production write ownership
- it does **not** prove runtime/scheduler handoff
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
- SQLx compile alone is not schema ownership

## Fresh branch verification on 2026-06-05

Fresh verification on the current `spike/backend-rust-planning` branch:

- `python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-r0`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell config -- --nocapture`
- `cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell observability -- --nocapture`
- `python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-r2`
- `python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-cron-r2`
- `python3 scripts/audit_backend_rust_moments_diary_cron_owner_truth.py --artifacts-dir .omx/artifacts/moments-diary-cron-r2`
- `python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-r2`
- `python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir .omx/artifacts/storage-artifact-r3`

Result:

- PASS: the public route-family matrix audit is green on current source truth.
- PASS: Rust config and observability tests pass for the current substrate surface.
- PASS: runtime/scheduler, backup cron, moments/diary cron, table-fill, and storage/artifact blocker audits are green at the truth-layer level.
- NOTE: the media residual route drift called out in the plan is already closed in current code truth, so no media-route code edit was needed in this branch step.

This verification maps branch-state truth only:

- it does **not** prove new production owner transfer
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement
