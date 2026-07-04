# Route-owner approval packet — 2026-03-28

<!-- markdownlint-disable MD013 -->

Status: approval-ready packet (external sign-off pending)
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
| `storage-mixed-old-new-artifact-drill-20260331.md` | recorded repo-backed compatibility drill | proves Python discoverability/restore still work against Rust-compatible artifact layout without implying owner transfer |
| `cleanup-authority-live-field-evidence-20260407.md` | recorded live field evidence | proves current Python worker-backed cleanup execution still runs against mounted storage in the current `blackbox-rust-drill` tmp compose stack without implying cleaner-handoff completion |
| `shadow-mirror-policy.md` | approval-ready draft | constrains read-only/shadow-safe parity capture |
| `first-live-shadow-sample-set-packet-20260328.md` | review-ready packet | collects the first reviewer packet for shadow-safe sample-set review |
| `memory-rebuild-runtime-phase-c-blockers-20260331.md` | repo-backed Phase C cutover record | proves only the vectors-only runtime lane moved to Rust while `table_fill` / `all` and broader public memory ownership remain outside the current narrow approval scope |
| `phase-c-read-internalization-20260411.md` | repo-backed Phase C read/control-plane record | proves C2/C3 internal read parity landed for provider/model/prompt/conversation domains without widening public route ownership |
| `rollback-drill-plan.md` | approval-ready draft | defines rollback evidence requirements and pass/fail rules |
| `auth-compat-gate-notes.md` | accepted pre-write gate | records auth/session compatibility stop-lines |
| `public-auth-gateway-verification.md` | operator/manual verification checklist | records the current Rust-owned auth route-family verification and no-Python-rollback path |
| `audit_backend_rust_auth_hybrid_truth.py` | repo-backed truth audit | compatibility-named audit proving the current auth route-family is Rust-owned, keeps the narrow `AUTH_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split, and has no mounted Python auth rollback target |
| `public-backup-read-gateway-verification.md` | operator/manual verification checklist | records the current backup public-read GET-family gateway verification and no-mounted-public-ingress rollback boundary |
| `audit_backend_rust_backup_public_read_hybrid_truth.py` | repo-backed truth audit | proves the current backup public-read GET-family hybrid still keeps the narrow gateway boundary, `BACKUP_READ_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split, and no mounted Python /api/v1/data public ingress rollback target |
| `backup-public-read-live-rollback-drill-20260406.md` | recorded historical live drill | records the historical narrow backup public-read GET-family Python rollback / Rust restore drill as route-family-specific artifact-local evidence |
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
- [x] auth Rust-owned/no-Python-rollback verification checklist exists
- [x] backup public-read gateway hybrid verification / rollback checklist exists
- [x] auth route-family retirement evidence is broken out as its own reviewer-facing item in the sign-off scaffold

### Sign-offs still missing

- [ ] route-owner / rollback-owner artifact approved
- [ ] auth route-family Rust-owned/no-Python-rollback scope explicitly reviewed / approved
- [ ] job semantics ADR approved
- [ ] storage migration ADR approved
- [ ] first live shadow sample set reviewed by approver

## Current repo-side readiness summary

