# P5 Batch A live evidence bundle template — 2026-04-09

Status: template only (not executed evidence)

## Purpose

Provide a reusable artifact template for the first truthful Batch A live
evidence capture.

This template is for:

- exports
- backups

It does **not** prove storage/artifact ownership handoff, cleanup-handoff,
Phase 5 decommission, or Python retirement.

## Bundle root

Recommended root:

- `.omx/artifacts/p5-batch-a-exports-backups-first-live-evidence-<timestamp>/`

## Suggested tree

```text
p5-batch-a-exports-backups-first-live-evidence-<timestamp>/
├── shared/
│   ├── run-metadata.json
│   ├── pre-switch-owner-state.md
│   └── post-switch-owner-state.md
├── exports/
│   ├── rust-write-proof/
│   │   ├── command.txt
│   │   ├── stdout.txt
│   │   ├── artifact-path.txt
│   │   ├── producer-identity.md
│   │   ├── published-baseline-status.md
│   │   └── list-visibility-after-write.json
│   ├── python-stop-writing-proof/
│   │   ├── pre-switch-python-producer.md
│   │   ├── post-switch-artifact-origin.md
│   │   └── python-non-emission-check.md
│   └── rollback-discoverability/
│       ├── pre-rollback-metadata.json
│       ├── rollback-command.txt
│       ├── post-rollback-list.json
│       ├── post-rollback-read.md
│       └── duplicate-or-orphan-check.md
├── backups/
│   ├── rust-write-proof/
│   │   ├── command.txt
│   │   ├── stdout.txt
│   │   ├── artifact-path.txt
│   │   ├── producer-identity.md
│   │   ├── published-baseline-status.md
│   │   └── list-visibility-after-write.json
│   ├── python-stop-writing-proof/
│   │   ├── pre-switch-python-producer.md
│   │   ├── post-switch-artifact-origin.md
│   │   └── python-non-emission-check.md
│   └── rollback-discoverability/
│       ├── pre-rollback-metadata.json
│       ├── rollback-command.txt
│       ├── post-rollback-list.json
│       ├── post-rollback-read.md
│       └── duplicate-or-orphan-check.md
└── summary.json
```

## Shared templates

Concrete companion stub files for the shared bundle layer now live under:

- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/pre-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/shared/post-switch-owner-state.template.md`
- `docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409/summary.template.json`

These files remain template-only and do **not** upgrade Batch A to live
evidence, cleanup-handoff completion, or ownership handoff.

### `shared/run-metadata.json`

```json
{
  "attempt_id": "p5-batch-a-exports-backups-first-live-evidence-<timestamp>",
  "timestamp_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "artifact_classes": ["exports", "backups"],
  "current_owner_truth": "split: exact-match public POST /api/v1/data/export + GET /api/v1/data/export/{job_id}/download ingress = rust; backup exact-match public POST /api/v1/data/backup plus candidate_write cron producer delegation can land on Rust; export archive discoverability/storage/cleanup + backup archive discoverability/storage/cleanup remain python",
  "target_owner_truth": "rust",
  "rollback_target_truth": "python",
  "scope_note": "First Batch A live evidence attempt for exports and backups",
  "non_claims": [
    "not cleanup-handoff completion",
    "not storage/artifact ownership handoff",
    "not Phase 5 decommission",
    "not Python retirement"
  ]
}
```

### `shared/pre-switch-owner-state.md`

```markdown
# Pre-switch owner state

- Current write owner truth:
- Current repo-side Rust export trigger/download contract truth:
- Current shipped split export trigger/download owner truth:
- Current cleanup owner truth:
- Current rollback target:
- Grounding references:
- What is still blocked before this attempt:
```

### `shared/post-switch-owner-state.md`

```markdown
# Post-switch owner state

- Selected Rust write path under test:
- Did Python still emit any artifact for exports:
- Did Python still emit any artifact for backups:
- Remaining blockers after this attempt:
- What this attempt does not prove yet:
```

## Export/backup leaf templates

Concrete companion export leaf stubs now live under:

- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rollback-discoverability/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409/backups/rollback-discoverability/`

These files remain template-only and do **not** upgrade Batch A to live
evidence, cleanup-handoff completion, or ownership handoff.

For every leaf file below, the template rule is simple:

