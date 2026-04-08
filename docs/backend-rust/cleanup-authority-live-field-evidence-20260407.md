# Cleanup-authority live field evidence — 2026-04-07

Status: recorded live field evidence for Python-owned cleanup authority only
Date: 2026-04-07
Operator: `codex`
Observer: `codex`
Artifact bundle:
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407/`
Fresh same-stack refresh:
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`
Later same-stack repair follow-up:
`.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`

## Scope and hard stop line

This artifact records only the current Python worker-backed cleanup execution
against mounted storage. It exists to prove that cleanup authority still lives
on the Python side today.

The recorded probe is specific to the current `blackbox-rust-drill` tmp compose
stack rather than a generic claim about every compose shape.

It does **not** approve or prove:

- cleanup-handoff / old-cleaner-disablement proof completion
- any Rust cleanup path
- storage/artifact ownership handoff
- external approver sign-off
- Phase 5 decommission
- Python retirement

## Live probe environment

- worker container: `blackbox-rust-drill-blackbox-worker-1`
- compose project: `blackbox-rust-drill`
- compose override file (from container metadata): `/tmp/blackbox-rust-drill.override.yml`
- compose env file (from container metadata): `/tmp/blackbox-rust-drill.env`
- runtime role: `worker`
- image: `0d430f72106d`
- host storage mount source: `/tmp/blackbox-rust-drill/storage`
- storage path inside the container: `/app/backend/storage`
- probe user id: `00000000-0000-0000-0000-00000000cea7`

## Probe procedure

1. exec into the running worker container and import both
   `app.services.backup.cleanup_old_backups` /
   `app.services.backup.cleanup_old_exports` plus their
   `app.services.backup_catalog` definitions
2. seed 10 backup tarballs and 12 export tarballs under the mounted storage
   roots for the probe user
3. run `cleanup_old_backups(..., keep=7)` and `cleanup_old_exports(..., keep=10)`
   inside the live worker container
4. capture before/after filenames, deleted counts, alias equality, module paths,
   and then remove the probe directories

## Observed results

The live probe recorded that current Python worker-backed cleanup execution against mounted storage still resolves through `app.services.backup_catalog`. The live worker deleted 3 old backup archives and 2 old export archives while keeping the retained newest files only.

- `cleanup_old_backups` still resolves through `app.services.backup_catalog.cleanup_old_backups` → `true`
- `cleanup_old_exports` still resolves through `app.services.backup_catalog.cleanup_old_exports` → `true`
- both exported aliases reported `__module__ == "app.services.backup_catalog"`
- backups went from 10 probe archives down to the retained 7 newest archives,
  so the live worker deleted 3 old backup archives
- exports went from 12 probe archives down to the retained 10 newest archives,
  so the live worker deleted 2 old export archives

The original artifact bundle under
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407/` also captured
a degraded sibling snapshot for the same current `blackbox-rust-drill` tmp
compose stack:

- `blackbox-rust-drill-postgres-1` was still restarting, and its bind mount
  `/tmp/blackbox-rust-drill/postgres` had no `PG_VERSION` file while still
  containing leftover entries such as `base`, `global`, and `pg_wal`
- the postgres log tail still reported
  `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`
- `blackbox-rust-drill-blackbox-api-1` was still restarting
- the API log tail still included
  `socket.gaierror: [Errno -2] Name or service not known`

So this worker-backed cleanup probe is present-state cleanup authority evidence
only. It does **not** prove cleanup-handoff readiness, and does **not** prove
any storage/runtime migration closeout.

A later same-stack repair attempt is now also recorded under
`.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`.
That follow-up re-materialized `/tmp/blackbox-rust-drill.env` and
`/tmp/blackbox-rust-drill.override.yml`; the helper summary still keeps
`postgres_bootstrap_recovery`, `same_stack_api_recovery`,
`cleanup_handoff_proof`, `storage_artifact_handoff`, `phase5_decommission`,
and `python_retirement` false because the repo-side helper itself remains
setup/materialization only.

The same repair log then recorded:

- `blackbox-rust-drill-postgres-1` and
  `blackbox-rust-drill-blackbox-api-1` restarting before the repair attempt
- repeated postgres
  `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`
- `Running database migrations...` during the later `blackbox-api` boot
- `/health` returning `200 OK`
- the final repair-attempt `docker ps` snapshot with
  `blackbox-rust-drill-postgres-1` and
  `blackbox-rust-drill-blackbox-api-1` both healthy

So the repo now has same-stack repaired live boot/repair evidence for this tmp
compose stack in addition to the earlier degraded-at-probe cleanup trace.

A fresh same-stack refresh is now also recorded under
`.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`.
That refresh reran the same live cleanup probe while the current tmp stack had
both sibling services healthy at probe time:

- `blackbox-rust-drill-postgres-1` was `running` with docker inspect health
  `healthy`
- its bind mount source `/tmp/blackbox-rust-drill/postgres` now included
  `PG_VERSION`
- the current postgres log tail still retained the historical
  `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`
- `blackbox-rust-drill-blackbox-api-1` was `running` with docker inspect health
  `healthy`
- the current API log tail no longer included
  `socket.gaierror: [Errno -2] Name or service not known`
- the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`,
  `blackbox-rust-drill-blackbox-worker-1`, and
  `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted
  `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`
- the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`,
  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and
  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no
  `/app/backend/storage` bind mount in `docker inspect`