| Decision area | Structurally ready now? | Remaining repo-side blocker | Why this still matters in Phase A |
| --- | --- | --- | --- |
| Route-owner / rollback-owner artifact set | yes | external approver identity and verdict are still missing; auth Rust-owned/no-Python-rollback scope now also needs to be explicitly frozen into the reviewed scope | leader can request sign-off on the current narrow candidate-write evidence set plus the currently landed Rust-owned auth route-family boundary, but must not mark anything broadly approved yet |
| Auth route-family Rust-owned closeout | partially | gateway default → Rust is live for `/api/v1/auth`, `backend/app/main.py` no longer mounts `auth.router`, and the operator bundle records no Python auth rollback target; external review still needs to freeze this scope without broadening it | auth is now the first Rust-owned public route-family with its Python rollback target retired; Phase A must describe it truthfully as an independent reviewer-facing closeout item without overstating broad `/api` cutover or Python retirement |
| Backup public-read GET-family hybrid closeout | partially | gateway default → Rust is now live for `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and `GET /api/v1/data/jobs/{job_id}`, but the reviewed approval scope and rollback expectation are not yet explicitly recorded in this packet | backup public-read is now the second real public route-family hybrid; Phase A must keep it narrow and explicit without overstating write/download/storage handoff |
| Job semantics ADR | yes, for the current narrow reviewed scope only | external verdict is still missing; broader job domains still need separate shutdown/runtime proof, and only a narrow memory-runtime slice is landed | Phase C advanced repo truth, but Phase A must still keep the reviewed job scope narrow and explicit |
| Storage migration ADR | still not finally sign-offable | mixed old/new artifact compatibility drill is now recorded, but cleaner-handoff proof and external verdict are still missing | compatibility evidence now exists, but external sign-off still cannot unblock storage/artifact handoff without cleanup-authority proof |
| First live shadow sample-set review | yes | approver review is still missing while live shadow remains disabled | the packet is ready for review, but not for live shadow enablement |

## Sign-off tracking scaffold

No external approver name or verdict has been recorded in the repo yet. The
rows below define the exact approval records that still need to be captured
before any broader cutover discussion can advance beyond the current narrow
candidate-write stop line.

| Decision item | Repo-side evidence bundle | Approval owner | Current status | Sign-off record to capture | Exact next action |
| --- | --- | --- | --- | --- | --- |
| Route-owner / rollback-owner artifact set | `route-owner-manifest-v0.md`, `control-plane-rollback-runbook.md`, `rollback-drill-plan.md`, `route-owner-switch-live-exercise-20260328.md`, and the three recorded narrow rollback drills | External approver (name not yet recorded in repo) | Approval-ready; external verdict pending | approver name, verdict, date, approved scope, and any required stop-line amendments | leader records the approver identity in this packet, then requests an explicit approve/block decision on the current narrow candidate-write artifact set |
| Auth route-family Rust-owned closeout | `route-owner-manifest-v0.md`, `auth-compat-gate-notes.md`, `public-auth-gateway-verification.md`, `control-plane-rollback-runbook.md`, `audit_backend_rust_auth_hybrid_truth.py`, `backend/tests/integration/test_rust_public_auth_contract.py`, and `e2e/tests/auth-gateway.spec.ts` | External approver (name not yet recorded in repo) | Implemented in gateway/default routing with no mounted Python auth rollback target; the operator success-path bundle is documented, but review scope still needs explicit sign-off | approver name, verdict, date, approved Rust-owned auth scope, no-Python-auth-rollback acknowledgement, remaining non-auth Python stop-lines, and any security follow-ups | leader records the approver identity, then requests an explicit approve/block decision on the current Rust-owned auth boundary without widening it into broad public `/api` cutover, non-auth Python router retirement, or Python retirement; keep auth as its own reviewer-facing item |
| Backup public-read GET-family hybrid closeout | `route-owner-manifest-v0.md`, `public-backup-read-gateway-verification.md`, `control-plane-rollback-runbook.md`, `audit_backend_rust_backup_public_read_hybrid_truth.py`, `backup-public-read-live-rollback-drill-20260406.md`, and `backend/tests/integration/test_rust_public_backup_read_contract.py` | External approver (name not yet recorded in repo) | Implemented in gateway/default routing, with historical route-family rollback / restore evidence recorded, but review scope, no-mounted-public-ingress rollback expectation, and the explicit no-write/no-runtime/no-storage boundary are still pending sign-off. The recorded drill itself ran on the dedicated artifact-local `blackbox-backup-read-rollback-drill` compose stack using `compose-effective-baseline.env` / `compose-effective-rollback.env` at gateway origin `http://127.0.0.1:4301`, distinct from the current `blackbox-rust-drill` tmp cleanup probe. | approver name, verdict, date, approved backup public-read GET scope, no-mounted-public-ingress rollback expectation, remaining write/runtime/storage stop-lines, and any required operator follow-ups | leader records the approver identity, then requests an explicit approve/block decision on the current backup public-read hybrid boundary, using `backup-public-read-live-rollback-drill-20260406.md` as historical route-family-specific rollback evidence only, without widening it into backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, storage/artifact transfer, or broad public `/api` cutover; keep that rollback drill framed as the dedicated artifact-local `blackbox-backup-read-rollback-drill` stack, distinct from the current `blackbox-rust-drill` tmp cleanup probe |
| Job semantics ADR | `job-semantics-adr-template.md`, `backend/tests/fixtures/rust_parity/async_job_contracts.json`, `memory-writeback-rollback-drill-20260328.md`, `control-plane-rollback-runbook.md`, `memory-rebuild-runtime-phase-c-blockers-20260331.md`, and `phase-c-read-internalization-20260411.md` | External approver (name not yet recorded in repo) | Approval-ready for the current narrow reviewed job-domain scope; external verdict pending while broader runtime/scheduler domains remain excluded | approver name, verdict, date, approved job domains, remaining exclusions, and any required runtime shutdown follow-ups | leader records the approver identity, then requests an explicit approve/block decision on the current narrow job-runtime contract draft without widening scope beyond reviewed domains |
| Storage migration ADR | `storage-migration-adr-template.md`, `storage-mixed-old-new-artifact-drill-20260331.md`, `cleanup-authority-live-field-evidence-20260407.md`, `scripts/audit_backend_rust_cleanup_authority_truth.py`, `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, `verification-evidence.md`, `route-owner-manifest-v0.md`, and `rollback-drill-plan.md` | External approver (name not yet recorded in repo) | Approval-ready draft; compatibility drill recorded, cleanup-authority truth stays executable and Python-owned, live field evidence records current worker-backed cleanup execution from the current `blackbox-rust-drill` tmp compose stack, the same stack had degraded postgres/api siblings during that cleanup probe, and a later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only, but cleaner-handoff proof and final external verdict still pending. A fresh refresh now records postgres/api both healthy at probe time while postgres logs still retain the historical initdb line and the current API tail no longer shows socket.gaierror; the refreshed live remount evidence also records the current Python storage-visible services and the Rust services all bind-mounting `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`. | approver name, verdict, date, approved artifact classes, remaining cleanup-handoff preconditions, cleanup-authority stop-line confirmation, same-stack degraded-service stop-line confirmation, same-stack repaired boot/repair context confirmation, same-stack shared-storage visibility confirmation, and any extra artifact compatibility requirements | leader records the approver identity, includes the new compatibility drill in the packet, includes the new compatibility drill plus both cleanup-authority audits and the live field evidence in the packet, keeps that live evidence scoped to the current `blackbox-rust-drill` tmp compose stack plus its degraded-at-probe truth and later same-stack repaired live boot/repair context, adds the fresh healthy-at-probe refresh plus the current shared-storage visibility evidence, and keeps the ADR pending until cleaner-handoff proof exists; do not treat that same-stack probe bundle as rollback discoverability after a real handoff, because that future claim still requires a dedicated post-handoff cleanup rollback drill artifact |
| First live shadow sample-set review | `first-live-shadow-sample-set-packet-20260328.md`, `shadow-mirror-policy.md`, and the fixture corpora listed in the packet | External approver (name not yet recorded in repo) | Review-ready packet; approver review pending | approver name, verdict, date, accepted sample sets, blocked sample sets, and any extra redaction or stop-line conditions | leader records the approver identity, then requests an explicit review verdict on the proposed sample-set table and shadow policy linkage |

Until the sign-off fields above are filled with a real approver name, verdict,
and date, this packet is only **approval-ready**. It must not be described as
approved.

## Memory rebuild runtime stop-line clarification

The current Phase C grounding now makes two constraints explicit for reviewers:

- `memory_rebuild_runtime` no longer has a truthful full-domain blocker story;
  the **vectors-only runtime lane is migrated to Rust**, while `table_fill` /
  `all` and broad public memory route ownership remain outside this packet.
- the landed memory-runtime slice stays narrow and does **not** authorize
  broader public `/api/v1/memory` ownership transfer
- the landed provider/model/prompt/conversation read parity slices stay on
  internal Rust control-plane / parity surfaces and do **not** authorize public
  `/api/v1/providers/credentials`, `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, `/api/v1/model-presets`,
  `/api/v1/settings/models`, or `/api/v1/conversations` transfer
