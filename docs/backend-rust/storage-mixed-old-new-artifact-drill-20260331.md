# Storage mixed old/new artifact drill — 2026-03-31

Status: recorded repo-backed mixed old/new artifact compatibility drill
Date: 2026-03-31
Operator: `codex`
Scope: storage/artifact compatibility evidence only; **not** an owner handoff approval

## Purpose

Record a real mixed old/new artifact drill that proves the current Python-owned
storage/artifact chain can still discover and consume artifacts emitted through
the Rust-compatible filesystem/archive contract.

This artifact does **not** approve any storage/artifact ownership transfer. It
only closes the previously missing evidence item in
`storage-migration-adr-template.md` by showing that:

1. Python can discover Rust-compatible backup archives under the same backup
   root.
2. Python can validate Rust-compatible export archives through the same export
   path + `AsyncJob.result` visibility rules.
3. Python can restore uploaded files from a Rust-compatible archive layout
   without translation.
4. Cleanup authority remains singular and Python-owned during the drill.

## Grounding and stop line

- Python public `/api` traffic owner remains unchanged.
- Python remains the only storage/artifact owner for backups, exports, restore,
  and cleanup.
- No Rust runtime starts writing production artifacts in this drill.
- The Rust side only emits **compatibility-shaped** `.tar.gz` artifacts through
  a local probe binary:
  `rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs`
- The real verification still runs through Python truth sources:
  - `backend/app/services/backup_catalog.py`
  - `backend/app/services/backup_restore.py`
  - `backend/tests/unit/services/test_backup_service.py`

## Drill shape

### “Old” side

Current Python ownership contract:

- backup roots: `storage/backups/<user_id>/`
- export roots: `storage/exports/<user_id>/`
- uploads roots: `storage/uploads/<user_id>/`
- archive shape:
  - `data.json`
  - `uploads/**`

### “New” side under test

A Rust probe now writes archives that intentionally follow the same contract:

- backup archive path under `backups/<user_id>/<date>.tar.gz`
- export archive path under `exports/<user_id>/<job_id>.tar.gz`
- tarball contents:
  - `data.json`
  - `uploads/<file>`

The probe does **not** update Python DB/runtime ownership and does **not**
introduce a second cleaner.

## Commands run

### Python unit proof

```bash
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt \
  pytest tests/unit/services/test_backup_service.py \
  -k 'rust_compatible_artifacts or public_job_result or list_backups or extract_upload_files' -q
```

### Repo-wide targeted verification

```bash
cd backend && uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt \
  pytest tests/unit/services/test_backup_service.py tests/docs/test_runtime_adr_artifacts.py \
  tests/docs/test_route_owner_approval_packet_artifacts.py \
  tests/docs/test_route_owner_manifest_artifacts.py \
  tests/docs/test_deploy_split_artifacts.py \
  tests/docs/test_phase5_decommission_blockers_artifacts.py -q
```

### Rust probe build/check

```bash
cd rust && cargo test -p blackbox-api-shell --quiet
cd rust && cargo check -p blackbox-api-shell --quiet
cd rust && cargo clippy -p blackbox-api-shell --all-targets --all-features -- -D warnings
```

## What the drill proves

### 1. Backup discoverability remains compatible

The Python `list_backups(...)` path sees the Rust-compatible backup archive
under the normal `backups/<user_id>/` root with no format translation.

Grounding:

- Python truth source: `backend/app/services/backup_catalog.py`
- Verification test:
  `backend/tests/unit/services/test_backup_service.py::TestImportUserData::test_python_restore_and_discoverability_accepts_rust_compatible_artifacts`

### 2. Export visibility remains compatible

Given a Python `AsyncJob.result` payload that names the Rust-compatible export
archive, `public_job_result(...)` marks the archive as downloadable through the
normal `exports/<user_id>/<job_id>.tar.gz` path.

Grounding:

- Python truth source: `backend/app/services/backup_catalog.py`
- Verification test:
  `backend/tests/unit/services/test_backup_service.py::TestImportUserData::test_python_restore_and_discoverability_accepts_rust_compatible_artifacts`

### 3. Restore upload extraction remains compatible

Python `_extract_upload_files(...)` can consume the Rust-compatible tarball and
replace the upload tree using the same stage-and-swap logic it already uses for
normal restore/import flows.

Grounding:

- Python truth source: `backend/app/services/backup_restore.py`
- Verification test:
  `backend/tests/unit/services/test_backup_service.py::TestImportUserData::test_python_restore_and_discoverability_accepts_rust_compatible_artifacts`

### 4. Cleanup authority is still singular

The drill does **not** enable any Rust cleanup path. Cleanup ownership remains
Python-only, which keeps the “old cleaner disabled before new cleaner becomes
authoritative” gate explicitly **unmet** for any actual owner handoff.

This closes only the mixed old/new compatibility proof, not the cleanup
disablement proof.

## Remaining stop lines after this drill

Even after this artifact:

- storage/artifact owner is still Python
- cleanup owner is still Python
- storage migration ADR is **not approved**
- no artifact-class handoff is approved
- no public `/api` cutover is implied
- no Phase 5 decommission claim is unlocked

## Truthful result

The previously missing **mixed old/new artifact drill evidence** now exists in
repo-backed form.

What remains blocked is:

1. approver sign-off for the storage migration ADR
2. any future cleanup-handoff / old-cleaner-disablement proof
3. all actual storage/artifact owner transfer claims
