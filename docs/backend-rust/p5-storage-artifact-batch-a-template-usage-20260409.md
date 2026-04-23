# P5 Batch A template usage guide — 2026-04-09

## Purpose

Explain how to assemble the current Batch A template/stub tree into a future
evidence packet for:

- exports
- backups

This guide is about **how to instantiate templates truthfully**. It does **not**
claim that any live Batch A evidence exists yet.

## What this guide assumes

Before using any template in this tree, keep these truths explicit:

- Phase 5 is still unclosed
- storage/artifact ownership handoff is still unproven
- cleanup-handoff completion is still unproven
- Python retirement is still unproven
- repo-side Rust public export trigger/download contracts may already exist
- shipped exact-match export trigger + download ownership is now Rust while storage/artifact ownership still remains Python

So template instantiation is only allowed as:

- pre-live packet shaping
- dry-run packet assembly
- operator-ready file preparation before a future live attempt

It is **not** itself evidence.

## Current template inputs

Use these sources as the canonical inputs:

### 1. Bundle root + global stop-lines

- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md`

### 2. Shared bundle stubs

- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/pre-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/post-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/summary.template.json`

### 3. Export leaf stubs

- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/published-baseline-status.template.md`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rollback-discoverability/`

### 4. Backup leaf stubs

- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/published-baseline-status.template.md`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rollback-discoverability/`

### 5. Per-class instance metadata stubs

- export-only:
  - `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/run-metadata.template.json`
  - `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/summary.template.json`
- backup-only:
  - `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/run-metadata.template.json`
  - `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/summary.template.json`

For the full tree map, refer to:

- `docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md`

## Two supported assembly modes

### Mode A — Combined Batch A packet

Use this when one future live attempt covers both:

- exports
- backups

Recommended destination root:

- `.omx/artifacts/p5-batch-a-exports-backups-first-live-evidence-<timestamp>/`

In this mode:

- copy the shared bundle stubs
- copy export leaf stubs
- copy backup leaf stubs
- keep the bundle-level `summary.json` shape

### Mode B — Per-class packet

Use this when one future live attempt covers only one class:

- exports only
- backups only

In this mode:

- copy only the relevant leaf stubs
- copy the matching per-class `run-metadata.template.json`
- copy the matching per-class `summary.template.json`

## Suggested assembly sequence

When a future truthful attempt is actually ready, assemble in this order:

1. choose whether the packet is combined or per-class
2. choose the destination root and attempt id
3. copy shared stubs if the packet is combined
4. copy the relevant export/backup leaf stubs
5. copy the relevant per-class metadata stubs if the packet is per-class
6. only then start filling files with exact observations

Do **not** reverse this order by writing summaries first and inventing leaf
evidence later.

## Fill rules

Across every instantiated file:

- write exact observations only
- if a fact is unknown, write `unknown`
- if a result is uncertain, write `uncertain` and explain why
- do not convert placeholders into success claims without evidence
- do not flip `candidate_ready` to `true` until the required live evidence exists
- do not flip `published_baseline_ready` to `true` until the selected artifact worker has a truthful published baseline/rollback pair
- do not flip `ownership_handoff_claimable` to `true` until the handoff is truthfully claimable
- do not treat repo-side public export trigger/download contract presence by itself as live owner-flip proof

## Minimum truthful packet shapes

### Combined packet

Must include:

- shared bundle files
- export leaf captures
- backup leaf captures
- one combined summary

### Export-only packet

Must include:

- export leaf captures
- export-only `run-metadata.json`
- export-only `summary.json`
- export `rust-write-proof/published-baseline-status.md`

### Backup-only packet

Must include:

- backup leaf captures
- backup-only `run-metadata.json`
- backup-only `summary.json`
- backup `rust-write-proof/published-baseline-status.md`

## What must not be inferred from an assembled packet

Even after the files are copied into a destination directory, that still does
**not** imply:

- live Rust write proof exists
- Python stop-writing proof exists
- rollback discoverability after real handoff exists
- external storage sign-off exists
- storage/artifact ownership handoff happened
- cleanup-handoff completion happened
- Phase 5 decommission happened
- Python retirement happened

Copying files is preparation only; only filled files backed by exact runtime
observations can later become evidence. That includes `published-baseline-status.md`: auth-lane-only published rollback pairs remain insufficient until the selected artifact worker has its own truthful released pair / manifest-backed rollback target.

## Non-claims

This guide is:

- **not** live Batch A evidence
- **not** storage/artifact ownership handoff
- **not** cleanup-handoff completion
- **not** Phase 5 decommission
- **not** Python retirement
