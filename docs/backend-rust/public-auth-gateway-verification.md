# Public auth via gateway — manual verification checklist

Date: 2026-04-01  
Scope: validate that `/api/v1/auth/*` behaves correctly when traffic reaches the app through the **nginx gateway** (`blackbox-gateway`) with `AUTH_API_UPSTREAM` set (default: Rust API).

This checklist is **operational evidence**, not a substitute for Phase 5 formal sign-off documents. Use it after deploy changes or when debugging auth routing.

## Preconditions

| Item | Notes |
|------|--------|
| Stack | `make dev` or full `docker compose` with API, Rust API, gateway, Postgres, Redis, and shared `SECRET_KEY` / `DATABASE_URL` as in `.env.example`. |
| Gateway | Requests must hit the gateway listener (not only `curl` to `blackbox-api:8000`). Typical compose port is documented in `docker-compose.yml` for `blackbox-gateway`. |
| Upstream | `docker-entrypoint.sh` exports `AUTH_API_UPSTREAM` (default: Rust API). Confirm `nginx.conf` has `location ^~ /api/v1/auth/` → `proxy_pass http://${AUTH_API_UPSTREAM};` while broader `location /api/` still points to `DEFAULT_API_UPSTREAM` (default Python API). |
| Frontend dev | Local Next.js (`localhost:3000`) rewrites `/api/*` to `BACKEND_ORIGIN` (default Python `:8000`), **not** through nginx. To test gateway auth from a browser, point the client at the gateway base URL or run the optional E2E with `E2E_GATEWAY_ORIGIN` (see `e2e/tests/auth-gateway.spec.ts`). |

## Steps (happy path)

Run the same temporary user through steps 2-6 so one operator bundle covers the
full route-family path: register-status gate → register → login → refresh →
`GET /me` → `PATCH /me`.

| Step | Action | Expected |
|------|--------|----------|
| 1 | `GET {gateway}/api/v1/auth/register-status` | `200`, `allow_public_registration` boolean. If it is `false`, stop here and record that public registration is intentionally disabled in this environment. |
| 2 | `POST {gateway}/api/v1/auth/register` with JSON `{ "email", "password" (≥8 chars), "username" }` | `201`, body includes `access_token`, `refresh_token`, `token_type: "bearer"`. |
| 3 | `POST {gateway}/api/v1/auth/login` with same email/password | `200`, new tokens. |
| 4 | `POST {gateway}/api/v1/auth/refresh` with `refresh_token` from step 2 or 3 | `200`, new token pair. |
| 5 | `GET {gateway}/api/v1/auth/me` with `Authorization: Bearer <access_token>` | `200`, user JSON (`id`, `email`, `username`, …). |
| 6 | `PATCH {gateway}/api/v1/auth/me` with a small change (e.g. `username`) | `200`, updated user. |

## Evidence to record

Capture the following in the operator ticket or reviewer packet:

- gateway base URL, operator, timestamp, and current `AUTH_API_UPSTREAM`
- the `GET /api/v1/auth/register-status` result used to decide whether public
  registration was expected in this environment
- status code + concise response note for register, login, refresh, `GET /me`,
  and `PATCH /me`
- confirmation that the broader public `/api/` default still remained on
  `DEFAULT_API_UPSTREAM` throughout the exercise
- whether the bundle was executed with auth on Rust (default hybrid path) or
  after rollback to the Python auth router

## Parity spot-check (optional)

With the same database, compare **gateway → Rust** responses to **direct FastAPI** `POST http://blackbox-api:8000/api/v1/auth/login` (or host-mapped port) for the same user. Status codes and token semantics should align; JWTs must verify with the same `SECRET_KEY`.

## Rollback drill pointer

To send auth traffic back to the Python API at the gateway, set
`AUTH_API_UPSTREAM` to the Python API upstream (for example
`blackbox-api:8000` in compose), recreate only the gateway container, then
rerun the same register-status → register/login/refresh/`GET /me`/`PATCH /me`
bundle through the gateway. Record the previous/new `AUTH_API_UPSTREAM` values,
confirm `DEFAULT_API_UPSTREAM` stayed unchanged, and keep the rollback framed as
the narrow `/api/v1/auth/*` route-family only. Full steps:
`docs/backend-rust/control-plane-rollback-runbook.md` (section **Auth: public
`/api/v1/auth` gateway rollback**).

## Truthful boundary

This checklist verifies only the current auth route-family hybrid. It does
**not** prove broad public `/api` cutover, auth retirement, or Python
retirement. Rolling auth back by changing `AUTH_API_UPSTREAM` should leave the
broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged, and the Python
auth router in `backend/app/routers/auth.py` remains the rollback target.

## Repo-backed truth-source audit

Run `python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit`
to confirm `nginx.conf`, `route-owner-manifest-v0.md`, this checklist,
`control-plane-rollback-runbook.md`, and `auth-compat-gate-notes.md` still
agree on the narrow auth hybrid boundary.

## Automated opt-in smoke (pytest)

With the Rust API listening at `RUST_PUBLIC_API_TEST_URL`, run:

`cd backend && uv run --with-requirements requirements-test.txt pytest tests/integration/test_rust_public_auth_contract.py -q`

Repo paths:

- `backend/tests/integration/test_rust_public_auth_contract.py`
- `e2e/tests/auth-gateway.spec.ts`

The opt-in smoke now covers:

- `GET /api/v1/auth/register-status`
- happy-path register → login → refresh → `GET /me` → `PATCH /me`
- one-time refresh replay rejection (`401`, `Token has been revoked`)
- unknown-email login rejection (`401` with JSON error detail)
