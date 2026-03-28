# Chat message stream rollback drill record — 2026-03-28

Status: recorded live rollback drill for the narrow `chat_message_stream`
candidate-write lane only
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`
Artifact bundle:
`.omx/artifacts/backend-rust-chat-message-stream-rollback-drill-20260328T185915Z/`

## Scope and hard stop line

This drill covers only the narrow `chat_message_stream` candidate-write
internals selected by `CHAT_API_UPSTREAM`:

- `/_internal/candidate-write/message-start`
- `/_internal/candidate-write/message-content`
- `/_internal/candidate-write/chat-finalize`

It does **not** approve:

- broad public `/api` cutover
- storage/artifact ownership transfer
- approved route-owner / rollback-owner sign-off
- Phase 5 Python retirement

The public `/api/v1/conversations` SSE surface, stream ordering contract,
user-visible event envelope, and broader chat route ownership remain
Python-owned. This drill also intentionally used `memory_writeback: null`, so
it does not add any new proof about writeback queue-emitter behavior.

## Baseline

- baseline upstream:
  `blackbox-rust-api:8080`
  (`original-chat-upstream.txt`)
- baseline gateway env:
  `CHAT_API_UPSTREAM=blackbox-rust-api:8080`
  (`00-baseline.txt`)
- seeded live context (`05-seed-context.txt`):
  - one drill-only character
  - one drill-only conversation
  - one user root message acting as `parent_id`
- baseline probes:
  - `message-start` returned `200 application/json` and inserted a real
    assistant message row (`10-rust-baseline-message-start.txt`)
  - `message-content` returned `200 application/json` and updated
    `content` / `thinking` / `metadata.source`
    (`10-rust-baseline-message-content.txt`)
  - `chat-finalize` returned `200 application/json`, updated the final message
    fields, and recorded a real `token_usage_ledger` row for
    `chat-rust-drill-finalize-baseline`
    (`10-rust-baseline-chat-finalize.txt`)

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
  `CHAT_API_UPSTREAM=blackbox-api:8000`
  (`20-rollback-to-python-nodeps.txt`)
- Rust restore target:
  `CHAT_API_UPSTREAM=blackbox-rust-api:8080`
  (`30-restore-to-rust-nodeps.txt`)

## Container-id evidence

Only `blackbox-gateway` changed container id across the recorded rollback and
restore:

| service | baseline | after Python rollback | after Rust restore |
| --- | --- | --- | --- |
| `blackbox-gateway` | `8b90b0ce...` | `a87d4fed...` | `ea4ae163...` |
| `blackbox-api` | `9bdfed4b...` | `9bdfed4b...` | `9bdfed4b...` |
| `blackbox-rust-api` | `07f1409f...` | `07f1409f...` | `07f1409f...` |
| `blackbox-frontend` | `5132c692...` | `5132c692...` | `5132c692...` |

`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed
throughout the control-plane change. Both the rollback and the restore
returned gateway health to `healthy` on the sixth observed poll.

## Write-path proof

### Rust route-owner baseline

The Rust baseline artifacts show:

- `message-start` created assistant message
  `f79674b6-0997-4426-8f17-20bd4a3f6e94`
- `message-content` persisted
  `rust-baseline content body` /
  `rust-baseline thinking body` /
  `rust-baseline-content`
- `chat-finalize` persisted
  `rust-baseline finalized answer` /
  `rust-baseline finalized thinking` /
  `rust-baseline-finalize`
- `chat-finalize` also wrote a real `token_usage_ledger` row for
  `chat-rust-drill-finalize-baseline`

### Python rollback target

The Python rollback artifacts show:

- `message-start` created assistant message
  `1aade21f-54f5-4a7c-8a66-b76e9c04a54e`
- `message-content` persisted
  `python-rollback content body` /
  `python-rollback thinking body` /
  `python-rollback-content`
- `chat-finalize` persisted
  `python-rollback finalized answer` /
  `python-rollback finalized thinking` /
  `python-rollback-finalize`
- `chat-finalize` also wrote a real `token_usage_ledger` row for
  `chat-python-drill-finalize-rollback`

### Rust restore target

The Rust restore artifacts show:

- `message-start` created assistant message
  `72488b2f-46d3-4ee0-83cc-0926f850f2bc`
- `message-content` persisted
  `rust-restored content body` /
  `rust-restored thinking body` /
  `rust-restored-content`
- `chat-finalize` persisted
  `rust-restored finalized answer` /
  `rust-restored finalized thinking` /
  `rust-restored-finalize`
- `chat-finalize` also wrote a real `token_usage_ledger` row for
  `chat-rust-drill-finalize-restored`

## Verdict

Pass for the narrow `chat_message_stream` candidate-write lane.

This recorded drill proves:

1. `CHAT_API_UPSTREAM` can be switched between Rust and Python with a
   gateway-only `--no-deps` control-plane change
2. both sides now serve the same narrow write-producing internals for
   assistant message creation, content persistence, and finalize persistence
3. the finalize path also performs a real `token_usage_ledger` write during
   the drill on both sides
4. rollback to Python and restore to Rust both work without rebuilding
   `blackbox-api` or `blackbox-rust-api`

This recorded drill does **not** prove:

- public `/api/v1/conversations` route-owner cutover
- full SSE event-ordering or stream-envelope parity proof
- storage/artifact ownership handoff
- approved route-owner / rollback-owner artifact status
- Phase 5 Python retirement
