# Token usage rollback drill record — 2026-03-28

Status: recorded live rollback drill for the narrow `token_usage_ledger`
candidate-write lane only
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`
Artifact bundle:
`.omx/artifacts/backend-rust-token-usage-rollback-drill-20260328T183145Z/`

## Scope and hard stop line

This drill covers only the narrow `token_usage_ledger` candidate-write
internal selected by `TOKEN_USAGE_API_UPSTREAM`.

It does **not** approve:

- broad public `/api` cutover
- storage/artifact ownership transfer
- approved route-owner / rollback-owner sign-off
- Phase 5 Python retirement

At the time of this drill the public `/api/v1/usage/tokens` read surface remained Python-owned. Current route-owner truth now tracks `/api/v1/usage/tokens/*` as a Rust-owned public read/manual aggregate route-family with no mounted Python rollback target, while chat-linked `token_usage_ledger` writes also happen in the gateway-routed Rust conversation/message generation path. This drill still proves only the narrow token-usage rollback lane, not broad `/api` cutover or Python retirement.

## Baseline

- baseline upstream:
  `blackbox-rust-api:8080`
  (`original-token-upstream.txt`)
- baseline gateway env:
  `TOKEN_USAGE_API_UPSTREAM=blackbox-rust-api:8080`
  (`00-baseline.txt`)
- baseline live probe (`10-rust-baseline-probe.txt`):
  - Rust returned `200 application/json`
  - the response included a real ledger id
  - Postgres recorded a real `token_usage_ledger` row for
    `token-rust-drill-baseline`

## Gateway-only rollback / restore commands

The env file `/tmp/blackbox-rust-drill.env` was updated between steps. The
reviewed control-plane apply command was:

```bash
docker compose -p blackbox-rust-drill \
  --env-file /tmp/blackbox-rust-drill.env \
  -f docker-compose.yml \
  -f /tmp/blackbox-rust-drill.override.yml \
  up -d --no-deps blackbox-gateway
```

- Python rollback target:
  `TOKEN_USAGE_API_UPSTREAM=blackbox-api:8000`
  (`20-rollback-to-python-nodeps.txt`)
- Rust restore target:
  `TOKEN_USAGE_API_UPSTREAM=blackbox-rust-api:8080`
  (`30-restore-to-rust-nodeps.txt`)

## Container-id evidence

Only `blackbox-gateway` changed container id across the recorded rollback and
restore:

| service | baseline | after Python rollback | after Rust restore |
| --- | --- | --- | --- |
| `blackbox-gateway` | `e2447153...` | `9ee17286...` | `ec0f2c43...` |
| `blackbox-api` | `9bdfed4b...` | `9bdfed4b...` | `9bdfed4b...` |
| `blackbox-rust-api` | `07f1409f...` | `07f1409f...` | `07f1409f...` |
| `blackbox-frontend` | `5132c692...` | `5132c692...` | `5132c692...` |

`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
throughout the control-plane change.

## Ledger-write proof

### Rust route-owner baseline

`10-rust-baseline-probe.txt` shows:

- `200 application/json`
- a real ledger entry for model `token-rust-drill-baseline`
- a matching Postgres row:
  `rollback-drill|token-rust-drill-baseline|main_chat|12|1|2|6|21|t`

### Python rollback target

`21-python-rollback-probe.txt` shows:

- `200 application/json`
- a real ledger entry for model `token-python-drill-rollback`
- a matching Postgres row:
  `rollback-drill|token-python-drill-rollback|main_chat|12|1|2|6|21|t`

### Rust restore target

`31-rust-restored-probe.txt` shows:

- `200 application/json`
- a real ledger entry for model `token-rust-drill-restored`
- a matching Postgres row:
  `rollback-drill|token-rust-drill-restored|main_chat|12|1|2|6|21|t`

## Verdict

Pass for the narrow `token_usage_ledger` candidate-write lane.

This recorded drill proves:

1. `TOKEN_USAGE_API_UPSTREAM` can be switched between Rust and Python with a
   gateway-only `--no-deps` control-plane change
2. both sides now perform real `token_usage_ledger` writes for the narrow
   candidate lane
3. rollback to Python and restore to Rust both work without rebuilding
   `blackbox-api` or `blackbox-rust-api`

This recorded drill does **not** prove:

- broad public `/api` route-owner cutover
- storage/artifact ownership handoff
- approved route-owner / rollback-owner artifact status
- full chat stream ownership transfer
- Phase 5 Python retirement
