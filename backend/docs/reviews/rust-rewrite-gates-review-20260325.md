# Backend Rust rewrite deploy-split / verification gates review

Date: 2026-03-25
Worker: worker-3
Scope: review/documentation lane for `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Verdict

The current plan is **directionally correct and materially grounded**, but the repo still lacks
several required execution artifacts. The most important finding is that the proposed hard gate
for **deploy split before any Rust production-write ownership** is justified by current runtime
coupling, and the repo does **not** yet contain the cutover control-plane artifacts or truth-source
corpora needed to advance beyond a review/planning lane.

## Grounding summary

### Deploy split is a real hard gate, not planning theater

Evidence from the current runtime shows that backend ownership is still bundled into a single
container/process topology:

- `Dockerfile:24-65` builds one runtime image that contains Python backend, TaskIQ worker,
  TaskIQ scheduler, Next.js runtime, and nginx.
- `docker-entrypoint.sh:6-47` starts migrations, uvicorn, TaskIQ worker, TaskIQ scheduler,
  frontend, and nginx from one entrypoint and kills all siblings when any one exits.
- `nginx.conf:17-56` exposes only one `/api/` upstream, with no route-owner split or shadow /
  mirror control plane.
- `docker-compose.yml:42-66` deploys a single `blackbox` service with one healthcheck and one
  storage mount, which means rollback/granular ownership cannot be isolated per runtime role.

Because of this topology, giving Rust any production write ownership before deploy split would
combine three risks at once: route ownership, job runtime ownership, and rollback blast radius.
The plan's hard gate is therefore supported by repo evidence.

### Current backend semantics contain hidden ownership traps

#### 1. Chat write path is not only HTTP + SSE

- `backend/app/routers/conversations.py:82-88` wraps SSE with `EventSourceResponse` and explicit
  anti-buffering headers.
- `backend/app/services/chat.py:195-231` emits ordered stream events beginning with
  `message_start`.
- `backend/app/services/chat.py:907-980` also emits `image_job` and `memory_update` side-band
  events and manually pushes `memory_writeback_task` to Redis because normal TaskIQ enqueueing can
  fail inside the SSE async generator context.
- `backend/app/services/chat.py:982-1005` finalizes token usage and emits `token_usage` before the
  stream completes.

This means Phase 2 chat work cannot be judged by text streaming alone. Any parity harness must
cover event ordering, side-band events, TaskIQ enqueue behavior, and token ledger writes.

#### 2. Job semantics are broader than one queue abstraction

- `backend/app/taskiq_broker.py:1-20` uses `ListQueueBroker` and eager task import discovery.
- `backend/app/taskiq_scheduler.py:1-8` uses `LabelScheduleSource`, so cron semantics depend on
  scheduler labels rather than a standalone schedule registry.
- `backend/app/routers/backup.py:87-111`, `backend/app/routers/memory.py:674`,
  `backend/app/routers/moments.py:213`, and `backend/app/services/backup_restore.py:355` enqueue
  tasks from multiple domains.
- `backend/app/models/token_usage.py:54-67` defines `async_jobs` with shared state fields
  (`status`, `payload`, `result`, `attempts`, `max_attempts`, `error_message`) that already act as
  a cross-domain job contract.

So the plan is right to require a job semantics ADR before locking a Rust runtime such as Apalis.
The repo currently proves job behavior exists, but not yet as an explicit ADR-backed contract.

#### 3. Storage/artifact ownership is still singular and Python-centric

- `docker-compose.yml:49-50` mounts a single storage path into `/app/backend/storage`.
- `backend/app/routers/backup.py` and `backend/app/services/backup_restore.py` keep backup/export /
  restore behavior attached to Python job execution.
- `docker-entrypoint.sh:6-47` runs migrations plus all runtime roles in the same container, so
  storage cleanup authority cannot yet move independently.

The plan's separate storage migration ADR gate is therefore appropriate rather than over-cautious.

## What is already usable as verification seed material

The repo does not yet contain the final truth-source corpus, but it does contain useful starting
points for building one:

### Provider validation fixture seed
- `backend/tests/unit/services/test_provider_validation.py:8-52`
  - covers private-network blocking
  - covers non-HTTPS rejection
  - covers provider auth failure mapping
  - covers unsupported-provider behavior

Gap: it is still a unit-test seed, not a frozen parity corpus across Python vs Rust.

### AsyncJob state seed
- `backend/tests/unit/services/test_memory_rebuild.py:157-173` exercises progress updates into
  `AsyncJob.result`.
- `backend/tests/api/test_backup_router.py:19-37,101-119,163-202` exercises job state serialization,
  export history, and sanitized failure surfaces.

Gap: no dedicated state-transition corpus currently captures `pending -> running -> completed /
failed / cancelled / retry` as a durable migration truth source.

### SSE contract seed
- `backend/tests/unit/services/test_chat_service.py` already asserts stream event shapes such as
  `message_start`, `memory_update`, `token_usage`, and error/done ordering.

Gap: these are test assertions, not versioned golden transcripts tied to cutover gates.

## Missing artifacts that block Phase 3 by repo truth

The following required artifacts are **not currently present** in the repo/worktree:

1. **Deploy split artifact set**
   - no separate backend/worker/scheduler production deploy units
   - no route-owner control-plane config for Python-vs-Rust `/api` traffic
   - no mirror/shadow routing artifact under nginx or compose manifests

2. **Truth-source corpus artifact set**
   - no versioned SSE golden transcript corpus
   - no versioned memory retrieve golden query corpus
   - no provider validation parity corpus beyond unit tests
   - no dedicated AsyncJob state-transition corpus

3. **ADR artifact set**
   - no checked-in job semantics ADR
   - no checked-in storage migration ADR
   - no cutover control-plane ADR / runbook describing route owner, rollback owner, and emitter
     shutdown evidence

## Review on plan quality

### What the plan gets right

- Correctly treats deploy split as a precondition for **production-write ownership**, not for all
  Rust experimentation.
- Correctly keeps chat in **shadow-first, ownership-later** mode.
- Correctly makes Alembic the exclusive schema author while Python still owns any production write
  path.
- Correctly separates auth compatibility, job semantics, storage migration, and truth-source corpus
  into independent hard gates.
- Correctly narrows Phase 3 ownership so media / backup / admin / long-tail CRUD do not sneak into
  the first write cutover.

### What still needs to become executable artifacts

1. A deploy-split spec that names the first independent units and their rollback boundaries.
2. A truth-source corpus layout proposal (paths, fixture format, ownership, refresh rules).
3. A job semantics ADR that answers enqueue durability, retry, cron de-dup, idempotency, rollback,
   and old-emitter shutdown.
4. A verification runbook mapping each gate to concrete commands, fixtures, and pass/fail evidence.

## Recommended execution order for the next lane

1. **Deploy split first-class spec**
   - Define separate deploy units for API, worker, scheduler, and frontend/edge.
   - Add route-owner and rollback-owner artifacts.
2. **Truth-source corpus scaffolding**
   - Freeze SSE transcript fixtures.
   - Freeze provider validation fixtures.
   - Freeze AsyncJob state transitions.
3. **Job semantics ADR**
   - Use current TaskIQ/ListQueueBroker/LabelScheduleSource behavior as the baseline contract.
4. **Parity harness design**
   - Tie every parity result back to the frozen corpus, not ad-hoc test output.

## Verification evidence

### Repo grounding
- `nl -ba backend/app/main.py | sed -n '41,90p;131,170p'` -> PASS
- `nl -ba Dockerfile | sed -n '1,120p'` -> PASS
- `nl -ba docker-entrypoint.sh | sed -n '1,120p'` -> PASS
- `nl -ba nginx.conf | sed -n '1,120p'` -> PASS
- `nl -ba backend/app/taskiq_broker.py | sed -n '1,80p'` -> PASS
- `nl -ba backend/app/taskiq_scheduler.py | sed -n '1,80p'` -> PASS
- `nl -ba backend/app/services/chat.py | sed -n '186,270p;941,1005p'` -> PASS
- `nl -ba backend/app/routers/conversations.py | sed -n '70,110p;480,560p'` -> PASS
- `nl -ba backend/app/routers/memory.py | sed -n '900,980p'` -> PASS
- `nl -ba backend/app/services/provider_validation.py | sed -n '1,180p'` -> PASS
- `nl -ba backend/app/models/token_usage.py | sed -n '1,180p'` -> PASS
- `nl -ba docker-compose.yml | sed -n '1,220p'` -> PASS

### Artifact gap checks
- `find . -maxdepth 3 \( -name 'Cargo.toml' -o -name '*.rs' \)` -> PASS (no Rust workspace yet; review lane only)
- `rg -n "golden|corpus|fixture|transcript|parity|shadow|dual-run|mirror|Apalis|ADR|job semantics|deploy split" backend frontend tests e2e .` -> PASS (shows seeds, but no dedicated ADR/corpus artifacts)

### Verification environment notes
- `command -v python && python --version && command -v uv || true` -> PASS (`Python 3.13.12`, `uv` present)
- `ls backend/.venv` -> FAIL/absent in this worktree

Because this lane is review/documentation-only, no source behavior was changed and no runtime test
suite was executed. The lack of `backend/.venv` means backend pytest/lint/typecheck commands are
not presently runnable in this detached worktree without first bootstrapping dependencies.
