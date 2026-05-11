# Memory route-family contract truth

Date: 2026-05-07
Status: repo-backed contract truth

## Purpose

Keep `/api/v1/memory` truth explicit while the public route family remains
Python-owned.

## Current truth

- public `/api/v1/memory` traffic remains Python-owned
- Rust helper/sidecar coverage stays below production owner transfer:
  - memory retrieve contract helpers
  - table-fill HTTP error materializers
  - vectors-only memory rebuild runtime/control-plane helpers
  - candidate_write memory writeback internals
  - no nginx exception for `/api/v1/memory`; production traffic remains Python-owned
  - direct Rust sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration
- default table-scheme materialization/demotion remains Python-owned
- default table-fill scheme creation/legacy block patching remains Python-owned
- `table_fill` / `all` remain Python-owned
- writeback status/SSE/result-shaping follow-up remains Python-owned where table-fill semantics still apply

## Non-claims

- not public `/api/v1/memory` cutover
- not memory CRUD/table-scheme/table-fill route ownership transfer
- not table-scheme default materialization/demotion transfer
- not table-fill default scheme creation/legacy block patch transfer
- not table_fill/all memory rebuild runtime migration
- not writeback status/SSE/result-shaping follow-up transfer
- not scheduler ownership transfer
- not broad public `/api` cutover
- not storage/artifact ownership handoff
- not Python retirement

## Verification

Run:

`python3 scripts/audit_backend_rust_memory_route_family_contract_truth.py --artifacts-dir .omx/artifacts/memory-route-family-contract-truth-audit`

The audit checks the shared fixture, Rust contract module, parity payload wiring,
memory router, runtime ownership matrix, runtime queue contract, docs index,
and verification map.
