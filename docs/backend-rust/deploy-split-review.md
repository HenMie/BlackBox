# Deploy split review and gate checklist

Date: 2026-03-25
Worker: worker-3
Scope: review/documentation lane for `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Verdict

The current plan is directionally correct and grounded in repo truth. The hard gate
of **deploy split before any Rust production-write ownership** is justified by the
current single-image, multi-process runtime topology.

At the same time, `d918ec2` materially improved Phase 1 safety: the shared parity
corpus now exists under `backend/tests/contracts/**` and
`backend/tests/fixtures/rust_parity/**`, and the Rust workspace already consumes
that corpus in read-only / shadow-safe tests. The remaining blockers are now
operational ownership artifacts, not missing parity scaffolding.

## Current deploy topology evidence

### Runtime bundling

- `Dockerfile:24-65`
  - one runtime image contains Python backend, TaskIQ worker, TaskIQ scheduler,
    Next.js standalone output, and nginx
- `docker-entrypoint.sh:6-47`
  - one shell entrypoint runs Alembic migrations, uvicorn, TaskIQ worker,
    TaskIQ scheduler, frontend server, and nginx
  - one process exit tears down all siblings
- `nginx.conf:17-56`
  - one `/api/` upstream points to Python backend only
  - no route-owner split, no mirror/shadow config, no rollback switch artifact
- `docker-compose.yml:42-66`
  - one `blackbox` service owns the mounted storage path and single healthcheck

## Why deploy split is a hard gate

Without deploy split, the first Rust production-write cutover would couple:

1. HTTP route ownership

2. job runtime ownership

3. scheduler ownership

4. storage/artifact cleanup ownership

5. rollback blast radius

That coupling is too wide for a safe first write-owner handoff.

## Additional grounding for gate design

### Chat ownership is wider than HTTP ownership

- `backend/app/routers/conversations.py:82-88` — SSE wrapper + anti-buffering
- `backend/app/services/chat.py:195-231` — ordered `message_start` stream contract
- `backend/app/services/chat.py:907-980` — `image_job`,
  `memory_update`, direct Redis enqueue fallback
- `backend/app/services/chat.py:982-1005` — token usage write + `token_usage` event

### Job runtime semantics already exist, but as code not ADR

- `backend/app/taskiq_broker.py:1-20` — `ListQueueBroker`
- `backend/app/taskiq_scheduler.py:1-8` — `LabelScheduleSource`
- `backend/app/models/token_usage.py:54-67` — shared `async_jobs` state contract
- enqueue sites span backup, memory rebuild, moments,
  backup restore, and chat-side writeback

### Storage/artifact ownership is singular today

- `docker-compose.yml:49-50` — one storage mount to `/app/backend/storage`
- `backend/app/routers/backup.py` + `backend/app/services/backup_restore.py`
  - backup/export/restore still tied to Python runtime ownership

## Gate checklist

### Gate A — deploy split ready

- [ ] API runtime can be deployed independently from
  worker/scheduler
- [ ] worker runtime can be deployed independently from API/frontend
- [ ] scheduler runtime can be deployed independently from API/worker
- [ ] edge/router config supports explicit route owner
  selection for Python vs Rust
- [ ] shadow/mirror config exists for Rust read-only or shadow lanes
- [ ] rollback switch can remove Rust from traffic
  without rebuilding the whole stack
- [ ] health checks are per-unit, not single-container aggregate only
- [ ] ownership artifact names storage/artifact owner explicitly

### Gate B — truth-source corpus complete

- [x] chat SSE golden transcripts frozen in
  `backend/tests/fixtures/rust_parity/chat_sse_contracts.json`
- [x] memory retrieve golden corpus frozen in
  `backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json`
- [x] provider validation fixtures frozen in
  `backend/tests/fixtures/rust_parity/provider_validation_contracts.json`
- [x] AsyncJob state-transition corpus frozen in
  `backend/tests/fixtures/rust_parity/async_job_contracts.json`

### Gate C — runtime ADRs approved

- [ ] job semantics ADR approved
- [ ] storage migration ADR approved
- [ ] route-owner / rollback-owner runbook approved
- [ ] auth compatibility notes accepted as pre-write gate

### Gate D — parity evidence recorded

- [x] Python-vs-Rust parity harness ties results back to
  truth-source corpus
- [x] chat stream ordering passes
- [x] provider validation parity passes
- [x] AsyncJob transition parity passes
- [ ] rollback drill evidence recorded

## Missing artifacts in current repo

1. no separate deploy units for backend / worker /
   scheduler in production manifests

2. no executable route-owner manifest or control-plane
   switch artifact for Python vs Rust traffic ownership

3. only draft job/storage/runbook docs exist; there is no
   approved ADR set for write-owner handoff

4. no recorded rollback drill proving Rust can be removed
   from traffic without image rebuild

5. no approved route-owner manifest / switch artifact has
   been exercised in a live rollback drill yet

## Review conclusion

This repo is ready for continued design/verification work, and the parity corpus
foundation is now materially stronger than the earlier review snapshot implied.
It is still not ready for any Rust production-write ownership. The deploy split
gate should remain hard. Phase 1 / 1.1 parity work is code-quality clean, but
the remaining blockers are operational, not implementation-local.
