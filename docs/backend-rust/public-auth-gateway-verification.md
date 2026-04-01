# Public auth via gateway — manual verification checklist

Date: 2026-04-01  
Scope: validate that `/api/v1/auth/*` behaves correctly when traffic reaches the app through the **nginx gateway** (`blackbox-gateway`) with `AUTH_API_UPSTREAM` set (default: Rust API).

This checklist is **operational evidence**, not a substitute for Phase 5 formal sign-off documents. Use it after deploy changes or when debugging auth routing.

## Preconditions

| Item | Notes |
|------|--------|
| Stack | `make dev` or full `docker compose` with API, Rust API, gateway, Postgres, Redis, and shared `SECRET_KEY` / `DATABASE_URL` as in `.env.example`. |
| Gateway | Requests must hit the gateway listener (not only `curl` to `blackbox-api:8000`). Typical compose port is documented in `docker-compose.yml` for `blackbox-gateway`. |
| Upstream | `docker-entrypoint.sh` exports `AUTH_API_UPSTREAM` (default: Rust API). Confirm `nginx.conf` has `location /api/v1/auth/` → `proxy_pass http://${AUTH_API_UPSTREAM};`. |
| Frontend dev | Local Next.js (`localhost:3000`) rewrites `/api/*` to `BACKEND_ORIGIN` (default Python `:8000`), **not** through nginx. To test gateway auth from a browser, point the client at the gateway base URL or run the optional E2E with `E2E_GATEWAY_ORIGIN` (see `e2e/tests/auth-gateway.spec.ts`). |

## Steps (happy path)

| Step | Action | Expected |
|------|--------|----------|
| 1 | `POST {gateway}/api/v1/auth/register` with JSON `{ "email", "password" (≥8 chars), "username" }` | `201`, body includes `access_token`, `refresh_token`, `token_type: "bearer"`. |
| 2 | `POST {gateway}/api/v1/auth/login` with same email/password | `200`, new tokens. |
| 3 | `POST {gateway}/api/v1/auth/refresh` with `refresh_token` from step 1 or 2 | `200`, new token pair. |
| 4 | `GET {gateway}/api/v1/auth/me` with `Authorization: Bearer <access_token>` | `200`, user JSON (`id`, `email`, `username`, …). |
| 5 | `PATCH {gateway}/api/v1/auth/me` with a small change (e.g. `username`) | `200`, updated user. |
| 6 | `GET {gateway}/api/v1/auth/register-status` | `200`, `allow_public_registration` boolean. |

## Parity spot-check (optional)

With the same database, compare **gateway → Rust** responses to **direct FastAPI** `POST http://blackbox-api:8000/api/v1/auth/login` (or host-mapped port) for the same user. Status codes and token semantics should align; JWTs must verify with the same `SECRET_KEY`.

## Rollback drill pointer

To send auth traffic back to the Python API at the gateway, set `AUTH_API_UPSTREAM` to the Python API upstream (e.g. `blackbox-api:8000` in compose) and recreate the gateway container. Full steps: `docs/backend-rust/control-plane-rollback-runbook.md` (section **Auth: public `/api/v1/auth` gateway rollback**).

## Automated opt-in smoke (pytest)

With the Rust API listening at `RUST_PUBLIC_API_TEST_URL`, run:

`cd backend && uv run --with-requirements requirements-test.txt pytest tests/integration/test_rust_public_auth_contract.py -q`

The test asserts a `401` JSON error shape on login with unknown credentials (no successful registration required).
