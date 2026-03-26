# Deploy unit inventory for Rust migration

Date: 2026-03-26
Status: draft inventory
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`

## Current topology evidence

### Bundled runtime image

- `Dockerfile:24-65`
  - one runtime image contains Python backend, TaskIQ worker, TaskIQ scheduler,
    Next.js standalone output, and nginx
- `docker-entrypoint.sh:6-47`
  - one entrypoint runs Alembic, uvicorn, TaskIQ worker, TaskIQ scheduler,
    frontend server, and nginx in one process family
- `nginx.conf:17-56`
  - one `/api/` upstream points only at the Python backend
- `docker-compose.yml:42-66`
  - one `blackbox` service exposes the app and mounts storage as a single unit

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
the unit level. Today, a failure or rollback in one part of the stack forces a
restart of the whole runtime family.

## Current deploy units

There is effectively only one deployable application unit today:

1. `blackbox`
   - contains edge, frontend, API, worker, scheduler
   - shares one image lifecycle
   - shares one entrypoint
   - shares one rollback boundary

Infra services are already separate:

1. `postgres`
2. `redis`

## Required target units before Rust write ownership

### 1. Edge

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

This topology is the minimum viable operational baseline for later introducing:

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
- removal from traffic should be possible by edge switch alone

### Rust worker / scheduler
- disablement should be domain-scoped and must not create double producers

## Acceptance criteria for this artifact

- current single-unit topology is evidenced
- target independent units are explicit
- split-ready Python topology is explicit
- later Rust insertion points are explicit
- rollback blast radius is described per unit
