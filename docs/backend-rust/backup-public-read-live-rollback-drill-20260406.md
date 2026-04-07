# Backup public-read live rollback drill — 2026-04-06

Status: recorded live rollback drill for the narrow backup public-read GET-family hybrid only
Date: 2026-04-06
Operator: `codex`
Observer: `codex`
Artifact bundle:
`.omx/artifacts/backup-public-read-live-rollback-field-evidence/`

## Scope and hard stop line

This drill covers only the narrow backup public-read GET-family hybrid selected
by `BACKUP_READ_API_UPSTREAM`:

- `GET /api/v1/data/backups`
- `GET /api/v1/data/exports`
- `GET /api/v1/data/jobs/{job_id}`

It does **not** approve:

- broad public `/api` cutover
- backup/export/restore write ownership handoff
- `GET /api/v1/data/export/{job_id}/download` / file-serving handoff
- storage/artifact ownership handoff
- Phase 5 Python retirement

The broader `DEFAULT_API_UPSTREAM` public `/api/` default remains on Python,
and backup/export/restore writes, download/file-serving, storage safety, and
rollback target all remain Python-owned.

## Baseline

- compose project: `blackbox-backup-read-rollback-drill`
- gateway origin: `http://127.0.0.1:4301`
- drill env file: `.env.dev`, rewritten into compose-safe env files under the
  artifact bundle
- effective env files:
  `compose-effective-baseline.env` (Rust baseline / restore) and
  `compose-effective-rollback.env` (Python rollback)
- auth bootstrap: `GET /api/v1/auth/register-status` returned
  `allow_public_registration=true`, so the drill registered one ephemeral
  gateway user:
  `backup-read-rollback-20260406t144429z@test.com`
- baseline gateway env:
  `BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080`,
  `DEFAULT_API_UPSTREAM=blackbox-api:8000`,
  `AUTH_API_UPSTREAM=blackbox-rust-api:8080`
  (`10-baseline-gateway-env.txt`)
- this is a dedicated artifact-local rollback stack, distinct from the current
  `blackbox-rust-drill` tmp cleanup probe

## Gateway-only rollback / restore commands

The drill used compose-safe env files derived from `.env.dev` and applied the
control-plane change with a gateway-only `--no-deps --force-recreate` command:

```bash
docker compose \
  --env-file .omx/artifacts/backup-public-read-live-rollback-field-evidence/compose-effective-rollback.env \
  up -d --no-deps --force-recreate blackbox-gateway
```

- Python rollback target:
  `BACKUP_READ_API_UPSTREAM=blackbox-api:8000`
  (`20-rollback-gateway-env.txt`)
- Rust restore target:
  `BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080`
  (`30-restored-gateway-env.txt`)
- the same artifact-local baseline env file
  (`compose-effective-baseline.env`) re-establishes the Rust restore target

## Container-id evidence

Only `blackbox-gateway` changed container id across the recorded rollback and
restore:

| service | baseline | after Python rollback | after Rust restore |
| --- | --- | --- | --- |
| `blackbox-gateway` | `b24ec10280f9` | `77c67688340e` | `fd6c1a279b3b` |
| `blackbox-api` | `596ea50b4bb2` | `596ea50b4bb2` | `596ea50b4bb2` |
| `blackbox-rust-api` | `8e523be266fe` | `8e523be266fe` | `8e523be266fe` |
| `blackbox-frontend` | `38c97fa910ed` | `38c97fa910ed` | `38c97fa910ed` |
| `postgres` | `41da4e6632d7` | `41da4e6632d7` | `41da4e6632d7` |
| `redis` | `d0ac39bce60d` | `d0ac39bce60d` | `d0ac39bce60d` |

`blackbox-api`, `blackbox-rust-api`, `blackbox-frontend`, `postgres`, and
`redis` stayed fixed throughout the control-plane change.

## Route-family probe evidence

### Rust baseline

With `BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080`, the drill user saw:

- `GET /api/v1/data/backups` → `200` with `backups: []`
  (`11-baseline-rust-backups.json`)
- `GET /api/v1/data/exports` → `200` with `exports: []`
  (`11-baseline-rust-exports.json`)
- `GET /api/v1/data/jobs/a6c4dfc5-b862-4035-80d4-31ec26c0dfc5` → `404`
  `Async Job not found`
  (`11-baseline-rust-missing-job.json`)

### Python rollback target

After flipping only the gateway to
`BACKUP_READ_API_UPSTREAM=blackbox-api:8000`, the same drill user saw:

- `GET /api/v1/data/backups` → `200` with `backups: []`
  (`21-rollback-python-backups.json`)
- `GET /api/v1/data/exports` → `200` with `exports: []`
  (`21-rollback-python-exports.json`)
- `GET /api/v1/data/jobs/40906df6-7d09-4aba-a8c0-2904b2a18ab5` → `404`
  `Async Job not found`
  (`21-rollback-python-missing-job.json`)

### Rust restore target

After restoring only the gateway to
`BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080`, the same drill user again
saw:

- `GET /api/v1/data/backups` → `200` with `backups: []`
  (`31-restored-rust-backups.json`)
- `GET /api/v1/data/exports` → `200` with `exports: []`
  (`31-restored-rust-exports.json`)
- `GET /api/v1/data/jobs/f6b77b4b-2438-4171-844b-c4cc5482810e` → `404`
  `Async Job not found`
  (`31-restored-rust-missing-job.json`)

## Verdict

Pass for the narrow backup public-read GET-family hybrid.

This recorded drill proves:

1. `BACKUP_READ_API_UPSTREAM` can be switched from Rust to Python and back with
   a gateway-only `--no-deps --force-recreate blackbox-gateway` control-plane
   change
2. only `blackbox-gateway` changed container id during the rollback / restore
   sequence
3. the narrow GET-family public backup-read surface remained healthy across
   Rust baseline, Python rollback, and Rust restore
4. `DEFAULT_API_UPSTREAM` stayed on Python throughout, so this is
   route-family-specific live rollback/restore confidence only

This recorded drill does **not** prove:

- backup/export/restore write ownership handoff
- `GET /api/v1/data/export/{job_id}/download` / download/file-serving handoff
- storage/artifact ownership handoff
- broad public `/api` cutover
- Phase 5 decommission
- Python retirement
