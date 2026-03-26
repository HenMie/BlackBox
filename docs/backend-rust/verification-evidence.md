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
