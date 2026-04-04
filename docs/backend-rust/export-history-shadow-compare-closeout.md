# Export-history shadow compare contract lane closeout

Date: 2026-03-27
Status: contract-hardening lane closed for now
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`
Related map: `docs/backend-rust/export-history-shadow-compare-contract-map.md`

## Purpose

Mark the current export-history shadow-compare contract hardening lane as
sufficiently tightened for this phase. This closeout does **not** change
runtime ownership, public behavior, or Rust cutover scope.

## Landed contract layers

The current lane has already frozen these layers:

1. public/internal evidence split for export-history shadow failures
2. top-level operator telemetry envelope
3. telemetry schema evolution guard
4. family-level `internal_detail` contracts
5. nested item schema / semantic guards
6. truncation / normalization semantics
7. contract map document
8. contract-map drift guard

Together, these layers now cover the public failure boundary, internal operator
evidence envelope, nested evidence structure, representative helper semantics,
and the documentation map that ties them together.

## Owner boundary remains unchanged

The following rules are still in force:

- Python remains the public route owner for export-history reads
- Python remains the runtime and storage/artifact owner for export jobs in the
  current phase
- Rust remains limited to internal control-plane lookup / parity / candidate-write shadow
  surfaces in this lane
- This lane is **not** public `/api/v1/data` owner transfer, runtime handoff,
  or storage/artifact handoff.

## Failure policy remains unchanged

- no silent fallback is allowed for Rust transport, validation, or parity
  mismatch failures
- candidate-write public reads still intentionally surface explicit `502`
  failures on those classes
- richer operator evidence remains internal; public failure payloads stay
  narrower and explicit

## Stop line

Do **not** keep slicing this same contract-hardening lane into smaller guards
unless at least one of the following becomes true:

1. a new shadow-compare evidence family is introduced
2. the public `502` contract changes
3. the top-level telemetry envelope changes
4. the owner boundary changes
5. a new helper semantic is introduced that is not covered by the existing
   contract layers

If none of the above is true, this lane should be treated as sufficiently
frozen for the current phase.

## Next meaningful work

Further Phase 4 progress should now move to a **new capability or ownership
question**, for example:

- a new backup/export/restore runtime or control-plane handoff boundary
- another remaining Phase 4 domain outside this already-hardened contract lane
- a broader cutover/readiness question rather than another micro-guard

This stop line exists to prevent low-yield contract overfitting and keep the
rewrite effort aligned with real migration progress.
