# Memory route-family contract truth

Date: 2026-05-07
Status: repo-backed contract truth

## Purpose

Keep `/api/v1/memory` truth explicit while only the read-only vector/table-scheme
subset is gateway-routed to Rust and the write/runtime route family remains
Python-owned.

## Current truth

- memory read-only GET/OPTIONS traffic for vector list/page/detail, table-scheme
  list, and table-fill scheme list now lands on Rust through exact/regex nginx
  exceptions
- Rust coverage stays below full route-family owner transfer:
  - memory retrieve contract helpers
  - table-fill HTTP error materializers
  - vectors-only memory rebuild runtime/control-plane helpers
  - candidate_write memory writeback internals
  - gateway-routed Rust vector list/page/detail, existing table-scheme list, and
    existing table-fill scheme list GET handlers
- memory writes/rebuild/status/runtime remain Python-owned via `DEFAULT_API_UPSTREAM`
- default table-scheme materialization/demotion remains Python-owned
- default table-fill scheme creation/legacy block patching remains Python-owned
- `table_fill` / `all` remain Python-owned
- writeback status/SSE/result-shaping follow-up remains Python-owned where table-fill semantics still apply

## Non-claims

- not full public `/api/v1/memory` route-family cutover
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
