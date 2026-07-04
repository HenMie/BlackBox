# Control-plane and rollback runbook template

Date: 2026-03-25
Worker: worker-3
Status: approval-ready draft grounded in current Python topology

## Purpose

Define the operational artifacts required before Rust can own any production
write path.

## Status boundary

This runbook is an approval-ready draft for the current narrow candidate-write
domains only. It does **not** by itself approve broad public `/api/` cutover,
storage/artifact ownership transfer, or Phase 5 Python retirement.

## Current-state blockers

- `nginx.conf:201-223` still sends the public `/api/` surface to the Python
  upstream by default, even though narrow candidate-write internals now have
  explicit Rust-selectable upstreams
- `docker-entrypoint.sh:4-197` still ships as one shared entrypoint script and
  one shared image, even though it now exposes role-specific launch paths
- `docker-compose.yml:38-238` now exposes separate runtime services, but those
  services still share one built image, and the recorded rollback coverage
  still stops at the narrow chat_message_stream, memory_writeback, and
  token_usage_ledger candidate lanes

## Required control-plane artifacts

### 1. Route-owner manifest

Must declare, per route/domain:

- current owner: Python or Rust
- traffic mode: production / shadow / replay-only / disabled
- write owner: Python or Rust
- rollback owner
- approver / operator

Suggested first columns:

- route prefix
- domain name
- traffic owner
- DB write owner
- job emitter owner
- scheduler owner
- storage/artifact owner
- rollback target
- evidence link

Current repo status:

- `docs/backend-rust/route-owner-manifest-v0.md` exists and freezes the owner
  chain for both Phase 3 candidate domains and explicitly Python-owned domains
- the remaining gap is rehearsal/execution evidence, not the absence of a
  manifest artifact
- `docs/backend-rust/route-owner-switch-dry-run-template.md` now exists as a
  generated operator-facing switch scaffold for the approved narrow candidate
  domains; it is a readiness artifact, not an approved broader cutover

### 2. Shadow/mirror policy

Must define:

- which requests can be mirrored safely
- what request/response metadata is captured
- where parity verdicts are recorded
- which payload classes are excluded for privacy or operational reasons

Current repo status:

- `docs/backend-rust/shadow-mirror-policy.md` exists
- gateway upstream env vars now provide a narrow executable switch surface for
  current internal candidate-write lanes

### 3. Old-emitter shutdown checklist

Before Rust becomes write owner for any domain:

- disable Python producer path
- confirm no new Python enqueues for that domain
- confirm no duplicate cron producer remains enabled
- record proof command/log link

### 4. Rollback checklist

Rollback must be executable without rebuilding the whole app image.

Required steps:

1. flip route owner from Rust back to Python
2. disable Rust write owner for that domain
3. verify old Python producer/emitter is the only active writer
4. verify scheduler uniqueness for any cron-owned domain
5. verify storage/artifact cleanup authority is singular
6. record rollback timestamp, operator, and evidence

Current repo status:

- service-level split and upstream env switches now make a drill plausible for
  the current narrow candidate-write lanes
- `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md` now
  records one live gateway-only rollback/restore drill for the narrow
  chat_message_stream candidate lane, with real operator names, timestamps,
  no-deps gateway rollback/restore, and message persistence proof
- `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` now records
  one live gateway-only rollback drill for the narrow memory_writeback
  candidate lane, with real operator names, timestamps, no-deps gateway
  flip/rollback, probe parity, and queue-emitter proof
- `docs/backend-rust/token-usage-rollback-drill-20260328.md` now records one
  live gateway-only rollback/restore drill for the narrow token_usage_ledger
  candidate lane, with real operator names, timestamps, no-deps gateway
  rollback/restore, and Python/Rust ledger-write proof
- `docs/backend-rust/route-owner-switch-live-exercise-20260328.md` now
  records that the current draft narrow candidate-write switch scaffold has
  been exercised live across all three reviewed candidate domains
- the remaining gap is approved route-owner / rollback-owner artifact status
  and broader domain/public-route rollback coverage, not the absence of any
  recorded drill evidence
- `docs/backend-rust/rollback-drill-dry-run-template.md` now exists as a
  generated evidence-bundle scaffold for the approved narrow candidate domains;
  it is a readiness artifact, not an executed drill record

## Auth: public `/api/v1/auth` retired Python rollback target

When the gateway routes `/api/v1/auth/*` via `AUTH_API_UPSTREAM` (see
`nginx.conf` `location ^~ /api/v1/auth/` and `docker-entrypoint.sh`), auth is a
Rust-owned route-family. The Python auth router is no longer mounted in
`backend/app/main.py`, so `backend/app/routers/auth.py` is no longer a Python
auth rollback target and is no longer a Python auth rollback target.

1. Keep `AUTH_API_UPSTREAM` pointed at the Rust API or another explicitly
   reviewed auth service. Do **not** treat the broader `DEFAULT_API_UPSTREAM` as
   an auth fallback.
2. If emergency auth rollback is required, first restore a reviewed Python auth
   route target in code or configure a separate approved auth service, then
   recreate only the gateway service, for example:
   `docker compose up -d --no-deps --force-recreate blackbox-gateway`.
