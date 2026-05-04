<!-- markdownlint-disable MD013 -->

# Phase E Storage / Artifact Handoff Completion Plan (2026-04-21)

Status: planning artifact only; does **not** claim Phase E complete
Primary truth sources:

- `docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md`
- `.omx/plans/phase-e-storage-artifact-handoff-20260411.md`
- `.omx/plans/phase-e-storage-artifact-handoff-remaining-detail-plan-20260419.md`
- `docs/backend-rust/phase5-decommission-blockers-20260329.md`
- `docs/backend-rust/route-owner-manifest-v0.md`

## Live conclusion

Phase E is **not complete**.

Fresh repo-local audits still prove a truthful **not yet**:

- `storage_artifact_handoff_ready = false`
- `broad_public_api_cutover_ready = false`
- `approval_review_closure_ready = false`
- `python_retirement_ready = false`

The current repo can truthfully answer only that Phase E / Phase 5 completion
readiness is explicit and executable, **not** that storage/artifact handoff is
done.

## Current tracker state

`docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md`
remains the tracked truth source, and the local
`.omx/plans/phase-e-storage-artifact-handoff-20260411.md` is now synced to the
current execution board wording for:

1. export/backup artifact-worker published baseline / rollback pair stop-lines
2. backup repo-local Rust archive/list parity wording
3. the current Batch A audit script list
4. published `v0.2.13` exact-match artifact-worker smoke / same-artifact rollback / worker-down / rust-only partial truth
5. published rust-only export/backup same-artifact writer attribution
6. 2026-04-29 published acceptance-gap layering that keeps rollback job ids distinct from rust-only writer-attribution job ids and keeps final acceptance gates missing
7. 2026-04-29 export-only stop-writing acceptance that closes only the
   published rust-only exact-match export artifact boundary
8. 2026-04-29 backup-only stop-writing acceptance that closes only the
   published rust-only exact-match backup artifact while leaving cleanup
   coupling pending

This closes the earlier plan/board wording drift only. It does **not** change
completion truth: export/backup artifact-worker published baseline / rollback
pairs are now closed, and published `v0.2.13` exact-match export/backup smoke
plus same-artifact rollback are now recorded, while the worker-down / rust-only
partial drills narrow the remaining Batch A gap to explicit Python stop-writing
claim acceptance rather than missing published release-path smoke. The 2026-04-28
export/backup attribution audit now also proves one published rust-only export
job id / filename / byte count and one backup job id / target date / filename /
size stay aligned across Rust trigger, job status, public read surfaces, and
download/list checks while Python API/worker are absent from the running
snapshot. The 2026-04-29 acceptance-gap audit keeps rollback discoverability
(`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`)
separate from rust-only writer attribution (`dec6b422-735a-4eb3-9287-f7130923f9e9`,
`c6c83981-d287-4f81-a9f9-2467fbe7297a`) and records final stop-writing
acceptance, cleanup-coupled handoff acceptance, external sign-off, restore/upload/media
handoff, cleanup proof, and Phase E completion as still missing. Phase E still remains blocked by Phase E-wide
stop-writing acceptance beyond the narrow export/backup exact-match artifact
acceptances, backup cleanup coupling, cleanup authority transfer / old-cleaner
disablement, restore/upload/media handoff, external storage sign-off, and the
historical fact that restore returned 502 in the published rust-only exact-match drill before the current repo-head restore exact-match ingress/job-emitter cutover. The
current published same-artifact rollback, worker-down / rust-only candidate
bundle, and export/backup writer-attribution plus narrow stop-writing acceptance
proofs therefore still cannot replace completion-grade full handoff acceptance
or external sign-off.

The follow-up
`scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py` now turns
that export writer-attribution layer into a narrow acceptance fact: export
stop-writing acceptance is now closed only for the published rust-only
exact-match export artifact (`dec6b422-735a-4eb3-9287-f7130923f9e9` /
`dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz`, 747 bytes), because the
published runtime snapshot excludes `blackbox-api` / `blackbox-worker`, the
same job is observed through trigger, job status, export history, and download,
and the repo-side Python router test still proves the candidate-write branch
does not create a local Python `AsyncJob` or enqueue `export_user_task`. This is
**not full Phase E storage/artifact handoff**: backup cleanup-coupled handoff
acceptance, completion-grade rollback/discoverability
acceptance after real handoff, restore/upload/media, cleanup single-owner proof,
external storage sign-off, and the route-owner manifest storage/artifact flip
remain open.

