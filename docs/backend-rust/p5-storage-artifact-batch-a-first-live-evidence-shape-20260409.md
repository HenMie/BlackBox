# P5 Batch A first live evidence shape — exports + backups — 2026-04-09

## Purpose

Define the first truthful live evidence bundle shape for Batch A:

- exports
- backups

This document does **not** claim the evidence already exists. It freezes what
must be captured when the first real Batch A live handoff proof attempt is
performed.

## Evidence bundle root

Recommended root:

- `.omx/artifacts/p5-batch-a-exports-backups-first-live-evidence-<timestamp>/`

Recommended tree:

- `exports/`
- `backups/`
- `rollback/`
- `shared/`
- `summary.json`

## Shared capture requirements

The first live evidence attempt should capture these shared files before any
owner-transfer claim is discussed:

### `shared/run-metadata.json`

Must include:

- `attempt_id`
- `timestamp_utc`
- `artifact_classes` = `["exports", "backups"]`
- `current_owner_truth` = `split: exact-match public POST /api/v1/data/export + GET /api/v1/data/export/{job_id}/download ingress = rust; backup exact-match public POST /api/v1/data/backup plus candidate_write cron producer delegation can land on Rust; export archive discoverability/storage/cleanup + backup archive discoverability/storage/cleanup remain python`
- `target_owner_truth` = `rust`
- `rollback_target_truth` = `python`
- `scope_note`
- `non_claims`

### `shared/pre-switch-owner-state.md`

Must record:

- current manifest / blocker references
- current Python write owner truth
- current repo-side Rust export trigger/download contract truth
- current shipped split export trigger/download owner truth
- current Python cleanup owner truth
- exact rollback target before switch

### `shared/post-switch-owner-state.md`

Must record:

- selected Rust write path under test
- whether Python still emitted any artifact for the selected class
- exact unresolved blockers still open after the attempt

## Export evidence shape

### `exports/rust-write-proof/`

Expected captures:

1. `command.txt`
   - exact export-trigger command or operator action
   - repo-side public Rust trigger/download contract presence alone is not enough
2. `stdout.txt`
   - command output
3. `artifact-path.txt`
   - final produced path under `storage/exports/<user_id>/...`
4. `producer-identity.md`
   - codepath / service / owner identity used to produce the export
5. `published-baseline-status.md`
   - truthful released pair / manifest-backed rollback target status for `blackbox-rust-export-worker`
6. `list-visibility-after-write.json`
   - post-write discoverability snapshot

### `exports/python-stop-writing-proof/`

Expected captures:

1. `pre-switch-python-producer.md`
2. `post-switch-artifact-origin.md`
3. `python-non-emission-check.md`

The key question this folder must answer:

- did Python create the new export artifact after the selected switch?

### `exports/rollback-discoverability/`

Expected captures:

1. `pre-rollback-metadata.json`
2. `rollback-command.txt`
3. `post-rollback-list.json`
4. `post-rollback-read.md`
5. `duplicate-or-orphan-check.md`

The key question this folder must answer:

- after rollback to Python, can Python still discover and read the Rust-produced
  export artifact without duplicate deletion or visibility orphaning?

## Backup evidence shape

### `backups/rust-write-proof/`

Expected captures:

1. `command.txt`
2. `stdout.txt`
3. `artifact-path.txt`
   - final produced path under `storage/backups/<user_id>/...`
4. `producer-identity.md`
5. `published-baseline-status.md`
6. `list-visibility-after-write.json`

### `backups/python-stop-writing-proof/`

Expected captures:

1. `pre-switch-python-producer.md`
2. `post-switch-artifact-origin.md`
3. `python-non-emission-check.md`

The key question this folder must answer:

- did Python create the new backup archive after the selected switch?

### `backups/rollback-discoverability/`

Expected captures:

1. `pre-rollback-metadata.json`
2. `rollback-command.txt`
3. `post-rollback-list.json`
4. `post-rollback-read.md`
5. `duplicate-or-orphan-check.md`

The key question this folder must answer:

- after rollback to Python, can Python still discover the Rust-produced backup
  archive and use it without archive visibility drift or duplicate cleanup?

## Summary shape

### `summary.json`

Must include, per artifact class:

- `rust_write_proof_ready`
- `published_baseline_ready`
- `python_stop_writing_ready`
- `rollback_target_explicit`
- `rollback_discoverability_ready`
- `external_signoff_ready`
- `candidate_ready`
- `ownership_handoff_claimable`
- `notes`

And top-level:

- `attempt_scope`
- `shared_blockers_remaining`
- `cleanup_gate_still_outside_batch_a`
- `non_claims`

## Candidate-ready rule

This first live evidence shape should be considered sufficient only if:

- both exports and backups have all required folders populated
- the populated captures answer the key ownership questions
- `summary.json` still reports blocker truth honestly
- `published_baseline_ready = false` until the selected artifact worker has a truthful published baseline/rollback pair
- `ownership_handoff_claimable = false` until the handoff is truthfully claimable
- any missing field results in `candidate_ready = false`

## What still does not count

Even after this bundle shape is frozen, the following still do **not** count as
Batch A handoff proof by themselves:

- mixed old/new compatibility drill
- narrow backup public-read rollback drill
- repo-side public Rust export trigger/download contract presence alone
- route-owner hybrid row alone
- docs-only owner updates
- scaffold-only archive generation

## Non-claims

This document is:

- **not** live evidence itself
- **not** Rust write proof itself
- **not** Python stop-writing proof itself
- **not** rollback discoverability proof itself
- **not** storage/artifact ownership handoff
- **not** Phase 5 decommission
- **not** Python retirement
