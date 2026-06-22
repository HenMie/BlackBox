# Auth compatibility gate notes

Date: 2026-03-25
Worker: worker-3
Status: accepted pre-write gate notes

## Gate statement

Rust owns the public auth route-family at the gateway, and the Python auth route-family rollback dependency is retired. Python auth route-family rollback dependency is retired. Rust must continue to match the
accepted Python-compatible auth semantics. Password-format upgrades remain
explicitly **not** allowed as an early shortcut.

## Status boundary

These notes are accepted as the current auth/session compatibility gate after
auth route-family retirement. They do **not** by themselves approve Phase 5
Python retirement; Phase 5 Python retirement remains blocked by broader repo
truth. They also do not approve password-hash format migration as a policy
change, or a
claim that every public `/api` route is Rust-owned.

Compatibility gate notes do **not** by themselves constitute formal external
sign-off for broad write-owner handoff beyond what is already implemented; they
remain the semantic requirements checklist (bcrypt, JWT, Redis replay, AES-GCM).

## Current default gateway routing (operational)

The gateway ships a more specific `location ^~ /api/v1/auth/` in `nginx.conf`
that proxies to `AUTH_API_UPSTREAM` (defaults to the Rust API in
`docker-entrypoint.sh`). The broader public `/api/` default still uses
`DEFAULT_API_UPSTREAM`, so auth remains a route-family-specific exception, not
broad public route-owner cutover. That is **routing configuration**, not a
replacement for the compatibility rules above. There is no Python auth rollback
target now that `backend/app/main.py` no longer mounts `auth.router`; emergency
fallback requires restoring a reviewed Python auth route target or pointing
`AUTH_API_UPSTREAM` at another approved auth service. There is no Python auth
rollback target mounted in the FastAPI app. no Python auth rollback target remains mounted (see
`docs/backend-rust/control-plane-rollback-runbook.md`).

## Current auth compatibility truth

- `rust/crates/api-shell/src/public_api/auth.rs` is the current public auth route
  owner for `/api/v1/auth/*`.
- `backend/app/auth.py` and `backend/app/deps.py` remain compatibility truth
  sources for shared token/password/dependency semantics, but there is no Python
  auth rollback target mounted in the FastAPI app.
- the plan explicitly requires compatibility for:
  - bcrypt password verification
  - JWT claim structure
  - refresh replay protection
  - AES-GCM API key decryption semantics

## Hard rules

1. Rust must validate existing bcrypt hashes before any Argon2 migration work.
2. JWT claim names/shape/expiry semantics must remain compatible.
3. refresh-token replay protection must preserve current Redis-backed behavior.
4. API key decryption behavior must remain compatible with current AES-GCM
   semantics before any storage/format evolution.
5. lazy rehash to Argon2 can only happen **after** auth parity is fully green.

## Required parity evidence

- login success with existing bcrypt hashes
- login failure semantics for invalid password / invalid token
- refresh replay protection parity
- logout / token invalidation parity if applicable
- encrypted provider credential read/decrypt parity

## Stop-ship conditions

Do not cut over auth if:

- Rust requires password reset or hash migration before accepting existing users
- JWT claims differ in a way that breaks current frontend/session behavior
- refresh replay protection becomes weaker or ambiguous
- provider credential decrypt path is not parity-tested
