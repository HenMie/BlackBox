# Deploy unit inventory for Rust migration

Date: 2026-03-26
Status: draft inventory
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`

## Current topology evidence

### Stage-targeted runtime base plus split runtime roles

- `Dockerfile:24-111`
  - one shared `runtime-base` still contains Python backend, TaskIQ worker,
    TaskIQ scheduler, Next.js standalone output, nginx, and the Rust API binary
  - the Dockerfile now also exposes explicit stage targets for `api-runtime`,
    `worker-runtime`, `scheduler-runtime`, `frontend-runtime`,
    `gateway-runtime`, `rust-api-runtime`,
    `rust-memory-writeback-worker-runtime`,
    `rust-memory-rebuild-worker-runtime`,
    `rust-export-worker-runtime`,
    `rust-backup-worker-runtime`,
    `rust-backup-cron-scheduler-once-runtime`,
    `rust-moments-diary-cron-scheduler-preview-runtime`,
    `rust-moments-diary-cron-scheduler-enqueue-once-runtime`,
    `rust-moments-diary-cron-scheduler-duplicate-probe-runtime`,
    `rust-moments-diary-cron-scheduler-runtime`,
    `rust-moments-diary-worker-claim-once-runtime`,
    `rust-moments-diary-worker-dispose-once-runtime`, and
    `rust-moments-diary-worker-runtime`
  - each runtime target stamps an `io.blackbox.runtime-unit` label and defaults
    `BLACKBOX_RUNTIME_ROLE` to the matching unit, so the build graph can emit
    independently taggable artifacts without changing the shared filesystem
    payload yet
- `docker-entrypoint.sh:4-235`
  - one shared entrypoint script still ships with the image, but it now exposes
    explicit role-specific launch paths for `api`, `worker`, `scheduler`,
    `frontend`, `gateway`, `rust-api`, `rust-memory-writeback-worker`,
    `rust-memory-rebuild-worker`, `rust-export-worker`,
    `rust-backup-worker`, `rust-backup-cron-scheduler-once`,
    `rust-moments-diary-cron-scheduler-preview`,
    `rust-moments-diary-cron-scheduler-enqueue-once`,
    `rust-moments-diary-cron-scheduler-duplicate-probe`,
    `rust-moments-diary-cron-scheduler`,
    `rust-moments-diary-worker-claim-once`,
    `rust-moments-diary-worker-dispose-once`,
    `rust-moments-diary-worker`, and `all`
- `nginx.conf:5-225`
  - env-driven upstream selection now exists for `DEFAULT_API_UPSTREAM`,
    `CHAT_API_UPSTREAM`, `TOKEN_USAGE_API_UPSTREAM`,
    `MEMORY_WRITEBACK_API_UPSTREAM`, `BACKUP_READ_API_UPSTREAM`, and
    `AUTH_API_UPSTREAM`; the default public `/api/` upstream now defaults to
    Rust through `DEFAULT_API_UPSTREAM`, but that is public ingress only and
    does not prove restore/import runtime closeout, storage/artifact handoff,
    runtime/scheduler handoff, approval/review closure, Phase 5 decommission,
    or Python retirement
  - backup public-read shadow lookup traffic is a separate internal
    control-plane lane, and the same upstream now also carries the narrow
    public backup-read GET family: Python client code can steer
    `/_internal/backup/job-status|export-history|list/lookup`, while nginx can
    route `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and
    `GET /api/v1/data/export/{job_id}/download`, and
    `GET /api/v1/data/jobs/{job_id}` through `BACKUP_READ_API_UPSTREAM`
    without changing restore/import runtime closeout, scheduler/runtime, broad
    storage/artifact authority, or the Python runtime/storage owner chain
- `docker-compose.yml:38-335`
  - compose now exposes separate runtime services for `blackbox-api`,
    `blackbox-worker`, `blackbox-scheduler`, `blackbox-frontend`,
    `blackbox-gateway`, `blackbox-rust-api`,
    `blackbox-rust-memory-writeback-worker`,
    `blackbox-rust-memory-rebuild-worker`,
    `blackbox-rust-export-worker`,
    `blackbox-rust-backup-worker`, the one-shot backup scheduler lane
    `blackbox-rust-backup-cron-scheduler-once`, the moments/diary one-shot
    scheduler prep lanes `blackbox-rust-moments-diary-cron-scheduler-preview`,
    `blackbox-rust-moments-diary-cron-scheduler-enqueue-once`, and
    `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe`, the gated
    persistent `blackbox-rust-moments-diary-cron-scheduler`, and the candidate
    worker drill lanes `blackbox-rust-moments-diary-worker-claim-once` and
    `blackbox-rust-moments-diary-worker-dispose-once` plus the gated
    persistent worker execution-foundation lane
    `blackbox-rust-moments-diary-worker`
  - each runtime service now points at its own Docker build target
    (`BLACKBOX_*_BUILD_TARGET`) and its own default image ref
    (`BLACKBOX_*_IMAGE`) instead of relying on one shared runtime tag
  - each runtime service now has its own healthcheck
  - storage remains shared for the Python-owned storage/artifact chain