- record exact command or exact observed output
- avoid future-tense claims
- if unknown, write `unknown` rather than implying success

### `command.txt`

```text
<exact command or operator action>
```

### `stdout.txt`

```text
<verbatim stdout/stderr or operator transcript>
```

### `artifact-path.txt`

```text
storage/<exports-or-backups>/<user_id>/<artifact-name>.tar.gz
```

### `producer-identity.md`

```markdown
# Producer identity

- Attempted runtime/service:
- Attempted entrypoint/codepath:
- Why this counts as Rust-side candidate write evidence:
- What this does not prove yet:
```

### `published-baseline-status.md`

```markdown
# Published baseline / rollback target status

- Target artifact worker:
- Current truthful published baseline/rollback pair:
- Why current published state is or is not sufficient:
- What this does not prove yet:
```

### `list-visibility-after-write.json`

```json
{
  "artifact_path": "storage/<class>/<user_id>/<artifact-name>.tar.gz",
  "visible_after_write": false,
  "notes": "fill with exact observation"
}
```

### `pre-switch-python-producer.md`

```markdown
# Pre-switch Python producer

- Python producer path:
- Why it is currently authoritative:
- Baseline observation captured at:
```

### `post-switch-artifact-origin.md`

```markdown
# Post-switch artifact origin

- Observed artifact:
- Observed producer:
- Why this suggests Rust-side or Python-side origin:
- Remaining ambiguity:
```

### `python-non-emission-check.md`

```markdown
# Python non-emission check

- Was a new artifact emitted by Python after switch:
- Exact supporting observation:
- If uncertain, write uncertain and explain why:
```

### `pre-rollback-metadata.json`

```json
{
  "artifact_path": "storage/<class>/<user_id>/<artifact-name>.tar.gz",
  "metadata_snapshot": "fill with exact observation",
  "notes": "..."
}
```

### `rollback-command.txt`

```text
<exact rollback command or operator-ready step list>
```

### `post-rollback-list.json`

```json
{
  "rollback_target": "python",
  "artifact_path": "storage/<class>/<user_id>/<artifact-name>.tar.gz",
  "list_status": "unknown",
  "visible_after_rollback": false,
  "notes": "fill with exact observation"
}
```

### `post-rollback-read.md`

```markdown
# Post-rollback read result

- Read/list result:
- Exact target used:
- Notes:
```

### `duplicate-or-orphan-check.md`

```markdown
# Duplicate or orphan check

- Duplicate deletion observed:
- Visibility orphan observed:
- Exact supporting observation:
```

## `summary.json` template

```json
{
  "attempt_scope": "p5-batch-a-exports-backups-first-live-evidence",
  "exports": {
    "rust_write_proof_ready": false,
    "published_baseline_ready": false,
    "python_stop_writing_ready": false,
    "rollback_target_explicit": true,
    "rollback_discoverability_ready": false,
    "external_signoff_ready": false,
    "candidate_ready": false,
    "ownership_handoff_claimable": false,
    "notes": []
  },
  "backups": {
    "rust_write_proof_ready": false,
    "published_baseline_ready": false,
    "python_stop_writing_ready": false,
    "rollback_target_explicit": true,
    "rollback_discoverability_ready": false,
    "external_signoff_ready": false,
    "candidate_ready": false,
    "ownership_handoff_claimable": false,
    "notes": []
  },
  "shared_blockers_remaining": [
    "new_owner_writes_every_artifact_class",
    "old_owner_stops_creating_new_artifacts",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict"
  ],
  "cleanup_gate_still_outside_batch_a": true,
  "non_claims": [
    "not cleanup-handoff completion",
    "not storage/artifact ownership handoff",
    "not Phase 5 decommission",
    "not Python retirement"
  ]
}
```

## Stop-lines

This template does **not** allow the following to be narrated as completion:

- mixed old/new compatibility drill alone
- narrow public-read rollback drill alone
- repo-side public Rust export trigger/download contract presence alone
- any cleanup-handoff narration derived from this template alone
- artifact existence without producer attribution
- rollback list success without prior Rust write proof
- any handoff claim that treats the already-landed published baseline / rollback pair as sufficient without separate shipped-path write / stop-writing / real-handoff rollback proof
- any handoff claim while `ownership_handoff_claimable = false`

## Completion note

This template becomes useful only after a future live attempt populates it with
real observations.
