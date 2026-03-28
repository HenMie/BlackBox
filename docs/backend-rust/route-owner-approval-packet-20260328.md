# Route-owner approval packet — 2026-03-28

Status: approval packet draft (sign-off pending)
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`

## Purpose

Collect the current route-owner / rollback-owner evidence for the approved
narrow Phase 3 candidate domains into one reviewer-facing packet.

This packet is **not** the approval itself. It summarizes what is already
approval-ready, what has been exercised live, and which sign-offs are still
missing before any broader production cutover.

## Included artifacts

| Artifact | Current status | Purpose |
| --- | --- | --- |
| `route-owner-manifest-v0.md` | draft v0 | freezes current ownership chain and rollback targets |
| `control-plane-rollback-runbook.md` | approval-ready draft | documents route-owner / rollback-owner operating rules |
| `job-semantics-adr-template.md` | approval-ready draft | freezes queue/runtime semantics required before broader job cutover |
| `storage-migration-adr-template.md` | approval-ready draft | freezes storage/artifact ownership rules |
| `shadow-mirror-policy.md` | approval-ready draft | constrains read-only/shadow-safe parity capture |
| `first-live-shadow-sample-set-packet-20260328.md` | review packet draft | collects the first reviewer packet for shadow-safe sample-set review |
| `rollback-drill-plan.md` | approval-ready draft | defines rollback evidence requirements and pass/fail rules |
| `auth-compat-gate-notes.md` | accepted pre-write gate | records auth/session compatibility stop-lines |
| `route-owner-switch-dry-run-template.md` | dry-run template only | operator scaffold for the narrow switch surface |
| `route-owner-switch-live-exercise-20260328.md` | recorded live exercise | proves the draft narrow switch scaffold is operator-exercisable |
| `chat-message-stream-rollback-drill-20260328.md` | recorded live drill | proves narrow chat write-producing internals can roll back/restore |
| `token-usage-rollback-drill-20260328.md` | recorded live drill | proves narrow token ledger writes can roll back/restore |
| `memory-writeback-rollback-drill-20260328.md` | recorded live drill | proves narrow writeback lane can roll back/restore |

## Current packet checklist

### Evidence already in place

- [x] route-owner manifest exists for current Phase 3 candidate and non-candidate domains
- [x] route-owner / rollback-owner operating rules exist as an approval-ready draft
- [x] job semantics ADR exists as an approval-ready draft
- [x] storage migration ADR exists as an approval-ready draft
- [x] auth compatibility gate is accepted
- [x] rollback drill plan exists as an approval-ready draft
- [x] all three narrow candidate domains have recorded live rollback drills
- [x] the current draft narrow route-owner switch scaffold has been exercised live
- [x] the first live shadow sample-set review packet exists

### Sign-offs still missing

- [ ] route-owner / rollback-owner artifact approved
- [ ] job semantics ADR approved
- [ ] storage migration ADR approved
- [ ] first live shadow sample set reviewed by approver

## Current reviewer ask

The remaining reviewer decisions are now:

1. approve the route-owner / rollback-owner operating artifact set for the
   current narrow candidate-write domains
2. approve the job semantics ADR so broader job runtime ownership decisions can
   proceed safely
3. approve the storage migration ADR before any storage/artifact owner handoff
4. decide whether any route-owner expansion beyond the current narrow internal
   candidate-write lanes should be reviewed at all

## Hard stop line

This packet does **not** prove or approve:

- broad public `/api` route-owner cutover
- public `/api/v1/conversations` SSE ownership transfer
- public `/api/v1/usage/tokens` ownership transfer
- storage/artifact ownership handoff
- Python retirement / Phase 5 decommission

The truthful current state is:

- the narrow Phase 3 candidate-write slice is materially implemented
- the narrow rollback and switch scaffold evidence is recorded
- the remaining blockers are now primarily **approval / review blockers**, not
  missing narrow-lane exercise evidence or missing reviewer-packet preparation