The export rollback follow-up
`scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py`
now records the same accepted export artifact rollback probe without closing the
handoff acceptance: the same accepted export artifact is now Python-rollback
discoverable via `.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`,
but export rollback/discoverability handoff acceptance remains blocked by
external sign-off and route-owner manifest flip. the external storage sign-off for
export transfer remains pending until actually received, and the route-owner
manifest can truthfully flip export storage/artifact ownership only after those
gates align. This keeps the older published rollback job prerequisite-only and
separate from the stop-writing artifact.

The companion
`scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py` now closes
the same narrow class of acceptance for backup: backup stop-writing acceptance
is now closed only for the published rust-only exact-match backup artifact
(`c6c83981-d287-4f81-a9f9-2467fbe7297a` / `2026-04-27.tar.gz`, 747 bytes),
because the published runtime snapshot excludes `blackbox-api` /
`blackbox-worker`, the same backup job is observed through trigger, job status,
and backup list, and the repo-side manual plus cron candidate-write tests prove
the backup paths do not create Python `AsyncJob` / TaskIQ / archive / cleanup
work on those candidate branches. This is **not full Phase E storage/artifact
handoff**: backup cleanup-coupled handoff acceptance remains pending, as do
completion-grade rollback/discoverability acceptance after real handoff,
restore/upload/media, cleanup single-owner proof, external storage sign-off,
and the route-owner manifest storage/artifact flip.

Repo-head candidate-write start response acceptance is now stricter before
Python materializes public responses: backup start validates non-nil `job_id`,
`status == "pending"`, and exact `target_date`; export start validates non-nil
`job_id`, `status == "pending"`, and exact public start message; restore start
validates non-nil `job_id`, `status == "pending"`, and exact restore-start
public message. The cron backup producer branch now applies the same non-nil
`job_id`, pending status, and exact `target_date` guard before reporting Rust
backup-start success. This is response-identity hardening for producer/route
prep only, not a storage/artifact owner flip or external sign-off substitute.

Repo-head upload/media internal file-write acceptance is now stricter before
Python treats a Rust candidate file write as usable: the wrapper validates the
returned `storage_path` and also requires `bytes_written == len(data)`. This is
internal media prep response-identity hardening only; it does not move
`/api/v1/media`, generated-image storage, or filesystem boundary ownership.

The follow-on
`scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py`
now records the same accepted backup artifact rollback/restore and disabled
cleanup-window probes without closing cleanup-coupled acceptance: the same
accepted backup artifact is now Python-rollback discoverable via `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`,
old cleanup disabled after backup owner transfer is now proved via `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`,
and no duplicate deletion or orphaned metadata across the cleanup window is now
proved. backup cleanup-coupled handoff acceptance remains blocked by external
sign-off; external storage sign-off still pending unless actually received.
This keeps the accepted backup stop-writing artifact scoped to the published
rust-only exact-match job and prevents same-date filename evidence from being
collapsed into cleanup-coupled handoff acceptance.

## What remains to finish Phase E truthfully

### R1. Export shipped-path writer-chain replacement

Already landed:

- truthful artifact-worker published baseline / rollback pair for
  `blackbox-rust-export-worker` via `v0.2.12` / `v0.2.13`
- local repo-head Rust export live proof
- local repo-head export rollback discoverability supplement
- published `v0.2.13` exact-match export/backup smoke audit on the running
  published drill
- published same-artifact rollback discoverability for the same Batch A path
- published worker-down / rust-only exact-match candidate evidence showing
  export/backup stayed green while the historical restore probe returned 502; current repo-head restore ingress/job-emitter truth is tracked separately
- published rust-only export/backup same-artifact writer attribution at
  `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json`
- final Python stop-writing claim acceptance for export artifact creation on
  the published rust-only exact-match export artifact, guarded by
  `scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py`

Still missing:

1. completion-grade published/shipped rollback proof / handoff acceptance that
   treats the current published same-artifact rollback plus worker-down /
   rust-only candidate evidence as sufficient post-owner-flip support; until
   then keep them below full storage/artifact handoff
2. external storage sign-off for export transfer

### R2. Backup artifact owner transfer after producer transfer

Already landed:

- public/manual backup producer transfer
- cron backup producer transfer
- repo-local Rust archive/list parity regression
- truthful artifact-worker published baseline / rollback pair for
  `blackbox-rust-backup-worker` via `v0.2.12` / `v0.2.13`
- local repo-head backup rollback discoverability proof at `.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json`
- published `v0.2.13` exact-match export/backup smoke audit on the running
  published drill
- published same-artifact rollback discoverability for the same Batch A path
- published worker-down / rust-only exact-match candidate evidence showing
  export/backup stayed green while the historical restore probe returned 502; current repo-head restore ingress/job-emitter truth is tracked separately
- final Python stop-writing proof for backup artifact creation on the published
  rust-only exact-match backup artifact, guarded by
  `scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py`