- the minimal coupled file set for the landed narrow memory-runtime cutover was:
  - `backend/app/routers/memory.py`
  - `backend/app/services/memory_rebuild.py`
  - `backend/app/taskiq_broker.py`
  - `docker-compose.yml`
  - `docker-entrypoint.sh`
  - `rust/crates/api-shell/src/main.rs`
  - Rust runtime implementation files under `rust/crates/api-shell/src/**`

Reviewers must therefore keep any broader Phase C approval scope narrow:
public route ownership remains excluded pending separate proof even though the
internal read/control-plane parity slices are now repo-backed.

## Current reviewer ask

The remaining reviewer decisions are now:

1. approve the route-owner / rollback-owner operating artifact set for the
   current narrow candidate-write domains
2. approve the job semantics ADR for the current narrow reviewed job-domain
   scope only, while keeping `memory_rebuild_runtime`, storage-heavy domains,
   and cron-heavy domains excluded until separate shutdown/runtime proof exists
3. review the current Rust-owned auth boundary as a route-family-specific
   exception with no mounted Python auth rollback target; it does not imply
   broad public `/api` cutover, non-auth Python router retirement, or Python
   retirement
4. review the current backup public-read GET-family hybrid boundary as a
   route-family-specific exception that has no mounted Python `/api/v1/data`
   public ingress rollback target and does not imply backup/export/restore write
   handoff outside exact public ingress rows, restore/import runtime closeout,
   storage/artifact transfer, or broad public `/api` cutover
5. confirm that the storage migration ADR remains pending until cleaner-handoff
   proof exists, using the recorded mixed old/new compatibility drill as
   supporting evidence and noting any extra artifact-compatibility
   preconditions the approver requires
6. review the first live shadow sample-set packet under the current shadow-safe
   policy without enabling any live shadow lane

## Hard stop line

This packet does **not** prove or approve:

- broad public `/api` route-owner cutover
- broad public `/api` route-owner cutover
- non-auth Python router retirement
- backup/export/restore write ownership handoff
- restore/import runtime closeout
- public `/api/v1/conversations` SSE ownership transfer
- broad token/chat/conversation ownership transfer
- storage/artifact ownership handoff
- Rust runtime ownership for the full `memory_rebuild_runtime` domain
- broad public `/api/v1/memory` ownership transfer
- public `/api/v1/providers/credentials` ownership transfer
- public `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, or `/api/v1/settings/models` ownership transfer
- public `/api/v1/conversations` ownership transfer
- Python retirement / Phase 5 decommission

The truthful current state is:

- the narrow Phase 3 candidate-write slice is materially implemented
- `/api/v1/auth` now exists as a Rust-owned route-family with no mounted Python
  auth rollback target, but its reviewed approval scope is still pending
- `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and
  `GET /api/v1/data/jobs/{job_id}` now exist as a gateway default → Rust hybrid
  route-family, but their reviewed approval scope and explicit Python-owned
  write/download/storage stop-lines are still pending
- the narrow rollback and switch scaffold evidence is recorded
- only the vectors-only `memory_rebuild_runtime` lane is repo-backed today;
  full-domain memory runtime ownership remains excluded
- the current Phase C repo-backed slices are still internal / narrow-scope
  proofs, not public route handoff approval
- the remaining blockers are now primarily **approval / review blockers**, not
  missing narrow-lane exercise evidence or missing reviewer-packet preparation

<!-- markdownlint-enable MD013 -->
