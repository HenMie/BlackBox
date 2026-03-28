# Auth compatibility gate notes

Date: 2026-03-25
Worker: worker-3
Status: accepted pre-write gate notes

## Gate statement

Before Rust owns any auth-related production write path, it must match current
Python auth semantics. Password-format upgrades are explicitly **not** allowed as
an early cutover shortcut.

## Status boundary

These notes are accepted as the current auth/session compatibility pre-write
gate. They do **not** by themselves approve any public `/api/v1/auth` route
cutover, password-hash format migration, Redis refresh replay runtime handoff,
or Phase 5 Python retirement.

## Current Python auth truth

- `backend/app/auth.py` and `backend/app/deps.py` are the current auth truth
  sources referenced by the main plan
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
