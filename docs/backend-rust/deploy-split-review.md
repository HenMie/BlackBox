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
that corpus in read-only / shadow-safe tests.

The repo has also moved beyond the earlier “single deployable `blackbox`
service” snapshot at the compose / entrypoint layer:

- `docker-compose.yml` now defines separate runtime services for
  `blackbox-api`, `blackbox-worker`, `blackbox-scheduler`,
  `blackbox-frontend`, `blackbox-gateway`, `blackbox-rust-api`, and
  `blackbox-rust-memory-writeback-worker`
- `docker-entrypoint.sh` now exposes matching role-specific launch paths
- `nginx.conf` now carries env-driven upstream selection for the current narrow
  Rust candidate-write domains

The remaining blockers are now narrower: approved ADRs, broader public
route-owner expansion beyond the currently explicit internal candidate-write
lanes, and approver review of the first live shadow sample-set packet before
any live shadow enablement beyond the current reviewed evidence set.

## Current deploy topology evidence

### Runtime bundling

- `Dockerfile:24-65`
  - one runtime image contains Python backend, TaskIQ worker, TaskIQ scheduler,
    Next.js standalone output, and nginx
- `docker-entrypoint.sh:4-197`
  - one shell entrypoint still ships with the shared image, but it now exposes
    explicit role-specific launch paths for `api`, `worker`, `scheduler`,
    `frontend`, `gateway`, `rust-api`, `rust-memory-writeback-worker`, and
    `all`
- `nginx.conf:5-225`
  - env-driven upstream selection now exists for `DEFAULT_API_UPSTREAM`,
    `CHAT_API_UPSTREAM`, `TOKEN_USAGE_API_UPSTREAM`, and
    `MEMORY_WRITEBACK_API_UPSTREAM`
  - the default public `/api/` upstream still points to Python, while the
    current narrow candidate-write internals can be routed independently
- Python candidate-write client now consumes the same domain-scoped switch
  envs for chat/token-usage/memory-writeback candidate lanes, while backup
  public-read shadow compare lookups can now be steered separately through
  `BACKUP_READ_API_UPSTREAM`; the current route-owner switch surface for the
  approved narrow candidate lanes is therefore executable end-to-end instead of
  being a gateway-only scaffold
- `docker-compose.yml:38-238`
  - compose now defines separate runtime services for API / worker /
    scheduler / frontend / gateway / Rust API / Rust memory-writeback worker
  - each runtime service now has its own healthcheck
  - storage is still shared across Python-owned runtime services, so deploy
    split does not by itself imply storage/artifact owner transfer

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

- [x] API runtime can be deployed independently from
  worker/scheduler
- [x] worker runtime can be deployed independently from API/frontend
- [x] scheduler runtime can be deployed independently from API/worker
- [x] edge/router config supports explicit route owner
  selection for the current Python vs Rust candidate-write lanes
- [x] shadow/mirror config exists for Rust read-only or shadow lanes
- [x] rollback switch can remove Rust candidate lanes from traffic
  without rebuilding the whole stack
- [x] health checks are per-unit, not single-container aggregate only
- [x] ownership artifact names storage/artifact owner explicitly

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
- [x] auth compatibility notes accepted as pre-write gate

### Gate D — parity evidence recorded

- [x] Python-vs-Rust parity harness ties results back to
  truth-source corpus
- [x] chat stream ordering passes
- [x] provider validation parity passes
- [x] AsyncJob transition parity passes
- [x] narrow chat_message_stream rollback drill evidence recorded
- [x] narrow memory_writeback rollback drill evidence recorded
- [x] narrow token_usage_ledger rollback drill evidence recorded

## Recorded narrow rollback drill evidence

- `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md` records
  one live gateway-only rollback/restore drill for the narrow
  `chat_message_stream` candidate-write lane.
- `CHAT_API_UPSTREAM` was flipped between `blackbox-api:8000` and
  `blackbox-rust-api:8080` with `docker compose ... up -d --no-deps
  blackbox-gateway`, so only the gateway container id changed during the
  recorded rollback and restore.
