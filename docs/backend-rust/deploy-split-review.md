# Deploy split review and gate checklist

Date: 2026-03-25
Worker: worker-3
Scope: review/documentation lane for `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Verdict

The current plan is directionally correct and grounded in repo truth. The hard gate
of **deploy split before any Rust production-write ownership** is justified by the
current runtime-base-plus-per-unit-target topology: the repo is no longer a
single deployable image only, but broader owner expansion still lacks enough
rollback proof.

At the same time, `d918ec2` materially improved Phase 1 safety: the shared parity
corpus now exists under `backend/tests/contracts/**` and
`backend/tests/fixtures/rust_parity/**`, and the Rust workspace already consumes
that corpus in read-only / shadow-safe tests.

The repo has also moved beyond the earlier “single deployable `blackbox`
service” snapshot at the compose / entrypoint layer:

- `docker-compose.yml` now defines separate runtime services for
  `blackbox-api`, `blackbox-worker`, `blackbox-scheduler`,
  `blackbox-frontend`, `blackbox-gateway`, `blackbox-rust-api`,
  `blackbox-rust-memory-writeback-worker`,
  `blackbox-rust-memory-rebuild-worker`,
  `blackbox-rust-export-worker`, `blackbox-rust-backup-worker`, the
  one-shot `blackbox-rust-backup-cron-scheduler-once` runtime unit, the
  persistent `blackbox-rust-backup-cron-scheduler` runtime unit, and the
  one-shot moments/diary prep units
  `blackbox-rust-moments-diary-cron-scheduler-preview`,
  `blackbox-rust-moments-diary-cron-scheduler-enqueue-once`,
  `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe`, plus the gated
  persistent `blackbox-rust-moments-diary-cron-scheduler` and the candidate
  worker drill units `blackbox-rust-moments-diary-worker-claim-once` /
  `blackbox-rust-moments-diary-worker-dispose-once`
- `docker-entrypoint.sh` now exposes matching role-specific launch paths
- `nginx.conf` now carries env-driven upstream selection for the current narrow
  Rust candidate-write domains
- `Dockerfile`, `docker-compose.yml`, CI, and release workflow now define
  per-unit runtime targets and publication paths for API / worker / scheduler /
  frontend / gateway / Rust API / Rust memory-writeback worker /
  Rust memory-rebuild worker / Rust export worker / Rust backup worker /
  Rust backup-cron scheduler-once / persistent Rust backup-cron scheduler /
  moments-diary scheduler prep
- `docs/backend-rust/deploy-unit-restart-drill-20260331.md` proves that the
  pre-artifact-worker runtime services can be force-recreated with a `--no-deps`
  service-scoped compose action while the other runtime services and
  dependency services keep their container ids; it predates
  `blackbox-rust-export-worker`, `blackbox-rust-backup-worker`, the
  one-shot `blackbox-rust-backup-cron-scheduler-once` runtime unit, the
  persistent `blackbox-rust-backup-cron-scheduler` runtime unit, and the
  one-shot moments/diary prep units
  `blackbox-rust-moments-diary-cron-scheduler-preview`,
  `blackbox-rust-moments-diary-cron-scheduler-enqueue-once`,
  `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe`, the persistent
  scheduler unit, and the worker drill units, so both
  artifact worker lanes still need their own restart evidence while the
  one-shot lane stays outside the restart-drill shape
  and the drill script now has per-service image override + image-id capture
  support ready for a future published-tag rollback rehearsal, including
  baseline-vs-rollback image separation for the selected runtime units
  - follow-up truth: the repo now also has one **local distinct-image**
    rollback artifact for `blackbox-api`, `blackbox-rust-api`, and
    `blackbox-gateway`, but it still does **not** have a published-tag drill
    across two already-published release versions

The remaining blockers are now narrower: approved ADRs, broader public
route-owner expansion beyond the currently explicit internal candidate-write
lanes, and approver review of the first live shadow sample-set packet before
any live shadow enablement beyond the current reviewed evidence set.

## Current deploy topology evidence

### Runtime bundling

- `Dockerfile:24-111`
  - one shared `runtime-base` still contains Python backend, TaskIQ worker,
    TaskIQ scheduler, Next.js standalone output, nginx, and the Rust API binary
  - explicit runtime targets now exist for `api-runtime`, `worker-runtime`,
    `scheduler-runtime`, `frontend-runtime`, `gateway-runtime`,
    `rust-api-runtime`, `rust-memory-writeback-worker-runtime`,
    `rust-memory-rebuild-worker-runtime`,
    `rust-export-worker-runtime`, and
    `rust-backup-worker-runtime`
- `docker-entrypoint.sh:4-235`
  - one shell entrypoint still ships with the shared image, but it now exposes
    explicit role-specific launch paths for `api`, `worker`, `scheduler`,
    `frontend`, `gateway`, `rust-api`, `rust-memory-writeback-worker`,
    `rust-memory-rebuild-worker`, `rust-export-worker`,
    `rust-backup-worker`, and `all`
- `nginx.conf:5-280`
  - env-driven upstream selection now exists for `DEFAULT_API_UPSTREAM`,
    `TOKEN_USAGE_API_UPSTREAM`, `BACKUP_READ_API_UPSTREAM`, and
    `AUTH_API_UPSTREAM`; the gateway does not consume the private chat or
    memory-writeback candidate upstreams
  - the default public `/api/` upstream now defaults to Rust through
    `DEFAULT_API_UPSTREAM`; this is public ingress only and does not prove
    restore/import runtime closeout, storage/artifact handoff,
    runtime/scheduler handoff, approval/review closure, Phase 5 decommission,
    or Python retirement
  - public `/api/v1/auth/*` is routed via the more specific
    `location ^~ /api/v1/auth/` block to `AUTH_API_UPSTREAM` (defaults to the
    Rust API in `docker-entrypoint.sh`) with no mounted Python auth rollback
    target, while the backup public-read GET family (`/api/v1/data/backups`,
    `GET /api/v1/data/exports`, and `GET /api/v1/data/jobs/{job_id}`) routes
    via more specific backup-read locations to `BACKUP_READ_API_UPSTREAM`
  - public `/_internal/candidate-write/*` traffic is fixed to a 404 response;
    no exact proxy exception can bypass that prefix block
  - gateway fallback for auth now requires `AUTH_API_UPSTREAM` to point at a
    reviewed auth service; there is no mounted Python auth router fallback in
    `backend/app/main.py`
- Python candidate-write client consumes domain-scoped service upstreams for
  private chat/token-usage/memory-writeback calls and always authenticates with
  `BLACKBOX_INTERNAL_SERVICE_TOKEN`. Rust validates that credential before any
  candidate-write handler runs. Backup public-read shadow compare lookups remain
  separately steerable through `BACKUP_READ_API_UPSTREAM`.
- `docker-compose.yml:38-335`
  - compose now defines separate runtime services for API / worker /
    scheduler / frontend / gateway / Rust API / Rust memory-writeback worker /
    Rust memory-rebuild worker / Rust export worker / Rust backup worker
  - each runtime service now builds from its matching Docker target
    (`BLACKBOX_*_BUILD_TARGET`) and defaults to its own published image ref
    (`BLACKBOX_*_IMAGE`)
  - each runtime service now has its own healthcheck
  - storage is still shared across Python-owned runtime services, so deploy
    split does not by itself imply storage/artifact owner transfer
- `.github/workflows/ci.yml:67-92`
  - CI now builds every runtime target separately instead of verifying only the
    Dockerfile default target
- `.github/workflows/release.yml:12-88`
  - tag releases now publish per-unit runtime images (`blackbox-api`,
    `blackbox-worker`, `blackbox-scheduler`, `blackbox-frontend`,
    `blackbox-gateway`, `blackbox-rust-api`,
    `blackbox-rust-memory-writeback-worker`,
    `blackbox-rust-memory-rebuild-worker`, and
    `blackbox-rust-export-worker`, and `blackbox-rust-backup-worker`)
  - stop line: this is deploy-unit versioning infrastructure only, not evidence
    of broad route-owner transfer, storage/artifact handoff, or Python
    retirement
- `docs/backend-rust/deploy-unit-restart-drill-20260331.md`
  - one live repo-local drill now proves service-scoped `docker compose ...
    up -d --no-deps --force-recreate <service>` works for every pre-artifact-worker
    runtime unit in the split topology, and that `postgres` / `redis` remain
    untouched
  - stop line: that drill predates `blackbox-rust-export-worker` and
    `blackbox-rust-backup-worker`, so it does not yet prove no-deps restart
    coverage for every current runtime unit
  - the same drill also surfaced a real environment blocker first: `.env.dev`
    is host-oriented (`localhost` DB/Redis) and must be rewritten to
    compose-safe service hosts for multi-container proof; the drill captures
    that rewrite in a temporary `compose-effective.env` instead of mutating the
    user's local dev env file
  - the same script can now also write per-service `BLACKBOX_*_IMAGE`
    overrides into split baseline/rollback effective env files and record
    `before_image` / `after_image` plus image digests, so a future broader
    rollback proof can reuse the same drill path instead of introducing a
    separate orchestration tool
  - the same doc now records one **executed local distinct-image** auth-lane
    rollback artifact at
    `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260401T155925Z-auth-image-swap-v2/`,
    where `blackbox-api`, `blackbox-rust-api`, and `blackbox-gateway` each
    changed image digest and drove `summary.json.stop_line.image_tag_rollback_proof`
    to `true`
  - the repo now also has an executable published-release audit at
    `docs/backend-rust/published-release-image-audit-20260401.md` plus
    `.omx/artifacts/backend-rust-published-release-image-audit-20260411T071200Z/`,
    proving that recent GitHub release tags/workflows exist for the audited
    set, that the split-runtime publication shape applies to
    `blackbox-api`, `blackbox-rust-api`, and `blackbox-gateway`, and that the
    per-unit manifests are inspectable for the truthful published pair
    `v0.2.9` → `v0.2.11`
  - the repo now also has one executed local distinct-image auth-lane rollback
    artifact plus one recorded auth-lane published-image rollback artifact at
    `.omx/artifacts/backend-rust-deploy-unit-restart-drill-20260411T072518Z-published-full-trio/`,
    where `blackbox-api`, `blackbox-rust-api`, and `blackbox-gateway` each
    changed image digest and kept
    `summary.json.stop_line.image_tag_rollback_proof` truthful for the
    published pair only
  - broader stop line remains: this still falls short of a published-tag rollback
    rehearsal across two distinct released versions for broad public route families,
    and it is still not broad public cutover or Python shutdown proof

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
- [x] edge/router config denies the private candidate-write control plane while
  service-to-service clients retain explicit owner selection
- [x] shadow/mirror config exists for Rust read-only or shadow lanes
- [x] the private client upstream switch can remove Rust candidate lanes from
  service traffic without rebuilding the whole stack
- [x] health checks are per-unit, not single-container aggregate only
- [x] ownership artifact names storage/artifact owner explicitly
- [x] runtime units now have independent build targets and release tags
- [x] each pre-artifact-worker runtime unit has repo-backed `--no-deps --force-recreate`
  restart evidence without changing sibling runtime unit container ids
- [ ] `blackbox-rust-export-worker` no-deps restart evidence recorded
- [ ] `blackbox-rust-backup-worker` no-deps restart evidence recorded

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
- Stop line: Rust still hands the auto-fill/result-shaping follow-up subset
  back to Python `taskiq`, so this is not full Rust-only memory_writeback
  runtime proof.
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

1. broad public `/api/` ingress now defaults to Rust, but this remains public
   ingress only: restore/import runtime closeout, storage/artifact handoff,
   runtime/scheduler handoff, approval/review closure, and Python retirement
   still require separate evidence

2. approval-ready draft job/storage/runbook docs now exist, and auth
   compatibility notes are already accepted as a pre-write gate, but there is
   still no approved ADR/runbook set for write-owner handoff

3. no recorded rollback drill yet proving every remaining runtime/storage
   blocker can be recovered without image rebuild; current live evidence now covers
   both (a) service-scoped runtime-unit restarts across the split topology and
   (b) the current narrow chat_message_stream, memory_writeback, and
   token_usage_ledger candidate-write lanes, but still not broad public route
   families
   - more specifically, the repo now has the executed auth-lane published
     image-tag rollback artifact across `v0.2.9` and `v0.2.11`, but it still
     lacks broader route-family rollback evidence beyond the reviewed auth-lane
     trio
   - the new published-release audit closes the old release-shape blocker:
     release/tag evidence exists for `v0.2.9` and `v0.2.11`, the split-runtime
     publication shape applies, and the per-unit manifests are inspectable for
     the current auth-lane trio
   - artifact-worker publication now also has its own narrower released pair: `v0.2.12` / `v0.2.13` publish `blackbox-rust-export-worker` and `blackbox-rust-backup-worker`, the per-unit manifests are inspectable, and the recorded published-tag restart drill proves image-tag rollback across those artifact-worker services without upgrading this lane into storage/artifact handoff proof

4. the current draft narrow route-owner switch scaffold has now been exercised
   live (`route-owner-switch-live-exercise-20260328.md`), but there is still
   no **approved** route-owner manifest / switch artifact for broader
   production cutover; the remaining gap is approval status, not scaffold
   exercisability

5. `route-owner-approval-packet-20260328.md` now aggregates the current
   approval-ready drafts, accepted auth gate, and recorded drills into one
   reviewer-facing packet, but the sign-off boxes inside that packet remain
   open

6. `first-live-shadow-sample-set-packet-20260328.md` now exists as the first
   reviewer packet for shadow-safe sample-set review, but the approver review
   box in `shadow-mirror-policy.md` remains open

## Review conclusion

This repo is ready for continued design/verification work, and the parity corpus
foundation is now materially stronger than the earlier review snapshot implied.
The deploy split artifact set is also materially stronger than the older
single-service snapshot: compose, entrypoint, gateway upstreams, per-unit
healthchecks, Docker targets, per-unit release publication, and service-scoped
runtime restart evidence now exist for the current runtime roles.

It is still not ready for broad Rust production-write ownership.
<!-- markdownlint-disable-next-line MD013 -->
The recorded narrow chat_message_stream, memory_writeback, and token_usage_ledger drills improve rollback confidence for those candidate lanes only. The remaining blockers are still approval and expansion oriented: ADR approval, approved route-owner/runbook status, approver review of the first live shadow sample-set packet, and explicit route-owner expansion beyond the currently narrow candidate-write internal lanes.


## G068 moments/diary scheduler deploy-unit prep addendum

The deploy split now exposes three independently buildable one-shot Rust runtime
units for moments/diary cron scheduler prep:

- `blackbox-rust-moments-diary-cron-scheduler-preview` /
  `rust-moments-diary-cron-scheduler-preview-runtime`
- `blackbox-rust-moments-diary-cron-scheduler-enqueue-once` /
  `rust-moments-diary-cron-scheduler-enqueue-once-runtime`
- `blackbox-rust-moments-diary-cron-scheduler-duplicate-probe` /
  `rust-moments-diary-cron-scheduler-duplicate-probe-runtime`

Each unit routes through a dedicated entrypoint case and local `make dev-rust-*`
one-shot target. The compose services set `PYTHON_MOMENTS_CRON_ENABLED=false`
and `PYTHON_DIARY_CRON_ENABLED=false` only inside the one-shot container; the
enqueue and duplicate-probe units also set their explicit Rust gates. This is
deployable prep evidence only: it is not live scheduler handoff, not old-emitter
shutdown, not no-dual-scheduler production proof, not storage/artifact handoff,
not Phase 5 decommission, and not Python retirement.
## G070 moments/diary worker drill deploy-unit addendum

G070 adds independently buildable/deployable candidate worker drill runtime
units for the existing Rust moments/diary claim/dispose roles:

- `blackbox-rust-moments-diary-worker-claim-once` /
  `rust-moments-diary-worker-claim-once-runtime`
- `blackbox-rust-moments-diary-worker-dispose-once` /
  `rust-moments-diary-worker-dispose-once-runtime`

These units are candidate drill evidence only. Their compose and entrypoint
paths set `PYTHON_MOMENTS_WORKER_ENABLED=false`,
`PYTHON_DIARY_WORKER_ENABLED=false`, and the corresponding explicit
`RUST_MOMENTS_DIARY_WORKER_*_ENABLED=true` gate inside the one-shot container.
They expose the Rust claim-cycle and deterministic execution-unavailable
disposition drills through Docker/compose/entrypoint/Make/CI/release surfaces,
but they do **not** prove worker execution handoff, LLM generation,
`AIMoment`/`AIMomentInteraction`/`AIDiaryEntry` write ownership, Python worker
shutdown proof, no-dual-consumer production proof, scheduler/runtime handoff,
storage/artifact handoff, Phase 5 decommission, or Python retirement.

## G071 moments/diary worker execution-foundation addendum

G071 adds the gated persistent Rust moments/diary worker
execution-foundation runtime unit:

- `blackbox-rust-moments-diary-worker` /
  `rust-moments-diary-worker-runtime`

This lane is default-off deployable foundation evidence. Compose,
entrypoint, Make, CI, and release now expose a persistent
`moments-diary-worker` role that requires candidate_write mode,
`PYTHON_MOMENTS_WORKER_ENABLED=false`,
`PYTHON_DIARY_WORKER_ENABLED=false`, and explicit
`RUST_MOMENTS_DIARY_WORKER_ENABLED=true` before it loops. The Rust worker can
requeue expired processing payloads, claim/classify moments publish,
moments AI-reply, and diary generation envelopes, and record deterministic
`execution-foundation-unavailable` retry/dead-letter disposition.

Stop line: this is not a success-ack worker handoff, not LLM generation, not
`AIMoment`/`AIMomentInteraction`/`AIDiaryEntry` DB write ownership, not Python
worker shutdown proof, not no-dual-consumer production proof, not
scheduler/runtime handoff, not storage/artifact handoff, not broad `/api`
cutover, not Phase 5 decommission, and not Python retirement.
