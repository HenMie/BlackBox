# Shadow and mirror policy for backend-rust Phase 3 prerequisites

Status: approval-ready draft
Date: 2026-03-26
Owner: worker-2
Related execution addendum:
`docs/backend-rust/phase3-prereq-execution-plan.md`
Related rollback drill:
`docs/backend-rust/rollback-drill-plan.md`
Related review packet:
`docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md`

## Purpose

Define which BlackBox backend flows may be shadowed or mirrored before any Rust
production-write ownership, what must be excluded, and what evidence must be
captured for an operator to judge parity safely.

## Scope boundary

This policy only permits **read-only parity capture** or **shadow replay**.
It does **not** permit:

- Rust becoming a production write owner
- Rust emitting production jobs for a migrated domain
- dual writes to DB or storage
- bypassing the deploy-split gate

## Traffic classes

### Allowed for shadow or replay-only use

#### 1. Read-only API responses

Examples:

- auth/session validation reads
- model/provider policy reads
- memory retrieval / query shaping reads
- route-level JSON serialization parity checks

Why allowed:

- no production-side mutation is required
- parity can be judged from response shape, status code, and selected payload
  fields

#### 2. Chat SSE response shaping in shadow mode only

Current evidence:

- chat streaming emits `message_start`, token streaming events,
  `memory_update`, and `token_usage` from Python today
- writeback enqueue inside the SSE generator is currently Python-owned and must
  remain so: `backend/app/services/chat.py:941-980`

Allowed shadow policy:

- Rust may reconstruct or replay the same request against frozen fixtures,
  mirrored transcripts, or explicitly shadow-marked traffic
- Rust verdict capture may compare event ordering, event names, terminal status,
  and redacted token usage fields

Forbidden in shadow mode:

- emitting production `memory_writeback_task`
- recording token-usage ledger writes
- mutating conversations/messages/media tables

#### 3. Internal worker parity on non-production fixture corpora

Examples:

- contract tests against `backend/tests/fixtures/rust_parity/**`
- replay of archived, redacted job payloads in isolated environments

Why allowed:

- parity evidence is useful and does not touch production ownership

### Explicitly excluded from shadow/mirror

The following classes are blocked until later ADR approval because they touch
production writes, filesystem ownership, or privacy-heavy payloads.

- backup/export/restore job execution
- `memory_rebuild_runtime` job execution, cancellation, or status mutation
  while advisory lock, `AsyncJob`, TaskIQ, and worker ownership remain on
  Python; see
  `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`
- uploads/media binary writes or deletes
- image generation job creation or output persistence
- admin cleanup jobs that delete rows or files
- any cron domain where duplicate execution would be user-visible
- raw prompts, secrets, or personally identifying content beyond approved
  redaction rules

## Mirror payload and privacy rules

### Captured metadata

Operators may store the following for parity verdicts:

- request id / correlation id
- route or domain label
- runtime owner (`python` or `rust-shadow`)
- timestamp
- status code
- selected normalized response fields
- SSE event names and counts
- enqueue verdict (`not_attempted`, `python_only`, `blocked_by_policy`)

### Redaction requirements

Do not store the following in parity artifacts unless already present in the
approved truth-source corpus:

- raw auth tokens
- provider API keys
- full prompt bodies with user secrets
- binary upload bytes
- unredacted export/backup payload contents

### Verdict storage locations

Primary evidence stores for this phase:

- `backend/tests/fixtures/rust_parity/**` for curated truth-source fixtures
- `backend/tests/contracts/**` for contract assertions on the Python side
- Rust fixture-backed tests under `rust/**/tests/**`
- docs evidence references under `docs/backend-rust/*.md`

No ad-hoc shadow artifact should become the source of truth unless it is linked
from a reviewed doc or checked-in fixture set.

## Required operator verdict fields

Every shadow run or replay batch must record:

- traffic class
- source dataset or request sample set
- parity dimension checked
- pass/fail outcome
- mismatch count
- whether any write path was intentionally blocked
- link to logs, fixture files, or test output

## Gate rules before enabling any live shadow lane

1. The route-owner manifest names Python as the production write owner.
2. The old Python producer/emitter remains enabled for the domain.
3. The Rust lane is forced read-only or replay-only.
4. A rollback target back to Python is already documented.
5. Verdict storage and redaction rules are chosen before traffic begins.

## Stop-ship conditions

Stop shadow or mirror activity immediately if any of the following is true:

- the Rust lane can enqueue or write production data
- mirrored payloads contain non-redacted secrets or binary user data
- parity output is being judged from logs alone with no stable artifact link
- Python and Rust are both able to emit the same production job class
- the operator cannot tell whether a mismatch came from read-only logic or a
  hidden side effect

## Approver review record scaffold

- review owner: external approver (name not yet recorded in repo)
- linked review packet:
  `docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md`
- current repo state: the policy and packet are review-ready, while live shadow
  traffic remains disabled
- current review-safe scope: only the packet's read-only or replay-only sample
  sets; no job-runtime, storage/artifact, or public write-owner transfer is
  under review here
- review record to capture: approver name, date, verdict, accepted traffic
  classes, rejected sample sets, and additional redaction or stop-line
  conditions
- exact next action: leader records the approver identity and captures the
  review verdict in both this policy and the linked review packet before any
  live shadow lane is enabled

### Approval checklist

- [x] allowed shadow classes are explicit
- [x] excluded write-heavy domains are explicit
- [x] privacy/redaction rules are explicit
- [x] verdict artifact locations are explicit
- [x] first live shadow sample-set review packet exists
- [ ] first live shadow sample set reviewed by approver