- `.github/workflows/ci.yml:67-92`
  - CI now builds every runtime target separately, so broken unit-specific
    images fail before release publication
- `.github/workflows/release.yml:12-88`
  - release now publishes per-unit tags (`blackbox-api`, `blackbox-worker`,
    `blackbox-scheduler`, `blackbox-frontend`, `blackbox-gateway`,
    `blackbox-rust-api`, `blackbox-rust-memory-writeback-worker`,
    `blackbox-rust-memory-rebuild-worker`,
    `blackbox-rust-export-worker`, and
    `blackbox-rust-backup-worker`, `blackbox-rust-backup-cron-scheduler-once`,
    `blackbox-rust-moments-diary-cron-scheduler-preview`,
    `blackbox-rust-moments-diary-cron-scheduler-enqueue-once`,
    `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe`,
    `blackbox-rust-moments-diary-cron-scheduler`,
    `blackbox-rust-moments-diary-worker-claim-once`,
    `blackbox-rust-moments-diary-worker-dispose-once`, and
    `blackbox-rust-moments-diary-worker`) from the matching runtime targets
  - stop line: this is image-versioning infrastructure only; it does **not** by
    itself claim storage handoff, broad public `/api` ownership transfer, or
    Python retirement
- `docs/backend-rust/deploy-unit-restart-drill-20260331.md`
  - repo-backed summary of one live drill proving the pre-artifact-worker
    runtime services can be force-recreated with `docker compose --env-file
    <effective-env> up -d --no-deps --force-recreate <service>` while the other
    runtime services and dependency services keep their container ids
  - stop line: that 2026-03-31 drill predates `blackbox-rust-export-worker`,
    `blackbox-rust-backup-worker`, and the one-shot
    `blackbox-rust-backup-cron-scheduler-once` runtime lane, and predates the
    moments/diary cron scheduler prep units, so both artifact worker lanes still
    need their own no-deps restart evidence while the one-shot scheduler lanes
    stay outside the restart-drill shape before claiming restart coverage for
    every current runtime unit
  - the linked `.omx/artifacts/.../compose-effective.env` captures the
    compose-safe env rewrite needed because `.env.dev` is host-oriented

### Backend ownership surface

- `backend/app/main.py:11-37`
  - one FastAPI app imports routers across auth, conversations, memory,
    providers, media, backup, diary, moments, token usage, admin, and prompts
- `backend/app/main.py:62-84`
  - all routers are mounted into one API runtime
- `backend/app/main.py:145-156`
  - the API runtime no longer owns broker startup and shutdown lifecycle
- `backend/app/taskiq_broker.py:1-20`
  - worker broker is Redis `ListQueueBroker`
- `backend/app/taskiq_scheduler.py:1-8`
  - scheduler uses `LabelScheduleSource`

## Why this inventory matters

Before any Rust production-write handoff, deploy ownership must be separable at
the unit level. The repo is materially closer than the earlier single-unit
snapshot: runtime units now have distinct build targets and release paths. But
rollback proof is still only recorded for the reviewed narrow gateway-driven
candidate lanes, and the public route-owner split remains narrower than a full
`/api` cutover.

## Current deploy units

There are now multiple **runtime service units** at the compose / entrypoint
layer, and each unit now also has an explicit Docker build target / release
path:

1. `blackbox-api`
2. `blackbox-worker`
3. `blackbox-scheduler`
4. `blackbox-frontend`
5. `blackbox-gateway`
6. `blackbox-rust-api`
7. `blackbox-rust-memory-writeback-worker`
8. `blackbox-rust-memory-rebuild-worker`
9. `blackbox-rust-export-worker`
10. `blackbox-rust-backup-worker`
11. `blackbox-rust-backup-cron-scheduler-once` (one-shot scheduler lane)
12. `blackbox-rust-moments-diary-cron-scheduler-preview` (one-shot scheduler prep lane)
13. `blackbox-rust-moments-diary-cron-scheduler-enqueue-once` (one-shot scheduler prep lane)
14. `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe` (one-shot scheduler prep lane)
15. `blackbox-rust-moments-diary-cron-scheduler` (gated persistent scheduler runtime lane)
16. `blackbox-rust-moments-diary-worker-claim-once` (candidate worker drill lane)
17. `blackbox-rust-moments-diary-worker-dispose-once` (candidate worker drill lane)
18. `blackbox-rust-moments-diary-worker` (persistent worker execution-foundation lane)

Current remaining limitations:

- the public route-owner split is still narrow rather than `/api`-wide
- `BACKUP_READ_API_UPSTREAM` now carries backup shadow-read control-plane
  traffic plus the narrow backup public-read GET family, but it is still not a
  public backup/export/restore route-owner handoff
