# P5 Batch A template tree index — 2026-04-09

## Purpose

Index the current Batch A template/stub tree for:

- exports
- backups

This document exists so a future live Batch A evidence run can assemble one
canonical packet from fixed template paths instead of reconstructing the tree
from multiple planning docs.

It does **not** claim that any live Batch A evidence exists yet.

## Current template roots

### Bundle-level root

- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md`

Use this file for:

- bundle root naming
- shared tree layout
- export/backups leaf subtree layout
- global stop-lines

### Shared bundle stubs

- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/pre-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/post-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/summary.template.json`

Use these files for:

- bundle-level shared metadata
- pre/post switch shared observations
- two-class summary state

### Export leaf stubs

- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/published-baseline-status.template.md`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rollback-discoverability/`

Use these files for:

- export leaf captures beneath a real or future export attempt

### Backup leaf stubs

- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/published-baseline-status.template.md`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rollback-discoverability/`

Use these files for:

- backup leaf captures beneath a real or future backup attempt

### Export-only instance metadata stubs

- `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/summary.template.json`

Use these files for:

- export-only packet assembly
- export-only review or dry-run shaping before a combined two-class packet

### Backup-only instance metadata stubs

- `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409/summary.template.json`

Use these files for:

- backup-only packet assembly
- backup-only review or dry-run shaping before a combined two-class packet

## Suggested instantiation order

When a future live Batch A attempt actually exists, instantiate in this order:

1. choose bundle root from the bundle template
2. copy shared bundle stubs
3. copy export leaf stubs if export evidence is in scope
4. copy backup leaf stubs if backup evidence is in scope
5. if a per-class export packet is needed, copy export-only instance metadata stubs
6. if a per-class backup packet is needed, copy backup-only instance metadata stubs
7. populate files with exact observations only

## Canonical fill rules

Across every template/stub in this tree:

- write exact observations, not projected success
- if a fact is unknown, write `unknown`
- keep `candidate_ready = false` until live evidence proves otherwise
- keep `published_baseline_ready = false` until the selected artifact worker has a truthful published baseline/rollback pair
- keep `ownership_handoff_claimable = false` until the handoff is truthfully claimable
- keep `non_claims` explicit and mechanically stable
- keep repo-side public export trigger/download contract presence below shipped owner-flip claims

## What this tree still does not provide

Even with this index in place, the repo still does **not** have:

- live Rust write proof for exports
- live Rust write proof for backups
- Python stop-writing proof after a real owner switch
- rollback discoverability proof after a real handoff
- external storage sign-off for the claimed transfer
- storage/artifact ownership handoff
- cleanup-handoff completion
- Phase 5 decommission
- Python retirement

## Non-claims

This index is:

- **not** live Batch A evidence
- **not** storage/artifact ownership handoff
- **not** cleanup-handoff completion
- **not** Phase 5 decommission
- **not** Python retirement
