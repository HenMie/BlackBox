# Backend-rust route-owner switch dry-run template

Status: dry-run switch template only (not an approved cutover)
Date: <record-at-run>
Candidate domain: chat message stream write path
Route-owner manifest: `docs/backend-rust/route-owner-manifest-v0.md`
Control-plane runbook: `docs/backend-rust/control-plane-rollback-runbook.md`
Rollback drill plan: `docs/backend-rust/rollback-drill-plan.md`
Rollback drill bundle template: `docs/backend-rust/rollback-drill-dry-run-template.md`
Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`

## Scope and stop line

- public route still owned by Python: `/api/v1/conversations`
- narrow switch surface: `CHAT_API_UPSTREAM` via `/_internal/candidate-write/message-start, /_internal/candidate-write/chat-finalize, /_internal/candidate-write/message-content`
- reviewed Rust lane value: `blackbox-rust-api:${RUST_API_PORT:-8080}`
- reviewed `.env.example` value: `blackbox-rust-api:8080`
- reviewed Python rollback value: `blackbox-api:${BACKEND_PORT:-8000}`
- stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement
- current owner note: Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.

## Preconditions checklist

- [ ] deploy split artifacts reviewed
- [ ] route-owner manifest still names Python as traffic owner and Python as rollback target for this domain
- [ ] route-owner / rollback-owner runbook approval status checked
- [ ] auth hybrid truth audit still passes and confirms `/api/v1/auth/*` stays on `AUTH_API_UPSTREAM` while broader `/api/` remains on `DEFAULT_API_UPSTREAM`
- [ ] matching rollback drill bundle template prepared for this domain
- [ ] operator names, env injection method, and evidence output location chosen

## Baseline capture commands

```bash
nl -ba docs/backend-rust/route-owner-manifest-v0.md | sed -n '1,220p'
nl -ba docs/backend-rust/control-plane-rollback-runbook.md | sed -n '1,220p'
python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit
BLACKBOX_ENV_FILE=.env.example docker compose --env-file .env.example -f docker-compose.yml config \
  | rg 'CHAT_API_UPSTREAM|DEFAULT_API_UPSTREAM|RUST_API_UPSTREAM' -n
rg -n 'CHAT_API_UPSTREAM|/_internal/candidate-write/message-start' nginx.conf
```

## Planned Rust-owner switch

- reviewed switch env: `CHAT_API_UPSTREAM`
- reviewed Rust-owner value: `blackbox-rust-api:${RUST_API_PORT:-8080}`
- `.env.example` currently seeds `CHAT_API_UPSTREAM=blackbox-rust-api:8080`
- operator command placeholder: `<fill with reviewed command that sets CHAT_API_UPSTREAM=blackbox-rust-api:${RUST_API_PORT:-8080} without rebuilding images>`
- before/after config proof reference: `<fill-me>`

## Planned rollback switch

- reviewed rollback target: `python`
- reviewed Python-owner value: `blackbox-api:${BACKEND_PORT:-8000}`
- operator command placeholder: `<fill with reviewed command that sets CHAT_API_UPSTREAM=blackbox-api:${BACKEND_PORT:-8000} without rebuilding images>`
- rollback proof reference: `<fill-me>`

## Evidence bundle

- route-owner manifest revision: `<fill-me>`
- control-plane change reference: `<fill-me>`
- auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`
- healthcheck output links: `<fill-me>`
- parity or shadow verdict link: `<fill-me>`
- active writer / emitter proof: `<fill-me>`
- pass/fail verdict: `<fill-me>`

## Current limits

This artifact is preparation only. It does **not** satisfy the approved route-owner / rollback-owner artifact gate by itself.
