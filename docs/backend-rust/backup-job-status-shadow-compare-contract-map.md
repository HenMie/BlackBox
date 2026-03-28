# Backup job-status shadow compare contract map

Date: 2026-03-27
Status: active Phase 4 contract consolidation
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`

## Purpose

Summarize the backup/export/restore job-status shadow-compare contract layers
that were landed incrementally during Phase 4. This document is a map of
existing truth sources and guard tests. It does **not** change runtime
ownership, public behavior, or Rust cutover scope.

## Public contract truth source

- Public response truth source:
  - `backend/tests/fixtures/rust_parity/async_job_backup_job_status_contracts.json`
- Public contract coverage:
  - `backend/tests/contracts/test_async_job_backup_job_status_contracts.py`

What this layer means:
- Python remains the public `/api/v1/data/jobs/{job_id}` route owner
- public job-status payload semantics stay anchored to `AsyncJob`-backed Python
  behavior
- Rust parity work must preserve this public contract rather than redefine it

## Operator telemetry envelope

- Top-level internal telemetry truth source:
  - `backend/tests/fixtures/rust_parity/backup_job_status_shadow_event_contracts.json`
- Top-level contract coverage:
  - `backend/tests/contracts/test_backup_job_status_shadow_event_contracts.py`
  - `backend/tests/unit/services/test_backup_shadow_event_contract.py`

What this layer freezes:
- event name / schema version
- ordered top-level `shadow_event` keys
- backup job context + `reason_code` + `public_detail` + `internal_detail`

## Internal-detail families

- Family-level truth source:
  - `backend/tests/fixtures/rust_parity/backup_job_status_shadow_event_detail_contracts.json`
- Family-level contract coverage:
  - `backend/tests/contracts/test_backup_job_status_shadow_event_detail_contracts.py`

What this layer freezes:
- transport `internal_detail` required keys
- validation `internal_detail` required keys
- mismatch `internal_detail` required keys

## Nested item guards

- Nested item schema truth source:
  - `backend/tests/fixtures/rust_parity/backup_job_status_shadow_event_detail_contracts.json`
    (`item_required_keys`)
- Nested item semantic truth source:
  - `backend/tests/fixtures/rust_parity/backup_job_status_shadow_event_detail_contracts.json`
    (`expected_first_item`)
- Nested item contract coverage:
  - `backend/tests/contracts/test_backup_job_status_shadow_event_detail_contracts.py`

What this layer freezes:
- ordered keys for `validation_errors[]` items
- ordered keys for `mismatched_fields[]` items
- deterministic first-item samples for the current helper inputs used by the
  focused contract tests

## Truncation semantics

- Truncation/normalization truth source:
  - `backend/tests/fixtures/rust_parity/backup_job_status_shadow_truncation_contracts.json`
- Truncation/normalization contract coverage:
  - `backend/tests/contracts/test_backup_job_status_shadow_truncation_contracts.py`

What this layer freezes:
- `_truncate_shadow_compare_text(...)` ellipsis behavior
- `_normalize_shadow_compare_value(_MISSING)` sentinel behavior
- capped/truncated semantics for validation evidence
- capped/truncated semantics for mismatch evidence

## Runtime/helper regression surfaces

- Helper-level guard surface:
  - `backend/tests/unit/services/test_backup_shadow_event_contract.py`
- API-level regression surface:
  - `backend/tests/api/test_backup_router.py`

What these layers protect:
- helper wiring remains aligned with the contract fixtures
- public `502` body remains minimal and explicit
- internal operator evidence remains richer than the public failure payload
- parity failures still surface explicitly instead of degrading silently

## Owner boundary and failure policy

These rules remain unchanged across all shadow-compare contract slices:

- Python remains the public route owner for backup/export/restore job status
- Python remains the runtime and storage/artifact owner for these domains in
  the current phase
- Rust is limited to internal lookup / parity / candidate-write shadow surfaces
- no silent fallback is allowed on Rust transport, validation, or parity
  mismatch failures
- candidate-write public reads intentionally surface `502` on those failure
  classes

## Reading order for future slices

When extending this area, check the layers in this order:

1. public job-status truth source
2. top-level `shadow_event` envelope
3. family-level `internal_detail` contracts
4. nested item schema / semantic contracts
5. truncation / normalization semantics
6. API regression behavior and owner boundary

Any new slice in this area should state explicitly which layer it is tightening
and which higher/lower layers remain unchanged.
