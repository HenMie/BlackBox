# Backup-creation cron live candidate-start evidence — 2026-05-23 Rust candidate_write refresh

Status: recorded live candidate-start evidence for Rust backup cron only; not cron ownership handoff
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records a live `blackbox-rust-drill` refresh that rebuilt the
`blackbox-api` container from the current workspace, then exercised the Rust
candidate-write backup-start path against the live Rust API shell.

It does **not** approve or prove:

- backup cron ownership handoff
- scheduler ownership transfer
- backup artifact ownership handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement

## Live refresh environment

- compose project: `blackbox-rust-drill`
- live stack status: all services healthy before the refresh
- rebuilt service: `blackbox-api`
- exec env overrides:
  - `RUST_RUNTIME_MODE=candidate_write`
  - `BACKUP_READ_API_UPSTREAM=http://blackbox-rust-api:8080`
  - `RUST_CANDIDATE_WRITE_BASE_URL=http://blackbox-rust-api:8080`

The live dev DB initially had no users, so the drill created a temporary user
row, exercised the candidate-start path, and then cleaned up the temp user and
the created async job.

## Observed results

Live `create_candidate_backup_start(...)` returned:

```json
{"job_id":"dc9196d6-c824-45d0-8108-c1b5772daba7","status":"pending","target_date":"2026-05-23"}
```

Observed temp user row:

```text
0a298c9a-b4de-462c-978b-8c2cbda8b426
```

The temp async job and temp user were deleted after the proof.

## Verdict

Pass for live Rust candidate-start evidence only.

This recorded field evidence proves:

1. the current `blackbox-rust-drill` stack can be refreshed so
   `blackbox-api` exposes the current `create_candidate_backup_start`
   implementation
2. the live Rust candidate-write backup-start path returns a pending job
   response
3. the live path is reachable with the current candidate-write env contract

This recorded field evidence does **not** prove:

- backup cron ownership handoff
- scheduler ownership transfer
- backup artifact ownership handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement
