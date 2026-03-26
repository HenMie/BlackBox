# Backend Rust migration docs index

Date: 2026-03-25
Worker: worker-3
Scope: deploy split, verification gates, evidence, and ADR scaffolding for
`.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`

## Documents

- `deploy-split-review.md` — current topology evidence,
  gate checklist, and review verdict
- `phase3-prereq-execution-plan.md` — ordered execution
  addendum for deploy split, ADRs, rollback, and Phase 3 readiness
- `deploy-unit-inventory.md` — current bundled runtime
  topology, target split units, and rollback blast-radius inventory
- `route-owner-manifest-v0.md` — first explicit traffic/write
  ownership map for Phase 3 candidate and non-candidate domains
- `control-plane-rollback-runbook.md` — route-owner,
  rollback-owner, shadow/mirror, and emitter-shutdown runbook
- `job-semantics-adr-template.md` — approval-ready draft ADR for
  queue/runtime semantics before any Rust job ownership
- `storage-migration-adr-template.md` — approval-ready draft ADR for
  storage/artifact ownership handoff
- `shadow-mirror-policy.md` — approval-ready shadow / mirror
  policy, exclusions, redaction rules, and verdict storage
- `rollback-drill-plan.md` — approval-ready dry-run rollback
  drill, trigger conditions, switch steps, and evidence bundle
- `auth-compat-gate-notes.md` — auth compatibility gate
  notes and required parity evidence
- `verification-evidence.md` — exact commands run in this lane and what they proved

## Current execution status

- Phase 1 foundation is in place under `rust/**` with:
  - `runtime-kernel`
  - `auth`
  - `provider-gateway`
  - `memory-rag`
  - `api-shell`
- Shared Python-side truth-source assets now exist under:
  - `backend/tests/contracts/**`
  - `backend/tests/fixtures/rust_parity/**`
- Rust now consumes that shared corpus directly in:
  - `rust/crates/runtime-kernel/src/contracts.rs`
  - `rust/crates/provider-gateway/src/model_policy.rs`
  - `rust/crates/provider-gateway/src/validation.rs`
  - `rust/crates/auth/src/{jwt,password,crypto}.rs`
  - `rust/crates/memory-rag/src/lib.rs`
  - `rust/crates/api-shell/src/app.rs`
  - `rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs`
- Fresh verification on this worktree confirms the truth-source binding is live:
  - `cargo test --manifest-path rust/Cargo.toml` passes
  - `cargo check --manifest-path rust/Cargo.toml --all-targets` passes
  - `cargo clippy --manifest-path rust/Cargo.toml
    --all-targets --all-features -- -D warnings` passes
  - `uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3
  --with-requirements requirements-test.txt pytest
  tests/contracts -q` passes
  - `uvx ruff check tests/contracts` passes
  - `cargo fmt --manifest-path rust/Cargo.toml --all --check` passes
  - `markdownlint` passes for the backend-rust docs set

## Phase 1.1 truth-source binding verdict

### Result

Phase 1.1 is no longer just the next iteration proposal. The fixture-backed
truth-source binding has landed in this branch at `d918ec2` and is verified in
both Rust and Python test harnesses.

### What is now covered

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
7. A read-only `memory-rag` parity primitive crate now exists and stays
   DB-owner-neutral and contract-first.
8. No new production traffic ownership, no deploy split bypass, no storage/job
   ownership changes were introduced in this increment.

## Next phase boundary

Phase 1 / 1.1 is now complete. The next planned increment is
**Phase 2a — Chat SSE shadow**, but it must stay shadow-only /
read-only. The production-write hard gates remain operational:

1. keep the deploy split gate hard;
2. convert route-owner / rollback-owner notes into executable control-plane
   artifacts;
3. approve job/storage ADRs before any Rust production-write handoff;
4. record a rollback drill before any ownership transfer.

## Current execution addendum

The repo now also carries an execution-level addendum for the next branch of
work:

1. `phase3-prereq-execution-plan.md` defines the ordered deliverables required
   before any Rust production-write ownership.
2. `deploy-unit-inventory.md` is the first concrete artifact in that sequence
   and anchors deploy split work to current repo truth.
3. job semantics + storage migration ADRs are now expanded from templates into
   approval-ready drafts grounded in current Python runtime/storage evidence.
4. `shadow-mirror-policy.md` and `rollback-drill-plan.md` now fill the remaining
   Phase 3 control-plane artifact gaps called out by the execution addendum.
