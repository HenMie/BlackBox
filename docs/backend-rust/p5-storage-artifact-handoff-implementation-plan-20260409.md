# P5 storage / artifact ownership handoff implementation plan — 2026-04-09

## Purpose

Turn the current Phase E / P5 blocker truth into an executable implementation board.
This plan does **not** claim that Phase 5 is complete. It exists to separate:

- repo-side work that can be completed now,
- live handoff work that needs runtime evidence,
- external review / sign-off work that cannot be faked in-repo.

## Current truth

P5 remains blocked. The repo currently records these exact remaining gates:

1. `new_owner_writes_every_artifact_class`
2. `old_owner_stops_creating_new_artifacts`
3. `old_cleanup_path_disabled`
4. `rollback_discoverability_after_real_handoff`
5. `external_storage_signoff_verdict`

These gates stay grounded in:

- `docs/backend-rust/phase5-decommission-blockers-20260329.md`
- `docs/backend-rust/verification-evidence.md`
- `docs/backend-rust/storage-migration-adr-template.md`
- `scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py`
- `scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py`
- `scripts/audit_backend_rust_storage_artifact_blocker_truth.py`
- `scripts/audit_backend_rust_phase_e_g_gap_truth.py`

For Batch A specifically, isolated local repo-head export/backup worker-backed live proofs now exist, and truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags `v0.2.12` / `v0.2.13`; published release tags and per-unit Docker manifests are both present for the audited set, while `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records that the published-tag restart drill now proves image-tag rollback across `blackbox-rust-export-worker` / `blackbox-rust-backup-worker` on that released pair. That published pair closure still does **not** satisfy shipped-path Rust write proof, Python stop-writing proof, rollback discoverability after a real handoff, or external storage sign-off.

## Scope

This plan covers Phase E only:

- uploads
- exports
- backups
- restores
- cleanup authority

It does **not** cover:

- broad public `/api` cutover
- final runtime / scheduler retirement
- final Python retirement / Phase 5 decommission closeout

## Delivery rule

Every artifact class must keep a single declared owner chain:

- traffic / caller owner
- write owner
- cleanup owner
- rollback target

No undocumented dual-live state is allowed.

## Workstreams

### Workstream 1 — Artifact inventory freeze

Goal: freeze the exact artifact classes and owner edges before live handoff work.

Deliverables:

- per-class inventory for uploads / exports / backups / restores / cleanup authority
- current owner, target Rust owner, rollback target, and evidence path for each class
- explicit statement of what is still Python-owned today

Done when:

- each class has one canonical owner row
- no class relies on vague "storage handoff" wording

### Workstream 2 — Rust write proof by artifact class

Goal: prove that Rust can actually write each target artifact class.

Execution order:

1. exports
2. backups
3. restores
4. uploads / media
5. cleanup authority prerequisites only

Required evidence per class:

- Rust-produced artifact evidence
- owner-chain statement
- read / list / download / restore behavior where applicable
- rollback target still explicit
- for export/backup shipped-path handoff claims, truthful artifact-worker published baseline/rollback target where applicable

Done when:

- `new_owner_writes_every_artifact_class` is no longer missing for the class set
- the proof is live evidence, not scaffold-only compose shape or config intent

### Workstream 3 — Old owner stop-writing proof

Goal: prove Python stops creating new artifacts for the migrated class.

Required evidence per class:

- no new Python-produced artifact for the target class after switch
- no undeclared dual-write path remains
- affected runtime / job / storage docs updated to one owner chain

Done when:

- `old_owner_stops_creating_new_artifacts` is satisfied for the migrated class set

### Workstream 4 — Cleanup disablement proof

Goal: move from cleanup scaffold to real disablement evidence.

Required evidence:

- live proof that old cleanup path is disabled for the migrated class
- proof that this is not just `PYTHON_STORAGE_CLEANUP_ENABLED` config presence
- cleanup authority chain remains single-owner

Done when:

- `old_cleanup_path_disabled` is satisfied with live evidence

### Workstream 5 — Real rollback discoverability drill

Goal: prove rollback after a real handoff, not same-stack compatibility only.

Required evidence:

- Python rollback can still discover surviving Rust-produced artifacts
- list / read / download / restore behavior remains correct
- no duplicate deletion and no orphaned visibility metadata
- evidence comes from post-handoff drill, not same-stack operational context

Done when:

- `rollback_discoverability_after_real_handoff` is satisfied

### Workstream 6 — External storage sign-off closeout

Goal: close the final external verdict after the evidence chain exists.

Required evidence:

- storage migration ADR sign-off verdict recorded
- route-owner / rollback-owner / storage-facing packet updated with final review outcome
- pending state removed only after the real review happens

Done when:

- `external_storage_signoff_verdict` is satisfied

## Recommended execution sequence

### Batch A — Lowest-risk artifact classes first

1. exports
2. backups

Why first:

- easier to reason about read / list / download flows
- lower coupling than cleanup authority
- good substrate for rollback discoverability evidence

### Batch B — Read / restore sensitive flows

3. restores
4. uploads / media

Why second:

- stronger coupling to discoverability and visibility semantics
- higher risk of owner ambiguity and metadata drift

### Batch C — Cleanup authority last

5. cleanup authority

Why last:

- must not move before mixed old/new artifact drill truth
- must not move before old-cleaner disablement proof
- must not move before rollback discoverability proof is real

## Acceptance checklist

### Repo-side acceptance

Before any class can be marked ready:

- relevant docs truth sources updated
- relevant audit script updated
- relevant docs tests updated
- non-claim stop-lines preserved

### Live-evidence acceptance

Before any class can be marked handed off:

- Rust write proof exists
- old owner stop-writing proof exists
- rollback target exists
- rollback discoverability evidence exists where required
- cleanup path ownership is not ambiguous

### Sign-off acceptance

Before P5 itself can be marked complete:

- all five missing primitives closed
- storage-facing external verdict recorded
- Phase E blocker rows closed in `phase5-decommission-blockers-20260329.md`
- no remaining truthful statement says Python still owns storage / artifact surfaces

## Suggested ownership model

Leader-serial work:

- final owner freeze
- any real owner flip
- rollback drill orchestration
- sign-off closure decisions

Parallel-support work:

- per-class evidence packet prep
- audit / docs / test updates
- compatibility drill support
- verification artifact assembly

## Immediate next executable slices

1. build a per-class inventory appendix under backend-rust docs
2. choose one first class set: exports + backups
3. define the live evidence commands and artifact capture shape for that class set
4. implement Rust write proof for that set
5. only then attempt old-owner stop-writing and rollback discoverability proof

## Non-claims

This plan is:

- **not** storage / artifact ownership handoff
- **not** cleanup-handoff completion
- **not** broad public `/api` cutover
- **not** Phase 5 decommission
- **not** Python retirement
