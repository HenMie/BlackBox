# Cleanup-authority live field evidence — 2026-05-23 Rust storage remount refresh

Status: recorded live field evidence for shared Python/Rust storage mount
visibility only; not cleanup-handoff proof
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records a live `blackbox-rust-drill` refresh that re-created the
tmp stack from the generated drill override and verified that Python
storage-visible services, candidate Rust cleanup-owner services, Rust public
artifact-serving, and Rust export/backup artifact workers all mount the same
shared storage root.

It does **not** approve or prove:

- cleanup-handoff / old-cleaner-disablement proof completion
- any Rust cleanup path
- storage/artifact ownership handoff
- rollback discoverability after a real handoff
- external approver sign-off
- Phase 5 decommission
- Python retirement

## Live refresh environment

- compose project: `blackbox-rust-drill`
- services recreated / verified:
  - `blackbox-api`
  - `blackbox-worker`
  - `blackbox-scheduler`
  - `blackbox-rust-api`
  - `blackbox-rust-memory-writeback-worker`
  - `blackbox-rust-memory-rebuild-worker`
  - `blackbox-rust-backup-worker`
  - `blackbox-rust-export-worker`
- live inspect summary:
  `.omx/artifacts/backend-rust-tmp-drill-refresh/summary.json`
- cleanup evidence summary:
  `.omx/artifacts/backend-rust-cleanup-authority-live-field-evidence-refresh/summary.json`
- temporary env file: `/tmp/blackbox-rust-drill.env`
  - derived from `.env.dev`
  - `DATABASE_URL` overridden to `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox`
  - `REDIS_URL` overridden to `redis://redis:6379/0`
  - `ENCRYPTION_KEY` set from the repo-local dev dummy value
  - `STORAGE_PATH` set to `/app/backend/storage`

## Observed results

After the recreate:

- `blackbox-rust-drill-blackbox-api-1` is `running` and `healthy`
- `blackbox-rust-drill-blackbox-worker-1` is `running` and `healthy`
- `blackbox-rust-drill-blackbox-scheduler-1` is `running` and `healthy`
- `blackbox-rust-drill-blackbox-rust-api-1` is `running` and `healthy`
- `blackbox-rust-drill-blackbox-rust-backup-worker-1` is `running` and
  `healthy`
- `blackbox-rust-drill-blackbox-rust-export-worker-1` is `running` and
  `healthy`
- `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1` is `running`
  and `healthy`
- `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` is `running`
  and `healthy`

Live `docker inspect` now shows every expected Python/Rust storage-visible
service binding the same shared storage path:

- `/app/backend/storage <- /tmp/blackbox-rust-drill/storage`

That closes the earlier live-stack mismatch where the Rust services were
reported without the mount or with a different host source. This refresh is
still operational context / mount evidence only; it does not convert into
cleanup-handoff, artifact-write proof, Python stop-writing proof, owner-transfer,
or rollback proof.

## Verdict

Pass for present-state Rust storage mount evidence only.

This recorded field evidence proves:

1. the live Python api / worker / scheduler plus Rust api / backup / export /
   memory worker runtime can be recreated with one shared storage root mounted
2. the expected Python/Rust storage-visible services all expose
   `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in the live
   `blackbox-rust-drill` stack

This recorded field evidence does **not** prove:

- cleanup-handoff / old-cleaner-disablement proof completion
- any Rust cleanup path
- artifact writes by a shipped Rust worker
- Python stop-writing
- storage/artifact ownership handoff
- rollback discoverability after a real handoff
- external approver sign-off
- broad public `/api` cutover
- Phase 5 decommission
- Python retirement
