# Phase 0/1 Prep Gap Evidence — 2026-05-05

Status: Ralph/team follow-up evidence for a bounded safe prep slice.
Scope: Phase 0 truth-freeze / Phase 1 fixture-binding only. This artifact does
**not** authorize or claim broad `/api` cutover, Phase E storage/artifact handoff,
external sign-off, same-stack cleanup handoff, or Python runtime retirement.

## Accepted repo changes

1. `rust/crates/api-shell/src/app.rs`
   - The `parity_contracts_payload_reports_gate_safe_catalog` test now binds
     `candidate_write_domains` and
     `hybrid_candidate_domain_owner_chain.candidate_domains` to the same
     expected domain list.
   - This closes the restore-trigger drift where the chain already contained
     `restore_trigger` but the gate-safe catalog assertion still counted five
     domains.
2. `rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs`
   - Removed the clippy-reported redundant `PathBuf::from(storage_root)` and
     the now-unused test import.

## Verification evidence

Leader-side commands were rerun after team shutdown from
`/Users/chouann/Documents/code/BlackBox`:

- PASS: `cd rust && cargo fmt --all --check`
- PASS: `cd rust && cargo test --workspace` (`357` api-shell lib tests plus
  workspace unit/integration/doc tests all passed)
- PASS: `cd rust && cargo clippy --workspace --all-targets -- -D warnings`
- PASS: `backend/.venv/bin/python` audit chain:
  `audit_backend_rust_full_replacement_current_plan_truth.py`,
  `audit_backend_rust_phase5_completion_readiness_truth.py`,
  `audit_backend_rust_runtime_scheduler_blocker_truth.py`,
  `audit_backend_rust_runtime_job_queue_contract_truth.py`,
  `audit_backend_rust_public_route_family_matrix_truth.py`,
  `audit_backend_rust_broad_public_api_blocker_truth.py`, and
  `audit_backend_rust_storage_artifact_blocker_truth.py`.
- PASS: `backend/.venv/bin/python -m pytest` for the seven matching docs test
  files (`120 passed`).

## Team lifecycle note

The OMX team `backend-rust-full-rep-860e0df2` did not complete all lanes:
worker-1, worker-2, and worker-4 were dead/non-reporting and their tasks were
closed as failed lifecycle tasks. Worker-3 completed the bounded review/fix lane;
the leader continued final verification locally after team shutdown.

## Remaining stop-lines

- Broad `location /api/` still routes through `DEFAULT_API_UPSTREAM`, which
  defaults to Python.
- Phase E storage/artifact handoff remains incomplete; restore trigger is only
  exact-match Rust ingress/job-emitter progress, not restore runtime ownership.
- Python FastAPI, TaskIQ worker, and scheduler remain active runtime units.
- External route/storage approval and sign-off remain pending and cannot be
  fabricated by this local run.