- Both the Python rollback target and the Rust baseline/restore target served
  the same narrow write-producing internals for `message-start`,
  `message-content`, and `chat-finalize`, with real `messages` updates and
  final token ledger writes.
- Stop line: this drill does not prove public `/api/v1/conversations`
  ownership transfer, full SSE event-ordering parity, approved route-owner
  artifact status, or Phase 5 readiness.
- `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` records one
  live gateway-only rollback drill for the narrow `memory_writeback`
  candidate-write lane.
- `MEMORY_WRITEBACK_API_UPSTREAM` was flipped between `blackbox-api:8000` and
  `blackbox-rust-api:8080` with `docker compose ... up -d --no-deps
  blackbox-gateway`, so only the gateway container id changed during the
  recorded flip and rollback.
- The Python baseline, Rust flip, and Python rollback all returned the same
  narrow probe surface for `store`, `progress`, `embed`, `execute`, and
  `compress`.
- Enqueue proof changed from Python `LPUSH taskiq` /
  `app.services.rag.writeback:memory_writeback_task` to Rust
  `LPUSH rust-memory-writeback` / `rust.memory_writeback.execute`.
- Stop line: Rust still hands finalize follow-up back to Python `taskiq`, so
  this is not full Rust-only memory_writeback runtime proof.
- `docs/backend-rust/token-usage-rollback-drill-20260328.md` records one live
  gateway-only rollback/restore drill for the narrow `token_usage_ledger`
  candidate-write lane.
- `TOKEN_USAGE_API_UPSTREAM` was flipped between `blackbox-api:8000` and
  `blackbox-rust-api:8080` with `docker compose ... up -d --no-deps
  blackbox-gateway`, so only the gateway container id changed during the
  recorded rollback and restore.
- Both the Python rollback target and the Rust baseline/restore target wrote
  real `token_usage_ledger` rows for the recorded drill models, so this is a
  real narrow ledger-write rehearsal rather than a 422-only surface check.
- Stop line: this drill does not prove public `/api/v1/usage/tokens`
  ownership transfer, broader chat ownership transfer, approved route-owner
  artifact status, or Phase 5 readiness.

## Missing artifacts in current repo

1. the split runtime still shares one built image, so deploy separation exists
   at the service/role layer but not yet as independently versioned images

2. the current route-owner switch artifact is still narrow: public `/api/`
   traffic remains Python-owned, while only the reviewed internal
   candidate-write lanes are explicitly switchable today

3. approval-ready draft job/storage/runbook docs now exist, and auth
   compatibility notes are already accepted as a pre-write gate, but there is
   still no approved ADR/runbook set for write-owner handoff

4. no recorded rollback drill yet proving broad Rust/public traffic can be
   removed from traffic without image rebuild; current live evidence covers
   only the current narrow chat_message_stream, memory_writeback, and
   token_usage_ledger candidate-write lanes

5. the current draft narrow route-owner switch scaffold has now been exercised
   live (`route-owner-switch-live-exercise-20260328.md`), but there is still
   no **approved** route-owner manifest / switch artifact for broader
   production cutover; the remaining gap is approval status, not scaffold
   exercisability

6. `route-owner-approval-packet-20260328.md` now aggregates the current
   approval-ready drafts, accepted auth gate, and recorded drills into one
   reviewer-facing packet, but the sign-off boxes inside that packet remain
   open

7. `first-live-shadow-sample-set-packet-20260328.md` now exists as the first
   reviewer packet for shadow-safe sample-set review, but the approver review
   box in `shadow-mirror-policy.md` remains open

## Review conclusion

This repo is ready for continued design/verification work, and the parity corpus
foundation is now materially stronger than the earlier review snapshot implied.
The deploy split artifact set is also materially stronger than the older
single-service snapshot: compose, entrypoint, gateway upstreams, and per-unit
healthchecks now exist for the current runtime roles.

It is still not ready for broad Rust production-write ownership. The recorded narrow chat_message_stream, memory_writeback, and token_usage_ledger drills improve rollback confidence for those candidate lanes only. The remaining blockers are still approval and expansion oriented: ADR approval, approved route-owner/runbook status, approver review of the first live shadow sample-set packet, and explicit route-owner expansion beyond the currently narrow candidate-write internal lanes.
