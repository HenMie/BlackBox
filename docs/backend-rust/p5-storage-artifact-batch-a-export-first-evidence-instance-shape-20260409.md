# P5 Batch A export first evidence instance shape — 2026-04-09

## Purpose

Freeze the first concrete export evidence instance template for Batch A.
This document sits one layer below the generic Batch A evidence shape and
defines what the first export-focused live evidence attempt must look like.

It does **not** claim that the export evidence exists yet.

## Scope

This instance shape covers export-only captures for the first live Batch A
attempt.

It does **not** cover:

- backup instance details
- restore / uploads / cleanup authority handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement

## Recommended export evidence tree

- `exports/rust-write-proof/command.txt`
- `exports/rust-write-proof/stdout.txt`
- `exports/rust-write-proof/artifact-path.txt`
- `exports/rust-write-proof/producer-identity.md`
- `exports/rust-write-proof/published-baseline-status.md`
- `exports/rust-write-proof/list-visibility-after-write.json`
- `exports/python-stop-writing-proof/pre-switch-python-producer.md`
- `exports/python-stop-writing-proof/post-switch-artifact-origin.md`
- `exports/python-stop-writing-proof/python-non-emission-check.md`
- `exports/rollback-discoverability/pre-rollback-metadata.json`
- `exports/rollback-discoverability/rollback-command.txt`
- `exports/rollback-discoverability/post-rollback-list.json`
- `exports/rollback-discoverability/post-rollback-read.md`
- `exports/rollback-discoverability/duplicate-or-orphan-check.md`

Concrete companion stubs for this export-only tree now live under:

- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/python-stop-writing-proof/`
- `docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409/exports/rollback-discoverability/`

These files remain template-only and do **not** claim export ownership
handoff, cleanup-handoff completion, Phase 5 decommission, or Python
retirement.

## `shared/run-metadata.json` export fields

Concrete export-only metadata stubs for this instance now live under:

- `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/run-metadata.template.json`
- `docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409/summary.template.json`

These files remain template-only and do **not** claim export ownership
handoff, cleanup-handoff completion, Phase 5 decommission, or Python
retirement.

The first export evidence attempt should include at least:

```json
{
  "attempt_id": "batch-a-export-first-live-evidence-<timestamp>",
  "timestamp_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "artifact_classes": ["exports"],
  "current_owner_truth": "split: exact-match public POST /api/v1/data/export + GET /api/v1/data/export/{job_id}/download ingress = rust; export archive discoverability/storage/cleanup = python",
  "target_owner_truth": "rust",
  "rollback_target_truth": "python",
  "scope_note": "First export-only live evidence attempt for Batch A",
  "non_claims": [
    "not cleanup-handoff completion",
    "not storage/artifact ownership handoff",
    "not Phase 5 decommission",
    "not Python retirement"
  ]
}
```

The accompanying export attempt notes must also keep this repo truth explicit:

- repo-side Rust public `POST /api/v1/data/export` contract exists
- repo-side Rust public `GET /api/v1/data/export/{job_id}/download` contract exists
- shipped export ownership is already a narrow split: exact-match trigger + download ingress can now land on Rust, while archive write/discoverability/storage/cleanup still remain Python until real handoff proof exists

## `artifact-path.txt` instance requirements

This file should answer one question only:

- what exact export artifact path was produced during the attempt?

Expected content shape:

```text
storage/exports/<user_id>/<job_id>.tar.gz
```

Minimum companion facts that must be recoverable elsewhere in the bundle:

- producing command
- producer identity
- timestamp
- whether Python also produced the artifact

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

- selected artifact worker identity (`blackbox-rust-export-worker`)
- whether a truthful released pair / manifest-backed rollback target exists
- why any current published pair is sufficient or insufficient
- what still remains unproven even if repo-local live proof exists

## `post-rollback-list.json` instance requirements

This file should minimally capture:

- export artifact id or path
- rollback target identity
- list success / failure status
- visibility result after rollback

Recommended field shape:

```json
{
  "rollback_target": "python",
  "artifact_path": "storage/exports/<user_id>/<job_id>.tar.gz",
  "list_status": "success",
  "visible_after_rollback": true,
  "notes": "..."
}
```

## `summary.json` export instance schema

For an export-only attempt, the minimum shape should be:

```json
{
  "attempt_scope": "batch-a-export-first-live-evidence",
  "artifact_class": "exports",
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
    "shape frozen before live export evidence exists"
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

This export instance must keep `candidate_ready = false` and `ownership_handoff_claimable = false` unless all are true:

- `artifact-path.txt` points to a real Rust-produced export artifact
- `producer-identity.md` supports Rust-side write attribution
- `published-baseline-status.md` shows a truthful published baseline/rollback pair for `blackbox-rust-export-worker`
- Python non-emission is captured
- rollback list/read evidence succeeds after a real handoff
- external sign-off no longer blocks the claimed transfer

## What still does not count

Even with this instance template frozen, the following still do **not** count as
export handoff proof:

- public-read GET success only
- repo-side public trigger/download contract presence only
- mixed old/new compatibility drill only
- docs-only owner changes
- artifact path without producer identity
- rollback list success without prior Rust write proof

## Non-claims

This document is:

- **not** live export evidence itself
- **not** Rust write proof itself
- **not** Python stop-writing proof itself
- **not** rollback discoverability proof itself
- **not** export ownership handoff
- **not** cleanup-handoff completion
- **not** storage/artifact ownership handoff
- **not** Phase 5 decommission
- **not** Python retirement
