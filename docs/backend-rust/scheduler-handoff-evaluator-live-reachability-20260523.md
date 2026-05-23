# Scheduler handoff evaluator live reachability — 2026-05-23 Rust API refresh

Status: recorded live reachability evidence for the Rust scheduler handoff
evaluator only; not scheduler ownership handoff
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records a live `blackbox-rust-drill` Rust API refresh that made
`/_internal/candidate-write/scheduler/handoff/evaluate` reachable from the
Python API container via the internal `blackbox-rust-api:8080` service name.

It does **not** approve or prove:

- scheduler ownership transfer
- backup/moments/diary cron ownership handoff
- Python old-emitter shutdown
- no-dual-scheduler production observation
- backup artifact ownership handoff
- moments/diary auto-generation ownership transfer
- Phase 5 decommission
- Python retirement

## Pre-refresh blocker

Before the refresh, the same live Rust API service answered runtime state but
returned `404` for the scheduler handoff evaluator:

```text
GET  http://blackbox-rust-api:8080/_internal/runtime-state
STATUS 200
runtime_mode=candidate_write

POST http://blackbox-rust-api:8080/_internal/candidate-write/scheduler/handoff/evaluate
STATUS 404
```

The live container image at that point was the older
`sha256:e2b8a8379192e7db513df9affbf7b03dcf76c01cc12bed651237666bcca27508`
image, with `org.opencontainers.image.version=0.2.13` labels. Source inspection
already showed the route registered in `rust/crates/api-shell/src/app.rs`, so
the blocker was a stale live Rust API container/image, not missing source code
or a global API outage.

## Refresh commands

```bash
BLACKBOX_ENV_FILE=/tmp/blackbox-rust-drill.env \
  docker compose -p blackbox-rust-drill build blackbox-rust-api

BLACKBOX_ENV_FILE=/tmp/blackbox-rust-drill.env \
  docker compose -p blackbox-rust-drill up -d --no-deps blackbox-rust-api
```

After the recreate, the live Rust API container used:

```text
container=blackbox-rust-drill-blackbox-rust-api-1
image=sha256:09de9bfbaee50f3b47b99ef094e9aba9a0736863a4b9bbadc91f51f64ac1fe3e
health=healthy
```

## Observed live evaluator result

Probe path from the live Python API container:

```text
container=blackbox-rust-drill-blackbox-api-1
POST http://blackbox-rust-api:8080/_internal/candidate-write/scheduler/handoff/evaluate
STATUS 200
```

The request intentionally included the live duplicate-suppression evidence but
left Python old-emitter shutdown and no-dual-scheduler evidence incomplete. The
Rust evaluator returned:

```json
{
  "domain": "backup_cron",
  "scheduler_handoff_evidence_ready": false,
  "owner_flip_decision": {
    "domain": "backup_cron",
    "rust_scheduler_owner_flip_allowed": false,
    "missing_evidence": [
      "Python old-emitter shutdown proof is missing",
      "no-dual-scheduler evidence is missing"
    ],
    "current_owner": "python TaskIQ scheduler / Python cron emitter lane"
  }
}
```

The full response also returned the scheduler handoff stop line, preserving the
boundary that this evaluator is decision evidence only and does not acquire
production cron locks, dispatch scheduled jobs, replace Python TaskIQ scheduler,
disable Python emitters, transfer scheduler ownership, transfer artifact or
auto-generation ownership, or retire Python.

## Verdict

Pass for live scheduler handoff evaluator reachability only.

This recorded field evidence proves:

1. the current live `blackbox-rust-drill` Rust API can be refreshed to expose
   the current scheduler handoff evaluator route
2. the route is reachable from the live Python API container through
   `blackbox-rust-api:8080`
3. the evaluator correctly keeps `scheduler_handoff_evidence_ready=false` when
   old-emitter shutdown and no-dual-scheduler evidence are missing

This recorded field evidence does **not** prove:

- old-emitter shutdown
- no-dual-scheduler production observation
- backup cron ownership handoff
- moments cron ownership handoff
- diary cron ownership handoff
- scheduler ownership transfer
- backup artifact ownership handoff
- moments/diary auto-generation ownership transfer
- Python retirement
