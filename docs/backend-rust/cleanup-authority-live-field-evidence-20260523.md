# Cleanup-authority live field evidence — 2026-05-23 Rust storage remount refresh

Status: recorded live field evidence for Rust storage-visible services only;
not cleanup-handoff proof
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records a live `blackbox-rust-drill` refresh that re-created the
Rust api and worker services from the current `docker-compose.yml` shape and
verified that the Rust runtime now mounts the shared storage root.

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
- services recreated:
  - `blackbox-rust-api`
  - `blackbox-rust-memory-writeback-worker`
  - `blackbox-rust-memory-rebuild-worker`
  - `blackbox-rust-backup-worker`
  - `blackbox-rust-export-worker`
  - `blackbox-rust-maintenance-worker`
- temporary env file: `/tmp/blackbox-rust-drill.env`
  - derived from `.env.dev`
  - `DATABASE_URL` overridden to `postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox`
  - `REDIS_URL` overridden to `redis://redis:6379/0`
  - `ENCRYPTION_KEY` set from the repo-local dev dummy value
  - `STORAGE_PATH` set to `/app/backend/storage`

## Observed results

After the recreate:

- `blackbox-rust-drill-blackbox-rust-api-1` is `running` and `healthy`
- `blackbox-rust-drill-blackbox-rust-backup-worker-1` is `running` and
  `healthy`
- `blackbox-rust-drill-blackbox-rust-export-worker-1` is `running` and
  `healthy`
- `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1` is `running`
  and `healthy`
- `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` is `running`
  and `healthy`
- `blackbox-rust-drill-blackbox-rust-maintenance-worker-1` is `running` and
  `healthy`

Live `docker inspect` now shows the Rust services binding the shared storage
path:

- `/app/backend/storage <- /Users/chouann/Documents/code/BlackBox/storage`

That closes the earlier live-stack mismatch where the current Rust services
were reported without the mount. This refresh is still operational context
only; it does not convert into cleanup-handoff, owner-transfer, or rollback
proof.

## Verdict

Pass for present-state Rust storage mount evidence only.

This recorded field evidence proves:

1. the live Rust api / backup / export / memory worker / maintenance worker
   runtime can be recreated with the shared storage root mounted
2. the Rust runtime now exposes `/app/backend/storage` in the live
   `blackbox-rust-drill` stack

This recorded field evidence does **not** prove:

- cleanup-handoff / old-cleaner-disablement proof completion
- any Rust cleanup path
- storage/artifact ownership handoff
- rollback discoverability after a real handoff
- external approver sign-off
- broad public `/api` cutover
- Phase 5 decommission
- Python retirement
