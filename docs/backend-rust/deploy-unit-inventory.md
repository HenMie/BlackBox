# Deploy unit inventory for Rust migration

Date: 2026-03-26
Status: draft inventory
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`

## Current topology evidence

### Shared runtime image plus split runtime roles

- `Dockerfile:24-65`
  - one runtime image contains Python backend, TaskIQ worker, TaskIQ scheduler,
    Next.js standalone output, and nginx
- `docker-entrypoint.sh:4-197`
  - one shared entrypoint script still ships with the image, but it now exposes
    explicit role-specific launch paths for `api`, `worker`, `scheduler`,
    `frontend`, `gateway`, `rust-api`, `rust-memory-writeback-worker`, and
    `all`
- `nginx.conf:5-225`
  - env-driven upstream selection now exists for the current narrow
    candidate-write internals (`CHAT_API_UPSTREAM`,
    `TOKEN_USAGE_API_UPSTREAM`, `MEMORY_WRITEBACK_API_UPSTREAM`) while the
    public `/api/` surface still defaults to Python
  - backup public-read shadow lookup traffic is a separate internal
    control-plane lane: Python client code can steer
    `/_internal/backup/job-status|export-history|list/lookup` through
    `BACKUP_READ_API_UPSTREAM` without changing public `/api/v1/data`
    ownership or the Python runtime/storage owner chain
- `docker-compose.yml:38-238`
  - compose now exposes separate runtime services for `blackbox-api`,
    `blackbox-worker`, `blackbox-scheduler`, `blackbox-frontend`,
    `blackbox-gateway`, `blackbox-rust-api`, and
    `blackbox-rust-memory-writeback-worker`
  - each runtime service now has its own healthcheck
  - storage remains shared for the Python-owned storage/artifact chain

### Backend ownership surface

- `backend/app/main.py:11-37`
  - one FastAPI app imports routers across auth, conversations, memory,
    providers, media, backup, diary, moments, token usage, admin, and prompts
- `backend/app/main.py:62-84`
  - all routers are mounted into one API runtime
- `backend/app/main.py:145-156`
  - the API runtime also owns broker startup and shutdown lifecycle
- `backend/app/taskiq_broker.py:1-20`
  - worker broker is Redis `ListQueueBroker`
- `backend/app/taskiq_scheduler.py:1-8`
  - scheduler uses `LabelScheduleSource`

## Why this inventory matters

Before any Rust production-write handoff, deploy ownership must be separable at
the unit level. The repo is materially closer than the earlier single-unit
snapshot, but rollback still shares one built image and the public route-owner
split remains narrower than a full `/api` cutover.

## Current deploy units

There are now multiple **runtime service units** at the compose / entrypoint
layer, even though they still share one built image:

1. `blackbox-api`
2. `blackbox-worker`
3. `blackbox-scheduler`
4. `blackbox-frontend`
5. `blackbox-gateway`
6. `blackbox-rust-api`
7. `blackbox-rust-memory-writeback-worker`

Current remaining limitation:

- these units are independently startable/selectable, but not yet independently
  versioned images
- the public route-owner split is still narrow rather than `/api`-wide
- `BACKUP_READ_API_UPSTREAM` is only a backup shadow-read control-plane switch,
  not a public backup/export/restore route-owner handoff
- storage/artifact ownership is still intentionally Python-owned

Infra services are already separate:

1. `postgres`
2. `redis`

## Required target units before Rust write ownership

### 1. Edge / gateway

Responsibilities:
- external HTTP entry point
- route-owner switch
- shadow / mirror policy enforcement

Minimum health signal:
- config loads
- upstream targets resolvable

### 2. Frontend

Responsibilities:
- Next.js app only

Minimum health signal:
- `/` responds successfully

### 3. Python API

Responsibilities:
- current `/api` owner until a domain is migrated
- auth/session compatibility
- non-migrated routers
- broker client use for enqueue sites that still belong to Python

Minimum health signal:
- `/docs` or dedicated health endpoint responds
- DB connectivity
- Redis connectivity if enqueue paths remain active

### 4. Python worker

Responsibilities:
- TaskIQ task execution for Python-owned domains

Minimum health signal:
- broker connectivity
- can discover registered task modules

### 5. Python scheduler

Responsibilities:
- cron / labeled schedule source for Python-owned domains

Minimum health signal:
- broker connectivity
- single-run semantics proof path

### 6. Rust API

Responsibilities:
- shadow or read-only parity first
- later only explicitly migrated write domains

Minimum health signal:
- parity harness target health
- route readiness under edge selection

### 7. Rust worker

Responsibilities:
- only after job semantics ADR approval
- only for explicitly migrated job domains

Minimum health signal:
- queue backend connectivity
- domain-specific idempotency evidence

### 8. Rust scheduler

Responsibilities:
- only after cron semantics are proven and approved

Minimum health signal:
- lease / uniqueness evidence

## Split-ready Python topology

The first safe split does **not** require Rust to own production writes yet.
It only requires Python runtime roles to become independently deployable:

```text
[edge]
  ├── [frontend]
  ├── [python-api]
  ├── [python-worker]
  └── [python-scheduler]
```

This topology is now partially implemented at the service/role layer and is the
minimum viable operational baseline for later introducing:

```text
[edge]
  ├── [frontend]
  ├── [python-api]
  ├── [rust-api shadow/read-only]
  ├── [python-worker]
  ├── [python-scheduler]
  ├── [rust-worker future]
  └── [rust-scheduler future]
```

## Per-unit rollback blast radius goal

### Edge
- rollback should change routing without rebuilding API or worker images

### Frontend
- rollback should not restart API / worker / scheduler

### Python API
- rollback should not stop worker or scheduler if they are healthy

### Python worker
- rollback should not change API route ownership

### Python scheduler
- rollback should not require API restart

### Rust API
- removal from the current narrow candidate-write lanes should be possible by
  edge switch alone

### Rust worker / scheduler
- disablement should be domain-scoped and must not create double producers

## Acceptance criteria for this artifact

- current shared-image plus split-role topology is evidenced
- target independent units are explicit
- split-ready Python topology is explicit
- later Rust insertion points are explicit
- rollback blast radius is described per unit
