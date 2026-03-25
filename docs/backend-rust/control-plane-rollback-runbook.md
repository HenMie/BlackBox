# Control-plane and rollback runbook template

Date: 2026-03-25
Worker: worker-3
Status: draft runbook scaffold grounded in current Python topology

## Purpose

Define the operational artifacts required before Rust can own any production
write path.

## Current-state blockers

- `nginx.conf:17-56` currently exposes a single Python `/api/` upstream only
- `docker-entrypoint.sh:6-47` binds API, worker, scheduler, frontend, and nginx
  into one process lifecycle
- `docker-compose.yml:42-66` exposes a single deployable `blackbox` unit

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

### 2. Shadow/mirror policy
Must define:
- which requests can be mirrored safely
- what request/response metadata is captured
- where parity verdicts are recorded
- which payload classes are excluded for privacy or operational reasons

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
