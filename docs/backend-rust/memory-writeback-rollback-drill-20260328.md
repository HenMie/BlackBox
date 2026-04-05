# Memory writeback rollback drill record — 2026-03-28

Status: recorded live rollback drill for the narrow `memory_writeback`
candidate-write lane only
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`
Artifact bundle:
`.omx/artifacts/backend-rust-memory-writeback-rollback-drill-20260328T171512Z/`

## Scope and hard stop line

This drill covers only the narrow `memory_writeback` candidate-write internals
selected by `MEMORY_WRITEBACK_API_UPSTREAM`.

It does **not** approve:

- broad public `/api` cutover
- storage/artifact ownership transfer
- approved route-owner / rollback-owner sign-off
- Phase 5 Python retirement

The public `/api/v1/memory` surface, memory rebuild runtime, Python auto-fill
follow-up subset, and table-fill / auto-fill orchestration remain Python-owned.

## Baseline

- baseline upstream:
  `blackbox-api:8000`
  (`original-memory-writeback-upstream.txt`)
- baseline gateway env:
  `MEMORY_WRITEBACK_API_UPSTREAM=blackbox-api:8000`
  (`00-baseline.txt`)
- baseline probe surface (`10-python-baseline-probes.txt`):
  - `store` → `200 {"stored_count":0}`
  - `progress` → `200 {"step":"embedding","status":"running",...}`
  - `embed` → `422 {"error":"invalid input: memory writeback embedding texts cannot be empty"}`
  - `execute` → `200 {"status":"no_messages",...}`
  - `compress` → `200 {"world_anchor_compressed":false,"character_dynamics_compressed":0}`

## Gateway-only flip / rollback commands

The env file `/tmp/blackbox-rust-drill.env` was updated between the flip and
rollback steps. The reviewed control-plane apply command was:

```bash
docker compose -p blackbox-rust-drill \
  --env-file /tmp/blackbox-rust-drill.env \
  -f docker-compose.yml \
  -f /tmp/blackbox-rust-drill.override.yml \
  up -d --no-deps blackbox-gateway
```

- Rust flip target:
  `MEMORY_WRITEBACK_API_UPSTREAM=blackbox-rust-api:8080`
  (`41-flip-to-rust-nodeps.txt`)
- Python rollback target:
  `MEMORY_WRITEBACK_API_UPSTREAM=blackbox-api:8000`
  (`43-rollback-to-python-nodeps.txt`)

## Container-id evidence

Only `blackbox-gateway` changed container id across the recorded no-deps flip
and rollback:

| service | baseline | after Rust flip | after Python rollback |
| --- | --- | --- | --- |
| `blackbox-gateway` | `5921deef...` | `8f2e0ee3...` | `452bff91...` |
| `blackbox-api` | `9bdfed4b...` | `9bdfed4b...` | `9bdfed4b...` |
| `blackbox-rust-api` | `07f1409f...` | `07f1409f...` | `07f1409f...` |
| `blackbox-frontend` | `5132c692...` | `5132c692...` | `5132c692...` |

`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed.
Both the flip and the rollback returned gateway health to `healthy` on the
sixth observed poll (`41-flip-to-rust-nodeps.txt`,
`43-rollback-to-python-nodeps.txt`).

## Probe parity

The Python baseline (`10-python-baseline-probes.txt`), Rust flip
(`42-rust-probes-nodeps.txt`), and Python rollback
(`44-python-probes-nodeps.txt`) all matched on the narrow probe surface:

- `store`, `progress`, `embed`, `execute`, and `compress` all matched after
  the flip and after the rollback
- the Python rollback targets for `store`, `progress`, `embed`, `execute`, and
  `compress` are therefore now real and no longer 404-only placeholders

## Queue-emitter proof

### Python route-owner

`50-python-enqueue-monitor.txt` + `51-python-enqueue-response.txt` show:

- `LPUSH taskiq` + `app.services.rag.writeback:memory_writeback_task`
- HTTP response: `200 {"message_id":"...","status":"enqueued"}`

### Rust route-owner

`52-rust-enqueue-monitor.txt` + `53-rust-enqueue-response.txt` show:

- `LPUSH rust-memory-writeback` + `rust.memory_writeback.execute`
- HTTP response: `200 {"message_id":"...","status":"enqueued"}`

### Expected hybrid boundary after Rust execute

The same Rust monitor capture also shows:

- `LPUSH taskiq` +
  `app.services.rag.writeback:memory_writeback_finalize_task`
- `SETEX memory_writeback:...`
- `PUBLISH writeback_progress:...`

This is the expected hybrid boundary, not unexpected dual-writer evidence:
Rust owns the narrow execute queue for this lane and now closes terminal
skipped/error statuses directly, while Python still owns the out-of-scope
auto-fill/result-shaping follow-up subset.

## Verdict

Pass for the narrow `memory_writeback` candidate-write lane.

This recorded drill proves:

1. `MEMORY_WRITEBACK_API_UPSTREAM` can be flipped and rolled back with a
   gateway-only `--no-deps` control-plane change
2. the narrow Python rollback targets now serve the same probe surface as Rust
3. the execute emitter really changes between Python `taskiq` and Rust
   `rust-memory-writeback`
4. rollback restores the lane to Python without rebuilding `blackbox-api` or
   `blackbox-rust-api`

This recorded drill does **not** prove:

- broad public `/api` route-owner cutover
- storage/artifact ownership handoff
- approved route-owner / rollback-owner artifact status
- full Rust-only `memory_writeback` runtime ownership
- Phase 5 Python retirement
