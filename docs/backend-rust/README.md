# Backend Rust migration docs index

Date: 2026-03-25
Worker: worker-3
Scope: deploy split, verification gates, evidence, and ADR scaffolding for
`.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Documents

- `deploy-split-review.md` — current topology evidence, gate checklist, and review verdict
- `control-plane-rollback-runbook.md` — route-owner, rollback-owner, shadow/mirror, and emitter-shutdown runbook
- `job-semantics-adr-template.md` — ADR template for queue/runtime semantics before any Rust job ownership
- `storage-migration-adr-template.md` — ADR template for storage/artifact ownership handoff
- `auth-compat-gate-notes.md` — auth compatibility gate notes and required parity evidence
- `verification-evidence.md` — exact commands run in this lane and what they proved

## Current execution status

- Phase 1 foundation is in place under `rust/**` with:
  - `runtime-kernel`
  - `auth`
  - `provider-gateway`
  - `api-shell` internal parity contract inventory for read-only verification
- Shared Python-side truth-source assets now exist under:
  - `backend/tests/contracts/**`
  - `backend/tests/fixtures/rust_parity/**`
- The next highest-value safe increment is **not** a bigger HTTP shell. It is
  binding Rust code directly to the same truth-source corpus that Python uses.

## Optimized next iteration: Phase 1.1 truth-source binding

### Goal

Make Rust consume and verify against the shared parity corpus before adding more
runtime surface area.

### Why this iteration is next

- It respects the approved principle: **contracts before framework**.
- It improves parity confidence without taking production write ownership.
- It turns the newly added Python fixtures into cross-language truth sources
  instead of Python-only scaffolding.

### Deliverables

1. Rust-side fixture-backed verification for provider validation semantics.
2. Rust-side fixture-backed verification for AsyncJob status vocabulary.
3. Rust-side fixture-backed verification for chat SSE event names and memory
   recall step names.
4. Rust-side fixture-backed verification for auth compatibility semantics
   (JWT shape, bcrypt, AES-GCM, refresh replay key).
5. Rust-side verification for memory retrieve contract semantics
   (required filters, distance operator contract, formatting prefix).
6. Rust-side verification for provider model policy / adapter routing semantics
   (normalized base_url and adapter selection truth-source).
7. A thin read-only `memory-rag` parity primitive crate can be introduced as long
   as it remains DB-owner-neutral and contract-first.
8. No new production traffic ownership, no deploy split bypass, no storage/job
   ownership changes.

### Exit criteria

- `cargo test` passes with Rust tests reading the shared
  `backend/tests/fixtures/rust_parity/**` fixtures directly.
- The shared fixture set remains the single truth source for the covered parity
  contracts.
- The resulting Rust increment is still gate-safe: shadow/read-only parity only.