Still missing:

1. shipped-path Rust backup artifact proof under the normal backup root; the
   current published exact-match bundle materially advances this, but the plan
   still keeps the explicit proof line until the handoff acceptance wording is
   closed
2. cleanup coupling proof after backup artifact transfer plus explicit
   acceptance wording
3. completion-grade published/shipped rollback proof / handoff acceptance that
   treats the current published same-artifact rollback plus worker-down /
   rust-only candidate evidence as sufficient post-owner-flip support; until
   then keep them below full storage/artifact handoff
4. external storage sign-off

### R3. Restore runtime parity

Still missing:

1. Rust restore execution lane
2. stage-and-swap parity
3. import/restore closeout parity
4. rollback proof after Rust-produced restore effects

### R4. Upload/media parity

Still missing:

1. Public-route-wired Rust upload/media primitive surface beyond the internal prep helpers
2. byte-level MIME / dangerous extension parity beyond Python-detected MIME metadata guard
3. route-family-complete file save/delete + `MediaAsset` / `MessageMedia` DB-write ownership beyond the current user-upload candidate_write composite create/delete/list/lookup prep branch
4. generated-image storage migration proof; current repo-local prep now includes candidate_write link-failure rollback of the just-created Rust upload composite asset/file, but that remains below migration proof
5. route-family-complete public list/upload/delete owner flip and rollback/visibility proof; the current Rust `MediaAsset` list plus Rust lookup-gated serve/delete slice remains below full public route-family ownership

### R5. Cleanup single-owner handoff

Still missing exact primitives:

1. `new_owner_writes_every_artifact_class`
2. `old_owner_stops_creating_new_artifacts`
3. `old_cleanup_path_disabled`
4. `rollback_discoverability_after_real_handoff`
5. `external_storage_signoff_verdict`

## Recommended completion order

1. **Evidence-packet / proof-shape hardening first**
   - keep Batch A template/helper/docs layers explicit about the missing
     distinction between a **closed** artifact-worker published baseline /
     rollback pair plus rust-only export/backup attribution and the still-missing
     final stop-writing acceptance / completion-grade rollback handoff acceptance
   - keep local repo-head rollback discoverability separate from
     published/shipped completion proof
   - keep current non-claims explicit
2. **Export first**
   - leverage the already-closed export worker published pair and rust-only
     export attribution as the rollback/ownership baseline
   - keep final Python stop-writing acceptance wording closed only for the
     published rust-only exact-match export artifact
   - capture completion-grade rollback/discoverability handoff acceptance + external sign-off
3. **Backup second**
   - keep producer transfer, local rollback discoverability, and published pair
     closure frozen as landed
   - keep backup stop-writing acceptance closed only for the published rust-only
     exact-match backup artifact
   - focus on cleanup-coupling, rollback handoff acceptance, and external sign-off proof
4. **Restore and upload/media prep in parallel at docs/tests level**
   - freeze Python invariants
   - define minimum Rust primitive boundaries
   - do not claim owner transfer
5. **Cleanup last and serial**
   - only after earlier artifact classes have real owner proofs
   - require all five cleanup primitives plus external sign-off

## Execution gate

Do **not** declare Phase E complete until all are true:

1. every artifact class has real shipped-path Rust write proof
2. Python stop-writing proof exists per artifact class
3. completion-grade published/shipped rollback proof exists per artifact class; local repo-head export/backup rollback discoverability alone is insufficient
4. cleanup has single-owner proof plus old-cleaner disablement proof
5. external storage sign-off no longer remains pending
6. `docs/backend-rust/route-owner-manifest-v0.md` can truthfully set
   storage/artifact owner to Rust

## Verification chain

Minimum rerun before any future completion claim:

- `python3 scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_phase_e_g_gap_truth.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir <dir>`
- focused backend docs pytest for touched Phase E audits
- `git diff --check`

## Suggested next concrete task

If continuing immediately, the smallest truthful next slice is:

1. freeze the already-landed export/backup narrow stop-writing acceptance facts
   as artifact-scoped only, not Phase E-wide ownership transfer
2. define and audit the backup cleanup-coupled handoff acceptance proof shape:
   `scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py`
   records that the same accepted backup artifact is now Python-rollback
   discoverable via `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`,
   old cleanup disabled after backup owner transfer is now proved via
   `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`,
   and no duplicate deletion or orphaned metadata across the cleanup window is
   now proved. Backup cleanup-coupled handoff acceptance remains blocked by
   external sign-off; external storage sign-off still pending unless actually
   received.
3. next executable lane is now external storage sign-off capture if available;
   otherwise continue restore/upload/media ownership primitives without claiming
   Phase E completion
