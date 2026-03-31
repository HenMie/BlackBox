# First live shadow sample-set review packet — 2026-03-28

<!-- markdownlint-disable MD013 -->

Status: review-ready packet (approver review pending)
Date: 2026-03-28
Operator: `chouann`
Observer: `chouann`
Session: `omx-1774609411156-4xbasm`

## Purpose

Collect the **first review packet** for a future live shadow sample set without
claiming that any live shadow lane has already been enabled.

This packet exists to narrow the remaining blocker from “no sample-set review
artifact exists” to “the sample-set review packet exists and is waiting for
approver review.”

It is a reviewer-facing preparation artifact only.

It does **not** by itself approve or prove:

- live shadow enablement
- Rust production-write ownership
- broad public `/api` cutover
- storage/artifact ownership handoff
- Phase 5 Python retirement

## Policy linkage

This packet is the reviewer-facing companion to:

- `docs/backend-rust/shadow-mirror-policy.md`
- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/control-plane-rollback-runbook.md`
- `docs/backend-rust/route-owner-switch-live-exercise-20260328.md`

The governing policy checklist item remains open until an approver reviews this
packet:

- [ ] first live shadow sample set reviewed by approver

## Approver review metadata scaffold

The repo-side review packet is prepared, but no approver name or verdict has
yet been written into the repo.

| Review item | Review inputs | Review owner | Current status | Review record to capture | Exact next action |
| --- | --- | --- | --- | --- | --- |
| First live shadow sample-set review | this packet, `shadow-mirror-policy.md`, `route-owner-manifest-v0.md`, `control-plane-rollback-runbook.md`, and the fixture corpora named below | External approver (name not yet recorded in repo) | Review-ready; external review pending | approver name, review date, verdict, accepted sample sets, blocked sample sets, and required redaction or stop-line changes | leader records the approver identity, then requests an explicit approve/block decision on each proposed sample set in this packet |

Until that record exists, this packet must be described as **review-ready**,
not reviewed or approved.

## Current repo-side readiness summary

| Review area | Structurally ready now? | Remaining blocker | Why it still matters in Phase A |
| --- | --- | --- | --- |
| Shadow policy + sample-set packet | yes | external approver identity and review verdict are still missing | leader can request review on the current packet, but must not describe it as reviewed or approved |
| Proposed sample-set table | yes | live shadow remains disabled until approver review is recorded | the packet is ready for review, not for enablement |
| Job-runtime / storage-heavy domains | no | those domains remain outside the review-safe scope because they still carry production-write or artifact side effects | the first review packet must stay read-only / replay-only and must not drift into runtime-owner review |

## Review packet scope

The first review packet stays inside the already-approved shadow-safe classes
from `shadow-mirror-policy.md`:

1. read-only API responses
2. chat SSE response shaping in shadow mode only
3. internal worker parity on non-production fixture corpora

No production-write side effects are approved by this packet. Where the current
repo also contains live rollback drills for the same narrow candidate domains,
those drills are referenced only as **boundary evidence** for control-plane
exercisability and stop lines, not as proof that live shadow traffic is already
running.

## Proposed first review sample sets

| Sample set | Traffic class | Source dataset or request sample set | Parity dimensions to review | Expected enqueue verdict |
| --- | --- | --- | --- | --- |
| `provider_validation_read_reads_v1` | read-only API responses | `backend/tests/fixtures/rust_parity/provider_validation_contracts.json` | status code, provider/model normalization, base_url handling, selected payload fields | `not_attempted` |
| `memory_retrieve_reads_v1` | read-only API responses | `backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json` | filter semantics, distance operator contract, formatting prefix, selected payload fields | `not_attempted` |
| `chat_sse_shadow_shape_v1` | chat SSE response shaping in shadow mode only | `backend/tests/fixtures/rust_parity/chat_sse_contracts.json` | event ordering, event names, terminal status, redacted token usage fields | `blocked_by_policy` |
| `async_job_contract_reads_v1` | internal worker parity on non-production fixture corpora | `backend/tests/fixtures/rust_parity/async_job_contracts.json` | status vocabulary, transition semantics, payload shape, selected metadata fields | `not_attempted` |

## Supporting boundary evidence

The following artifacts support reviewer judgment for the proposed sample sets
without claiming any approved live shadow enablement:

| Artifact | Why it is included |
| --- | --- |
| `docs/backend-rust/shadow-mirror-policy.md` | defines allowed traffic classes, redaction rules, verdict fields, and blocked write behavior |
| `docs/backend-rust/route-owner-manifest-v0.md` | keeps Python as the production write owner and names the rollback target chain |
| `docs/backend-rust/route-owner-switch-live-exercise-20260328.md` | proves the current narrow switch scaffold is operator-exercisable for the reviewed candidate domains |
| `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md` | proves only the vectors-only `memory_rebuild_runtime` lane moved to Rust, while broader memory runtime/public ownership still stays outside this read-only review packet |
| `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md` | proves the narrow chat candidate lane has recorded rollback/restore evidence; used here only as stop-line/control-plane evidence |
| `docs/backend-rust/token-usage-rollback-drill-20260328.md` | proves the narrow token ledger candidate lane has recorded rollback/restore evidence; used here only as stop-line/control-plane evidence |
| `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` | proves the narrow memory writeback candidate lane has recorded rollback evidence; used here only as stop-line/control-plane evidence |

## Reviewer checklist

The approver should be able to answer the following before any live shadow lane
is enabled:

- [x] sample sets stay within the traffic classes explicitly allowed by `shadow-mirror-policy.md`
- [x] each sample set points to a stable checked-in fixture corpus or reviewed docs artifact
- [x] expected write behavior is explicit (`not_attempted` or `blocked_by_policy`)
- [x] boundary evidence keeps Python as the current production write owner
- [x] this packet stays pre-approval and does not claim live shadow enablement
- [ ] approver reviewed the first live shadow sample set packet

## Truthful current state after this packet

The repo can now truthfully claim:

- the first live shadow sample-set **review packet** exists
- the packet is linked to the current policy, manifest, switch-scaffold
  evidence, and recorded narrow rollback drills
- the remaining blocker is now **approver review**, not missing reviewer-packet
  preparation

It still cannot truthfully claim:

- that a live shadow lane has already been approved
- that a live shadow lane has already been executed
- that job-runtime or storage-heavy domains are now under live shadow review
- that broader public route ownership may now move to Rust

<!-- markdownlint-enable MD013 -->
