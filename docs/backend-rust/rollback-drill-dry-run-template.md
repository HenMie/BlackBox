# Backend-rust rollback drill dry-run bundle template

Status: dry-run template only (not an executed drill)
Date: <record-at-run>
Candidate domain: chat message stream write path
Route-owner manifest: `docs/backend-rust/route-owner-manifest-v0.md`
Rollback plan: `docs/backend-rust/rollback-drill-plan.md`
Shadow policy: `docs/backend-rust/shadow-mirror-policy.md`
Control-plane runbook: `docs/backend-rust/control-plane-rollback-runbook.md`
Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`

## Operator roles

- route owner: `<fill-me>`
- write owner: `<fill-me>`
- rollback owner: `<fill-me>`
- observer: `<fill-me>`

## Scope and stop line

- drill target: `chat message stream write path`
- public route still owned by Python: `/api/v1/conversations`
- narrow switch surface: `CHAT_API_UPSTREAM` via `/_internal/candidate-write/message-start, /_internal/candidate-write/chat-finalize, /_internal/candidate-write/message-content`
- rollback target remains: `python`
- stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement
- current owner note: Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.

## Preconditions checklist

- [ ] deploy split artifacts reviewed
- [ ] route-owner manifest still names a single production owner and rollback target
- [ ] job semantics ADR approved
- [ ] storage migration ADR approved
- [ ] shadow / mirror policy approved for this candidate domain
- [ ] auth hybrid truth audit still passes so `/api/v1/auth/*` remains a narrow route-family exception instead of silent broad `/api/` drift
- [ ] operator names, timestamps, and evidence output location chosen

## Baseline capture commands

```bash
nl -ba docs/backend-rust/route-owner-manifest-v0.md | sed -n '1,220p'
nl -ba docs/backend-rust/shadow-mirror-policy.md | sed -n '1,220p'
nl -ba docs/backend-rust/control-plane-rollback-runbook.md | sed -n '1,220p'
python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit
BLACKBOX_ENV_FILE=.env.example docker compose --env-file .env.example -f docker-compose.yml config           | rg 'CHAT_API_UPSTREAM|DEFAULT_API_UPSTREAM|RUST_API_UPSTREAM' -n
```

## Planned ownership flip

- reviewed switch env: `CHAT_API_UPSTREAM`
- preferred initial mode: `shadow` or reviewed canary-only internal route selection
- production public route owner must remain Python unless a separately approved cutover artifact exists
- operator control-plane change reference: `<fill-me>`
- operator command placeholder: `<fill with reviewed command that changes CHAT_API_UPSTREAM without rebuilding images>`

## Rollback trigger used

- [ ] parity mismatch above threshold
- [ ] Rust lane healthcheck failed after flip
- [ ] evidence of dual producer / dual writer
- [ ] storage or cleanup authority ambiguity
- [ ] operator could not prove active write owner quickly enough

## Rollback command placeholder

- reset `CHAT_API_UPSTREAM` to `blackbox-api:${BACKEND_PORT:-8000}` or other reviewed Python-owned value
- disable any Rust write mode specific to this candidate domain
- capture the exact rollback command/log reference: `<fill-me>`

## Post-rollback proof

- [ ] Python healthchecks green
- [ ] Rust lane disabled or shadow-only again
- [ ] fresh request or replay served by Python-owned lane again
- [ ] no dual writer / dual emitter evidence remains
- [ ] storage/artifact ownership still singular

## Evidence bundle

- route-owner manifest revision: `<fill-me>`
- control-plane change reference: `<fill-me>`
- rollback trigger used: `<fill-me>`
- trigger timestamp: `<fill-me>`
- rollback completion timestamp: `<fill-me>`
- auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`
- healthcheck output links: `<fill-me>`
- write-owner proof: `<fill-me>`
- post-rollback request or replay proof: `<fill-me>`
- pass/fail verdict: `<fill-me>`

## Current limits

This artifact is preparation only. It does **not** satisfy the “recorded rollback drill with real operator names and timestamps” gate by itself.
