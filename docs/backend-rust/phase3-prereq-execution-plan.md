# Phase 3 prerequisite execution plan

Date: 2026-03-26
Status: active execution addendum
Related plan: `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Purpose

Turn the approved Rust rewrite strategy into an executable Phase 3 prerequisite
plan. This document exists because the main ralplan is strategy-complete, but
the remaining blockers are operational artifacts that need ordered delivery,
acceptance criteria, and evidence links before any Rust production-write
ownership can begin.

## Start state

- Phase 2b / 2c fixture-binding and parity work is complete.
- Rust write ownership is still disabled.
- Shared truth-source corpus is already frozen under
  `backend/tests/fixtures/rust_parity/**`.
- Remaining blockers are deploy split, control-plane ownership artifacts, and
  approval-grade ADRs.

## Hard stop rules

Do not allow any Rust production-write ownership if any statement below is
true:

1. backend / worker / scheduler still require a single image restart to roll
   back one migrated domain
2. route owner, write owner, or rollback owner is ambiguous
3. Python and Rust can both enqueue the same production job domain
4. storage/artifact cleanup authority is ambiguous
5. job semantics ADR or storage migration ADR is still draft-only

## Deliverables and order

### Track A — Deploy split artifacts

#### A1. Deploy unit inventory
Output:
- `docs/backend-rust/deploy-unit-inventory.md`

Must record:
- current bundled runtime evidence
- target independent deploy units
- per-unit health checks
- dependencies between API / worker / scheduler / frontend / edge

Done when:
- current and target units are explicit
- the first split-ready Python topology is written down
- rollback blast radius is described per unit

#### A2. Route-owner manifest v0
Output:
- `docs/backend-rust/route-owner-manifest-v0.md`

Must record per domain:
- route prefix or functional domain
- traffic owner
- DB write owner
- job emitter owner
- scheduler owner
- storage/artifact owner
- rollback target
- evidence link

Done when:
- every Phase 3 candidate domain has a single owner chain
- every non-Phase 3 domain is explicitly held on Python

#### A3. Shadow / mirror policy v0
Output:
- `docs/backend-rust/shadow-mirror-policy.md`

Must record:
- which requests can be mirrored safely
- which payloads are excluded
- what parity evidence is captured
- where verdicts are stored

Done when:
- chat shadow and read-only replay paths have an explicit operator policy

#### A4. Rollback drill plan
Output:
- `docs/backend-rust/rollback-drill-plan.md`

Must record:
- exact rollback trigger
- switch steps
- post-rollback proof commands
- evidence bundle location

Done when:
- one dry-run drill can be executed without rebuilding the whole stack

### Track B — Job semantics ADR

#### B1. Python job semantics inventory
Output:
- approval-ready content inside `job-semantics-adr-template.md`

Must map at least:
- chat writeback
- memory rebuild
- moments
- diary
- backup
- export
- restore
- error cleanup

Done when:
- enqueue durability, retry, cron uniqueness, idempotency, in-flight rollback,
  and old-emitter shutdown rules are all explicit by domain

### Track C — Storage migration ADR

#### C1. Artifact inventory and ownership map
Output:
- approval-ready content inside `storage-migration-adr-template.md`

Must map at least:
- uploads
- export archives
- backup artifacts
- restore inputs
- cleanup authority

Done when:
- coexistence, rollback handling, and cleanup handoff are explicit

### Track D — Phase 3 first-slice boundary

#### D1. Allowed-domain cutover definition
Output:
- section appended to `route-owner-manifest-v0.md`

Must define the first migrated domains only:
- chat message stream write path
- token usage ledger write path
- memory writeback producer / consumer primitives

Must explicitly exclude:
- media/image pipeline
- backup/export/restore
- admin
- long-tail CRUD
- full cron runtime

Done when:
- the first write-owner handoff scope is narrower than “chat router as a whole”

## Execution sequence

1. Finish A1 deploy unit inventory
2. Finish A2 route-owner manifest v0
3. Finish B1 job semantics ADR draft
4. Finish C1 storage migration ADR draft
5. Finish A3 shadow / mirror policy
6. Finish A4 rollback drill plan
7. Re-evaluate whether a live rollback drill can be run safely
8. Only then prepare a Phase 3 cutover design review

## Definition of ready for Phase 3

Phase 3 can start only if all items below are true:

- deploy split artifacts exist and are reviewed
- route-owner manifest v0 exists and names a single owner chain per migrated
  domain
- job semantics ADR is approval-ready
- storage migration ADR is approval-ready
- auth compatibility gate remains accepted
- rollback drill plan exists
- truth-source corpus parity evidence remains green

## Current execution choice

The next smallest useful implementation step is **A1 deploy unit inventory**.
It is the narrowest artifact that reduces ambiguity for route ownership,
rollback design, and deploy split acceptance without prematurely choosing a
production cutover mechanism.
