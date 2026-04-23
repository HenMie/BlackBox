# P5 Batch A packet examples — 2026-04-09

## Purpose

Show canonical example packet shapes for future Batch A evidence assembly:

- combined exports + backups packet
- export-only packet
- backup-only packet

These examples exist to make the existing template tree easier to use. They do
**not** claim that any live Batch A evidence exists yet.

## Combined Batch A packet example

Recommended destination root:

- `.omx/artifacts/p5-batch-a-exports-backups-first-live-evidence-<timestamp>/`

Example shape:

```text
p5-batch-a-exports-backups-first-live-evidence-<timestamp>/
├── shared/
│   ├── run-metadata.json
│   ├── pre-switch-owner-state.md
│   └── post-switch-owner-state.md
├── exports/
│   ├── rust-write-proof/
│   ├── python-stop-writing-proof/
│   └── rollback-discoverability/
├── backups/
│   ├── rust-write-proof/
│   ├── python-stop-writing-proof/
│   └── rollback-discoverability/
└── summary.json
```

Use this shape when one future live attempt covers both artifact classes.

## Export-only packet example

Recommended destination root:

- `.omx/artifacts/p5-batch-a-export-first-live-evidence-<timestamp>/`

Example shape:

```text
p5-batch-a-export-first-live-evidence-<timestamp>/
├── exports/
│   ├── rust-write-proof/
│   ├── python-stop-writing-proof/
│   └── rollback-discoverability/
├── run-metadata.json
└── summary.json
```

Use this shape when a future live attempt covers only exports.

## Backup-only packet example

Recommended destination root:

- `.omx/artifacts/p5-batch-a-backup-first-live-evidence-<timestamp>/`

Example shape:

```text
p5-batch-a-backup-first-live-evidence-<timestamp>/
├── backups/
│   ├── rust-write-proof/
│   ├── python-stop-writing-proof/
│   └── rollback-discoverability/
├── run-metadata.json
└── summary.json
```

Use this shape when a future live attempt covers only backups.

## Which templates feed each example

### Combined packet

- bundle template:
  - `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md`
- shared bundle stubs
- export leaf stubs
- backup leaf stubs
- combined summary stub

### Export-only packet

- export leaf stubs
- export-only instance metadata stubs

### Backup-only packet

- backup leaf stubs
- backup-only instance metadata stubs

## Example fill rules

Across all three packet shapes:

- copy templates first
- fill with exact observations only
- use `unknown` if a fact is not yet established
- never mark `candidate_ready = true` without real evidence
- never mark `published_baseline_ready = true` while the selected artifact worker still lacks a truthful published baseline/rollback pair
- never mark `ownership_handoff_claimable = true` without truthful handoff proof
- never treat repo-side public export trigger/download contract presence alone as shipped owner-flip proof

## What these examples are not

These examples are:

- not runtime evidence
- not Rust write proof
- not Python stop-writing proof
- not rollback discoverability proof
- not artifact-worker published baseline/rollback proof
- not storage/artifact ownership handoff
- not cleanup-handoff completion
- not Phase 5 decommission
- not Python retirement

## Non-claims

This document is:

- **not** live Batch A evidence
- **not** storage/artifact ownership handoff
- **not** cleanup-handoff completion
- **not** Phase 5 decommission
- **not** Python retirement