- the refresh stop line still kept `same_stack_broad_health_proof`,
  `cleanup_handoff_proof_completion`,
  `old_cleaner_disablement_proof_completion`, `rust_cleanup_owner_transfer`,
  `storage_artifact_handoff`, `phase5_decommission`, and
  `python_retirement` false

So the repo now has three same-stack contexts for this tmp compose stack: the
original degraded sibling snapshot, the later repaired boot/repair trace, and
the fresh healthy-at-probe refresh. Even with that fresher operational
context, the cleanup probe remains present-state Python-owned cleanup evidence
only; the same stack still exposes `/app/backend/storage` to Python runtime
services while the current Rust services remain without that bind mount. It
still does **not** convert into cleaner-handoff, owner-transfer, or Phase 5
proof.

A later mainline refresh summary now also lives under
`.omx/artifacts/cleanup-live-field-evidence-20260408-mainline/summary.json`.
That summary keeps
`rollback_support_assessment.truthful_same_stack_cleanup_rollback_supported = false`.
It does **not** prove cleanup rollback support for this same stack because:

- Python services keep the `/app/backend/storage` bind mount
- Rust services in the same stack still lack that mount
- this runner still proves present-state cleanup execution only, not
  cleanup-handoff and not a rollback-capable control plane

Ready-now next steps stay narrow:

- use this runner only to refresh present-state Python cleanup authority
  evidence for the current `blackbox-rust-drill` stack
- do not present the current `blackbox-rust-drill` stack as cleanup
  rollback-capable until a Rust cleanup runtime in the same stack has a
  verified `/app/backend/storage` path plus an explicit cleanup-owner switch
- when those prerequisites exist, record a dedicated cleanup-handoff rollback
  drill artifact instead of reusing this present-state cleanup probe as
  rollback proof

The retained backup filenames were:

- `2026-04-04.tar.gz`
- `2026-04-05.tar.gz`
- `2026-04-06.tar.gz`
- `2026-04-07.tar.gz`
- `2026-04-08.tar.gz`
- `2026-04-09.tar.gz`
- `2026-04-10.tar.gz`

The retained export filenames were:

- `2.tar.gz`
- `3.tar.gz`
- `4.tar.gz`
- `5.tar.gz`
- `6.tar.gz`
- `7.tar.gz`
- `8.tar.gz`
- `9.tar.gz`
- `10.tar.gz`
- `11.tar.gz`

## Verdict

Pass for present-state cleanup ownership evidence only.

This recorded field evidence proves:

1. the current running Python worker still imports cleanup helpers from
   `app.services.backup_catalog`
2. those helpers still execute live delete paths against mounted storage inside
   the shipped worker runtime
3. present cleanup authority remains Python-owned today
4. the same `blackbox-rust-drill` tmp compose stack later regained healthy
   postgres/API service state under a recorded repair attempt

This recorded field evidence does **not** prove:

- cleanup-handoff / old-cleaner-disablement proof completion
- any Rust cleanup path
- storage/artifact ownership handoff
- external approver sign-off
- broad public `/api` cutover
- Phase 5 decommission
- Python retirement
