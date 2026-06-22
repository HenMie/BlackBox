# Memory route-family contract truth

Date: 2026-05-07
Status: repo-backed contract truth

## Purpose

Keep `/api/v1/memory` truth explicit while vector/table-fill-scheme reads,
exact vector-clear DELETE, table-scheme CRUD/default materialization,
table-fill scheme/block writes, auto-fill config GET/PUT, health/audit/visibility support routes,
and memory record CRUD/search/AI-update are gateway-routed to Rust. The remaining table-fill
generate/apply and rebuild/status/runtime route family remains Python-owned.

## Current truth

- memory GET/OPTIONS traffic for vector list/page/detail and table-scheme/table-fill-scheme list,
  plus table-scheme POST/PATCH/DELETE/duplicate, table-fill scheme/block writes,
  auto-fill config GET/PUT, health/audit/visibility support routes, memory record CRUD/search/AI-update, and exact
  vector-clear DELETE now land on Rust through exact/regex nginx exceptions
- Rust coverage stays below full route-family owner transfer:
  - memory retrieve contract helpers
  - table-fill HTTP error materializers
  - vectors-only memory rebuild runtime/control-plane helpers
  - candidate_write memory writeback internals
  - gateway-routed Rust vector list/page/detail, table-scheme
    list/create/update/delete/duplicate/default materialization, table-fill scheme
    list/create/update/delete/duplicate plus block create/update/delete/reorder for
    custom schemes, auto-fill config GET/PUT, memory record CRUD/search/AI-update,
    and exact vector-clear DELETE
- auto_fill_if_due orchestration, rebuild/status/runtime, writeback finalize/result shaping, and table_fill/all worker orchestration outside vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, health/audit/visibility support routes, and memory record CRUD/search/AI-update remain Python-owned via `DEFAULT_API_UPSTREAM`
- default table-fill scheme creation/legacy block patching remains Python-owned
- `table_fill` / `all` remain Python-owned
- writeback finalize/result shaping follow-up remains Python-owned where table-fill semantics still apply

## Non-claims

- not full public `/api/v1/memory` route-family cutover
- not auto_fill_if_due orchestration, rebuild/status/runtime, writeback finalize/result shaping, or table_fill/all worker ownership transfer
- not auto_fill_if_due orchestration transfer
- not table-fill default scheme creation/legacy block patch transfer
- not table_fill/all memory rebuild runtime migration
- not writeback finalize/result shaping transfer
- not scheduler/worker ownership transfer
- not broad public `/api` cutover
- not storage/artifact ownership handoff
- not Python retirement

## Verification

Run:

`python3 scripts/audit_backend_rust_memory_route_family_contract_truth.py --artifacts-dir .omx/artifacts/memory-route-family-contract-truth-audit`

The audit checks the shared fixture, Rust contract module, parity payload wiring,
memory router, runtime ownership matrix, runtime queue contract, docs index,
and verification map.