3. Verify the narrow auth route-family with the same operator bundle documented
   in `docs/backend-rust/public-auth-gateway-verification.md`:
   - `GET /api/v1/auth/register-status`
   - `POST /api/v1/auth/register` (if public registration is enabled)
   - `POST /api/v1/auth/login`
   - `POST /api/v1/auth/refresh`
   - `GET /api/v1/auth/me`
   - `PATCH /api/v1/auth/me`
4. For the rollback/fallback record, capture operator, timestamp, previous/new
   `AUTH_API_UPSTREAM` values, and the status/outcome for each endpoint above.
   Explicitly confirm `DEFAULT_API_UPSTREAM` stayed unchanged and that the
   Python auth router is no longer mounted and no longer a Python auth rollback
   target.
5. This auth fallback is route-family-specific; the broader `/api/` default
   remains on `DEFAULT_API_UPSTREAM`, which is Rust-default current truth. The
   auth fallback exercise is not non-auth Python router retirement,
   storage/artifact handoff, runtime/scheduler handoff, approval/review closure,
   Phase 5 proof, or Python retirement.

For a fuller manual checklist (register → login → refresh → `/me`), see
`docs/backend-rust/public-auth-gateway-verification.md`.

## Backup public-read GET family gateway rollback

When the gateway routes the narrow backup public-read/download/status GET
family via `BACKUP_READ_API_UPSTREAM` (see `nginx.conf` exact/regex backup
public-read locations and `docker-entrypoint.sh`), current Python FastAPI has
no mounted `/api/v1/data` public ingress rollback target. Operators can retarget
these GET routes **without rebuilding images** only after restoring a reviewed
Python route mount or approving another data-ingress service:

1. Restore a reviewed Python `/api/v1/data` route mount or configure an
   approved data-ingress service for this narrow GET family.
2. Set `BACKUP_READ_API_UPSTREAM` to that reviewed target. Do not assume the
   current Python API already exposes public `/api/v1/data` ingress.
3. Recreate only the gateway service, for example:
   `docker compose up -d --no-deps --force-recreate blackbox-gateway`
4. Verify with an authenticated user through the gateway:
   - `GET /api/v1/data/backups` returns `200`
   - `GET /api/v1/data/exports` returns `200`
   - `GET /api/v1/data/jobs/{random-missing-uuid}` returns `404`
     `Async Job not found`
   - optional: if export history already contains a `job_id`, spot-check one
     known `GET /api/v1/data/jobs/{job_id}` response returns `200`
5. Record operator, timestamp, previous/new `BACKUP_READ_API_UPSTREAM` values,
   the reviewed target used, and confirm `DEFAULT_API_UPSTREAM` stayed
   unchanged in the change ticket. This rollback is route-family-specific;
   POST backup/export/restore/import ownership outside exact Rust public
   ingress rows, restore/import runtime closeout, scheduler/runtime, and
   storage/artifact ownership remain separate nonclaims, so the exercise is not
   broad public `/api` cutover, write ownership handoff, or Phase 5 proof.

For a fuller manual checklist, see
`docs/backend-rust/public-backup-read-gateway-verification.md`.

## Restore trigger gateway rollback

When the gateway routes the exact restore trigger via `RUST_API_UPSTREAM`,
operators can roll just that trigger back to the Python API by pointing the
exact `/api/v1/data/restore` route at the same Python upstream used for
`DEFAULT_API_UPSTREAM` and recreating only the gateway. Keep `POST /import`,
restore worker/runtime closeout, archive/import execution, upload extraction,
and storage/artifact ownership framed as Python-owned throughout this rollback.

1. Set the exact restore-trigger upstream to the Python API target used by the
   broader `/api/` default. In current compose shape this means overriding the
   exact route to the Python API value rather than changing
   `DEFAULT_API_UPSTREAM` globally.
2. Recreate only the gateway service, for example:
   `docker compose up -d --no-deps --force-recreate blackbox-gateway`
3. Verify with an authenticated user through the gateway:
   - `POST /api/v1/data/restore` for a known backup archive still returns
     the public pending restore-start contract or an expected public error
     such as `404 Backup not found` for a missing archive.
   - `POST /api/v1/data/import` remains on Python.
   - `GET /api/v1/data/jobs/{job_id}` remains observable through the
     backup public-read family.
4. Record operator, timestamp, previous/new exact restore-trigger upstream
   values, and confirm `DEFAULT_API_UPSTREAM` stayed unchanged in the change
   ticket. This rollback is route-specific; it is not restore execution
   handoff, import/status closeout handoff, storage/artifact ownership handoff,
   broad public `/api` cutover, or Phase 5 proof.
   Explicit nonclaim: this is not storage/artifact ownership handoff and does
   not prove rollback-after-Rust-effects evidence.

## Minimum evidence bundle for each cutover

- route-owner manifest revision
- parity summary linked to truth-source corpus
- emitter shutdown proof
- healthcheck results for API / worker / scheduler
- rollback dry-run or live rollback proof

## Stop-ship conditions

Do not cut over if any of the following is true:

- route owner is ambiguous
- Python and Rust can both enqueue the same production job type
- scheduler uniqueness is unproven
- storage cleanup owner is ambiguous
- rollback requires image rebuild or multi-service manual surgery
