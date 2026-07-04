# Public backup-read via gateway — manual verification checklist

Date: 2026-04-06  
Scope: validate that the narrow backup public-read GET family
(`/api/v1/data/backups`, `/api/v1/data/exports`, `/api/v1/data/jobs/{job_id}`)
behaves correctly when traffic reaches the **nginx gateway**
(`blackbox-gateway`) with `BACKUP_READ_API_UPSTREAM` set (default: Rust API).

This checklist is **operator evidence**, not a substitute for Phase 5 formal
sign-off documents. Use it after deploy changes or when debugging the current
backup public-read/download/status GET boundary.

## Preconditions

| Item | Notes |
|------|--------|
| Stack | `make dev` or full `docker compose` with API, Rust API, gateway, Postgres, Redis, and shared auth/config secrets as in `.env.example`. |
| Gateway | Requests must hit the gateway listener, not only direct FastAPI/Rust ports. |
| Upstream | `docker-entrypoint.sh` exports `BACKUP_READ_API_UPSTREAM` (default: Rust API). Confirm `nginx.conf` has exact/regex backup public-read locations that proxy to `http://${BACKUP_READ_API_UPSTREAM}` while the broader `location /api/` still points to `DEFAULT_API_UPSTREAM` (default Rust API). |
| Auth | These endpoints still require an authenticated user. Obtain a bearer token through the gateway (for example via `/api/v1/auth/login` as documented in `public-auth-gateway-verification.md`). |
| Route-family scope | This checklist covers only backup public-read/download/status GET traffic. It does **not** include POST backup/export/restore/import ownership beyond the exact Rust public ingress rows, restore/import runtime closeout, scheduler/runtime, or storage/artifact handoff. |

## Steps (happy path)

| Step | Action | Expected |
|------|--------|----------|
| 1 | `POST {gateway}/api/v1/auth/login` with an existing user | `200`, bearer token payload. |
| 2 | `GET {gateway}/api/v1/data/backups` with `Authorization: Bearer <token>` | `200`, body includes `backups` array. |
| 3 | `GET {gateway}/api/v1/data/exports` with the same token | `200`, body includes `exports` array. |
| 4 | `GET {gateway}/api/v1/data/jobs/{random-or-missing-job-id}` with the same token | `404`, JSON detail `Async Job not found`. This proves the routed GET family reaches the current owner without needing a write-side export trigger. |
| 5 | Optional: if step 3 returns an existing `job_id`, `GET {gateway}/api/v1/data/jobs/{job_id}` | `200`, backup/export job-status payload with stable public fields. |

## Rollback drill pointer

There is no mounted Python `/api/v1/data` public ingress rollback target in the
current Python FastAPI app. Emergency rollback for this narrow GET family
requires first restoring a reviewed Python route mount or pointing
`BACKUP_READ_API_UPSTREAM` to another approved data-ingress service, then
recreating the gateway container. Full steps:
`docs/backend-rust/control-plane-rollback-runbook.md` (section
**Backup public-read GET family gateway rollback**).

## Truthful boundary

This checklist verifies only the current backup public-read/download/status
GET-family boundary. It does **not** prove broad public `/api` cutover,
backup/export/restore write ownership handoff, storage/artifact ownership
handoff, restore/import runtime closeout, scheduler/runtime handoff, Phase 5
decommission, or Python retirement. `DEFAULT_API_UPSTREAM` now defaults to
Rust, but this checklist does **not** prove Python retirement or
runtime/storage handoff beyond broad public `/api` default cutover. Any
emergency target change through `BACKUP_READ_API_UPSTREAM` should leave the
broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged, and it must
not be narrated as write/storage owner transfer.

## Repo-backed truth-source audit

Run
`python3 scripts/audit_backend_rust_backup_public_read_hybrid_truth.py --artifacts-dir .omx/artifacts/backup-public-read-hybrid-truth-audit`
to confirm `nginx.conf`, `docker-entrypoint.sh`,
`route-owner-manifest-v0.md`, this checklist,
`control-plane-rollback-runbook.md`, and
`backend/tests/integration/test_rust_public_backup_read_contract.py` still
agree on the narrow backup public-read hybrid boundary.

## Automated opt-in smoke (pytest)

With a running gateway and existing credentials, set:

- `BACKUP_PUBLIC_READ_GATEWAY_TEST_URL`
- `BACKUP_PUBLIC_READ_TEST_EMAIL`
- `BACKUP_PUBLIC_READ_TEST_PASSWORD`

Then run:

`cd backend && .venv/bin/pytest tests/integration/test_rust_public_backup_read_contract.py -q`

Repo path:

- `backend/tests/integration/test_rust_public_backup_read_contract.py`

The opt-in smoke covers:

- gateway login prerequisite for the same base URL
- `GET /api/v1/data/backups`
- `GET /api/v1/data/exports`
- `GET /api/v1/data/jobs/{job_id}` with a missing UUID returning `404`
  `Async Job not found`

## Recorded live field evidence

Recorded live field evidence now exists at
`docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md`.

That artifact captures a real gateway-only Rust → Python rollback and Rust
restore for the narrow backup public-read GET family, including:

- dedicated compose project `blackbox-backup-read-rollback-drill`
- artifact-local effective env files `compose-effective-baseline.env` and
  `compose-effective-rollback.env`
- dedicated gateway origin `http://127.0.0.1:4301`, distinct from the current
  `blackbox-rust-drill` tmp cleanup probe
- live `register-status` + gateway registration evidence for the drill user
- baseline `BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080`
- rollback `BACKUP_READ_API_UPSTREAM=blackbox-api:8000`
- restore back to `blackbox-rust-api:8080`
- container-id evidence showing only `blackbox-gateway` changed across the
  rollback / restore steps
- repeated `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and
  `GET /api/v1/data/jobs/{job_id}` probes staying green across Rust baseline,
  Python rollback, and Rust restore

This is route-family-specific rollback/restore proof only. It does **not**
prove backup/export/restore write handoff, download/file-serving handoff,
storage/artifact ownership handoff, broad public `/api` cutover, Phase 5
decommission, or Python retirement.