- restore/import runtime closeout, scheduler/runtime, and storage/artifact
  ownership are still intentionally Python-owned below the exact Rust public
  ingress rows
- storage/artifact ownership is still intentionally Python-owned
- recorded rollback evidence beyond gateway-only narrow drills is still missing
- `blackbox-rust-export-worker` and `blackbox-rust-backup-worker` no-deps restart evidence are still missing from
  the older 2026-03-31 drill
- `blackbox-rust-backup-cron-scheduler-once` and the three one-shot
  `blackbox-rust-moments-diary-cron-scheduler-*` prep services are one-shot
  runtime units and are intentionally not part of the no-deps restart proof
  shape; the persistent `blackbox-rust-moments-diary-cron-scheduler` remains
  gated and still lacks production old-emitter / no-dual-scheduler proof
- the moments/diary scheduler prep units disable the Python moments/diary cron
  gates only inside their containers and do not claim old-emitter shutdown,
  no-dual-scheduler production proof, scheduler/runtime handoff,
  storage/artifact handoff, Phase 5 decommission, or Python retirement
- the moments/diary candidate worker drill lanes disable the Python moments and
  diary worker gates only inside their one-shot containers and do not claim
  worker execution handoff, LLM generation, `AIMoment`/`AIMomentInteraction`/
  `AIDiaryEntry` write ownership, Python worker shutdown proof,
  no-dual-consumer production proof, scheduler/runtime handoff,
  storage/artifact handoff, Phase 5 decommission, or Python retirement
- the moments/diary persistent worker execution-foundation lane is gated off by
  default and can only classify claimed moments publish / AI-reply / diary
  envelopes and record deterministic `execution-foundation-unavailable`
  retry/dead-letter disposition; it does not success-ack, call LLMs, write
  `AIMoment`/`AIMomentInteraction`/`AIDiaryEntry` rows, prove Python worker
  shutdown, prove no-dual-consumer production state, transfer
  scheduler/runtime ownership, broaden `/api`, transfer storage/artifact
  ownership, or Python retirement
- the new restart drill proves **service-scoped force-recreate / no-deps
  restartability**, but it does **not** yet prove image-tag rollback across
  two different release versions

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

This topology is now partially implemented at the service/role/build-target
layer and is the minimum viable operational baseline for later introducing:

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

## Live restart drill evidence

The repo now carries one repo-backed live summary under:

- `docs/backend-rust/deploy-unit-restart-drill-20260331.md`

This adds repo-backed evidence for **service-scoped runtime-unit
restartability** across the pre-artifact-worker split topology.
`blackbox-rust-export-worker` and `blackbox-rust-backup-worker` are now current runtime units, but this older
drill does not include that lane.

What this drill did:

1. materialized a compose-safe env file from `.env.dev`
2. rewrote container-internal `DATABASE_URL` / `REDIS_URL` from
   `localhost`-style hosts to `postgres` / `redis`
3. brought up the full split topology with that effective env
4. force-recreated each runtime service one at a time with:
   `docker compose --env-file <effective-env> up -d --no-deps --force-recreate <service>`
5. captured `docker compose ps --format json` after every step

What it proved:

- `blackbox-api` can be restarted independently without changing
  `blackbox-worker`, `blackbox-scheduler`, `blackbox-frontend`,
  `blackbox-rust-api`, `blackbox-rust-memory-writeback-worker`, or
  `blackbox-gateway`
- `blackbox-worker` can be restarted independently without changing the API,
  scheduler, frontend, gateway, or Rust lanes
- `blackbox-scheduler` can be restarted independently without changing the API,
  worker, frontend, gateway, or Rust lanes
- `blackbox-frontend` can be restarted independently without changing the API,
  worker, scheduler, gateway, or Rust lanes
- `blackbox-rust-api` can be restarted independently without changing the
  Python runtime services or gateway
- `blackbox-rust-memory-writeback-worker` can be restarted independently
  without changing the Python runtime services or gateway
- `blackbox-rust-memory-rebuild-worker` can be restarted independently
  without changing the Python runtime services or gateway
- `blackbox-gateway` can be restarted independently without changing any API or
  worker lane
- stop line: this specific drill predates `blackbox-rust-export-worker` and
  `blackbox-rust-backup-worker`; a newer published-tag restart drill now covers those artifact-worker services via `v0.2.12` / `v0.2.13`, but this inventory artifact itself still records only the older pre-artifact-worker service-scoped restart set
- dependency services `postgres` and `redis` kept the same container ids across
  every runtime-only restart step

What it does **not** prove:

- broad public `/api` route-owner cutover
- storage/artifact ownership transfer
- Python retirement
- image-tag rollback from one published version to another published version

## Acceptance criteria for this artifact

- current stage-targeted runtime base plus split-role topology is evidenced
- per-unit build/release paths are explicit
- target independent units are explicit
- split-ready Python topology is explicit
- later Rust insertion points are explicit
- rollback blast radius is described per unit
