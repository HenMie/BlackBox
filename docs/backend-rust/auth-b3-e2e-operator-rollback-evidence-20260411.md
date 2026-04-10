# Auth B3 E2E, operator checklist, and rollback-drill evidence — 2026-04-11

Status: evidence-grounding note (not a live rollback-drill record)

This note captures the current repo-backed truth for the Phase B auth hybrid B3 lane:

- operator/manual checklist exists for gateway auth verification
- opt-in automated coverage exists for direct Rust smoke and gateway E2E
- repo-backed truth/review audits pass
- a route-family rollback procedure exists in the runbook
- **no auth-specific recorded live rollback drill artifact is present yet**
- current local Playwright execution is blocked by a broken backend `webServer.command` path in `e2e/playwright.config.ts`

## PASS / FAIL evidence

### PASS — auth hybrid truth audit

Command:

```bash
python3 scripts/audit_backend_rust_auth_hybrid_truth.py
```

Result:

- wrote `.omx/artifacts/backend-rust-auth-hybrid-truth-audit-20260410T190631Z/summary.json`
- reported narrow `/api/v1/auth/*` via `AUTH_API_UPSTREAM`, broader public `/api/` via `DEFAULT_API_UPSTREAM`, Python remains rollback target

### PASS — auth review evidence audit

Command:

```bash
python3 scripts/audit_backend_rust_auth_review_evidence.py
```

Result:

- wrote `.omx/artifacts/backend-rust-auth-review-evidence-audit-20260410T190631Z/summary.json`
- reviewer-facing evidence stayed narrow and non-retirement/non-Phase-5-claiming

### PASS — focused backend auth tests

Command:

```bash
uv run --directory backend \
  --with-requirements requirements.txt \
  --with-requirements requirements-test.txt \
  --python 3.12 \
  python -m pytest tests/contracts/test_auth_compat_contracts.py tests/api/test_auth_router.py -q
```

Result:

- `32 passed`
- covers auth token/password/crypto contracts and FastAPI auth router behavior

### PASS — docs tests for auth truth / review / rollback bundle stop-lines

Command:

```bash
uv run --directory backend \
  --with-requirements requirements.txt \
  --with-requirements requirements-test.txt \
  --python 3.12 \
  python -m pytest tests/docs/test_audit_backend_rust_auth_hybrid_truth.py tests/docs/test_audit_backend_rust_auth_review_evidence.py tests/docs/test_rollback_drill_bundle.py -q
```

Result:

- `40 passed`
- confirms repo keeps auth hybrid truth narrow and rollback bundle remains approval-ready / non-overclaiming

### PASS — TypeScript typecheck in current frontend workspace

Command:

```bash
cd frontend && npx tsc --noEmit
```

Result:

- exited `0`

### WARN / PARTIAL — lint invocation exits 0 but does not fully lint the gateway auth E2E spec in-place

Command:

```bash
./frontend/node_modules/.bin/eslint --config frontend/eslint.config.mjs e2e/tests/auth-gateway.spec.ts
```

Result:

- command exited `0`, but ESLint warned `File ignored because outside of base path`, so this is only a tooling-surface check, not a clean in-scope lint pass
- prior attempt `cd frontend && npm run lint -- --file ../e2e/tests/auth-gateway.spec.ts` failed because flat-config ESLint no longer supports `--file`

### SKIP — direct Rust auth smoke has no live target in this worktree

Command:

```bash
uv run --directory backend \
  --with-requirements requirements.txt \
  --with-requirements requirements-test.txt \
  --python 3.12 \
  python -m pytest tests/integration/test_rust_public_auth_contract.py -q
```

Result:

- `4 skipped`
- reason: `RUST_PUBLIC_API_TEST_URL` unset, so repo intentionally treats this as opt-in smoke only

### FAIL / BLOCKED — gateway Playwright auth E2E cannot boot locally

Command:

```bash
cd e2e && npx playwright test e2e/tests/auth-gateway.spec.ts
```

Result:

```text
[WebServer] /bin/sh: line 0: cd: ..backend: No such file or directory
Error: Process from config.webServer was not able to start. Exit code: 1
```

Root cause observed in `e2e/playwright.config.ts`:

```ts
command: "cd ..\\backend && .venv\\Scripts\\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"
```

This is Windows-path shaped and resolves to `..backend` under the current macOS worker worktree, so the auth gateway E2E is currently blocked **before test assertions run**.

## Current truthful boundary

The current repo supports these auth B3 claims:

- operator checklist exists at `docs/backend-rust/public-auth-gateway-verification.md`
- route-family rollback instructions exist at `docs/backend-rust/control-plane-rollback-runbook.md`
- opt-in automated coverage exists in:
  - `backend/tests/integration/test_rust_public_auth_contract.py`
  - `e2e/tests/auth-gateway.spec.ts`
- truth/review audits and focused auth tests pass locally

The current repo does **not** support these stronger claims:

- recorded auth-specific live rollback drill with real operator names and timestamps
- completed Phase B auth/session hybrid closeout
- Gate B.5 rollback/release-proof closure
- auth retirement
- broad public `/api` cutover
- Python retirement / Phase 5 decommission

## Artifact pointers

- `.omx/artifacts/backend-rust-auth-hybrid-truth-audit-20260410T190631Z/summary.json`
- `.omx/artifacts/backend-rust-auth-review-evidence-audit-20260410T190631Z/summary.json`
- `docs/backend-rust/public-auth-gateway-verification.md`
- `docs/backend-rust/control-plane-rollback-runbook.md`
- `e2e/tests/auth-gateway.spec.ts`
- `e2e/playwright.config.ts`
