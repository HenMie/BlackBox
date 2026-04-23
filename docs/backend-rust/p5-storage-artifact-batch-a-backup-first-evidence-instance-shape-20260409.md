# P5 Batch A backup first evidence instance shape — 2026-04-09

## Purpose

Freeze the first concrete backup evidence instance template for Batch A.
This document mirrors the export-first instance shape, but for backup archives.

It does **not** claim that the backup evidence exists yet.

## Scope

This instance shape covers backup-only captures for the first live Batch A
attempt.

It does **not** cover:

- export instance details
- restore / uploads / cleanup authority handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement

## Recommended backup evidence tree

- `backups/rust-write-proof/command.txt`
- `backups/rust-write-proof/stdout.txt`
- `backups/rust-write-proof/artifact-path.txt`
- `backups/rust-write-proof/producer-identity.md`
- `backups/rust-write-proof/published-baseline-status.md`
- `backups/rust-write-proof/list-visibility-after-write.json`
- `backups/python-stop-writing-proof/pre-switch-python-producer.md`
- `backups/python-stop-writing-proof/post-switch-artifact-origin.md`
- `backups/python-stop-writing-proof/python-non-emission-check.md`
- `backups/rollback-discoverability/pre-rollback-metadata.json`
- `backups/rollback-discoverability/rollback-command.txt`
- `backups/rollback-discoverability/post-rollback-list.json`
- `backups/rollback-discoverability/post-rollback-read.md`
- `backups/rollback-discoverability/duplicate-or-orphan-check.md`

Concrete companion stubs for this backup-only tree now live under:

- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rollback-discoverability/`

These files remain template-only and do **not** claim backup ownership
handoff, cleanup-handoff completion, Phase 5 decommission, or Python
retirement.

## `shared/run-metadata.json` backup fields

Concrete backup-only metadata stubs for this instance now live under:

- `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/summary.template.json`

These files remain template-only and do **not** claim backup ownership
handoff, cleanup-handoff completion, Phase 5 decommission, or Python
retirement.

The first backup evidence attempt should include at least:

```json
{
  "attempt_id": "batch-a-backup-first-live-evidence-<timestamp>",
  "timestamp_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "artifact_classes": ["backups"],
  "current_owner_truth": "split: exact-match public POST /api/v1/data/backup plus candidate_write cron producer delegation can land on Rust; backup archive discoverability/storage/cleanup remain python",
  "target_owner_truth": "rust",
  "rollback_target_truth": "python",
  "scope_note": "First backup-only live evidence attempt for Batch A",
  "non_claims": [
    "not cleanup-handoff completion",
    "not storage/artifact ownership handoff",
    "not Phase 5 decommission",
    "not Python retirement"
  ]
}
```

## `artifact-path.txt` instance requirements

This file should answer one question only:

- what exact backup archive path was produced during the attempt?

Expected content shape:

```text
storage/backups/<user_id>/<backup_name>.tar.gz
```

Minimum companion facts that must be recoverable elsewhere in the bundle:

- producing command
- producer identity
- timestamp
- whether Python also produced the archive

## `producer-identity.md` instance requirements

This file should minimally contain:

- attempted producer runtime/service name
- attempted codepath or entrypoint
- why this path is considered Rust-side for the attempt
- what remains unproven after this capture

Recommended headings:

```markdown
# Producer identity

- Attempted runtime/service:
- Attempted entrypoint/codepath:
- Why this counts as Rust-side candidate write evidence:
- What this does not prove yet:
```

## `published-baseline-status.md` instance requirements

This file should minimally capture:

- selected artifact worker identity (`blackbox-rust-backup-worker`)
- whether a truthful released pair / manifest-backed rollback target exists
- why any current published pair is sufficient or insufficient
- what still remains unproven even if repo-local live proof exists

## `post-rollback-list.json` instance requirements

This file should minimally capture:

- backup archive path
- rollback target identity
- list success / failure status
- visibility result after rollback

Recommended field shape:

```json
{
  "rollback_target": "python",
  "artifact_path": "storage/backups/<user_id>/<backup_name>.tar.gz",
  "list_status": "success",
  "visible_after_rollback": true,
  "notes": "..."
}
```

## `summary.json` backup instance schema

For a backup-only attempt, the minimum shape should be:

```json
{
  "attempt_scope": "batch-a-backup-first-live-evidence",
  "artifact_class": "backups",
  "rust_write_proof_ready": false,
  "published_baseline_ready": false,
  "python_stop_writing_ready": false,
  "rollback_target_explicit": true,
  "rollback_discoverability_ready": false,
  "external_signoff_ready": false,
  "candidate_ready": false,
  "ownership_handoff_claimable": false,
  "shared_blockers_remaining": [
    "new_owner_writes_every_artifact_class",
    "artifact_worker_published_baseline_rollback_target",
    "old_owner_stops_creating_new_artifacts",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict"
  ],
  "notes": [
    "shape frozen before live backup evidence exists"
  ],
  "non_claims": [
    "not cleanup-handoff completion",
    "not storage/artifact ownership handoff",
    "not Phase 5 decommission",
    "not Python retirement"
  ]
}
```

## Candidate-ready gate for this instance

This backup instance must keep `candidate_ready = false` and `ownership_handoff_claimable = false` unless all are true:

- `artifact-path.txt` points to a real Rust-produced backup archive
- `producer-identity.md` supports Rust-side write attribution
- `published-baseline-status.md` shows a truthful published baseline/rollback pair for `blackbox-rust-backup-worker`
- Python non-emission is captured
- rollback list/read evidence succeeds after a real handoff
- external sign-off no longer blocks the claimed transfer

## What still does not count

Even with this instance template frozen, the following still do **not** count as
backup handoff proof:

- public-read GET success only
- mixed old/new compatibility drill only
- docs-only owner changes
- artifact path without producer identity
- rollback list success without prior Rust write proof

## Non-claims

This document is:

- **not** live backup evidence itself
- **not** Rust write proof itself
- **not** Python stop-writing proof itself
- **not** rollback discoverability proof itself
- **not** backup ownership handoff
- **not** cleanup-handoff completion
- **not** storage/artifact ownership handoff
- **not** Phase 5 decommission
- **not** Python retirement
