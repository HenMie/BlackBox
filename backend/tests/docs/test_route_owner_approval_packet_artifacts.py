from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKET_PATH = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_route_owner_approval_packet_stays_pre_approval_and_signoff_focused():
    content = _read(PACKET_PATH)
    normalized = " ".join(content.split())

    assert "Status: approval-ready packet (external sign-off pending)" in content
    assert "This packet is **not** the approval itself." in content
    assert "### Evidence already in place" in content
    assert "- [x] route-owner manifest exists for current Phase 3 candidate and non-candidate domains" in content
    assert "- [x] route-owner / rollback-owner operating rules exist as an approval-ready draft" in content
    assert "- [x] job semantics ADR exists as an approval-ready draft" in content
    assert "- [x] storage migration ADR exists as an approval-ready draft" in content
    assert "- [x] auth compatibility gate is accepted" in content
    assert "- [x] rollback drill plan exists as an approval-ready draft" in content
    assert "- [x] the first live shadow sample-set review packet exists" in content
    assert "- [x] all three narrow candidate domains have recorded live rollback drills" in content
    assert "- [x] the current draft narrow route-owner switch scaffold has been exercised live" in content
    assert "- [x] auth Rust-owned/no-Python-rollback verification checklist exists" in content
    assert "- [x] backup public-read gateway hybrid verification / rollback checklist exists" in content
    assert "### Sign-offs still missing" in content
    assert "- [ ] route-owner / rollback-owner artifact approved" in content
    assert "- [ ] auth route-family Rust-owned/no-Python-rollback scope explicitly reviewed / approved" in content
    assert "- [ ] job semantics ADR approved" in content
    assert "- [ ] storage migration ADR approved" in content
    assert "- [ ] first live shadow sample set reviewed by approver" in content
    assert "## Memory rebuild runtime stop-line clarification" in content
    assert "- `memory_rebuild_runtime` no longer has a truthful full-domain blocker story;" in content
    assert "the **vectors-only runtime lane is migrated to Rust**" in content
    assert "`backend/app/routers/memory.py`" in content
    assert "`backend/app/services/memory_rebuild.py`" in content
    assert "`backend/app/taskiq_broker.py`" in content
    assert "`docker-compose.yml`" in content
    assert "`docker-entrypoint.sh`" in content
    assert "`rust/crates/api-shell/src/main.rs`" in content
    assert (
        "1. approve the route-owner / rollback-owner operating artifact set for the current narrow candidate-write domains"
        in normalized
    )
    assert (
        "2. approve the job semantics ADR for the current narrow reviewed job-domain scope only"
        in normalized
    )
    assert (
        "3. confirm that the storage migration ADR remains pending until cleaner-handoff proof exists"
        not in normalized
    )
    assert (
        "3. review the current Rust-owned auth boundary as a route-family-specific exception with no mounted Python auth rollback target; it does not imply broad public `/api` cutover"
        in normalized
    )
    assert (
        "4. review the current backup public-read GET-family hybrid boundary as a route-family-specific exception that has no mounted Python `/api/v1/data` public ingress rollback target and does not imply backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, storage/artifact transfer, or broad public `/api` cutover"
        in normalized
    )
    assert (
        "5. confirm that the storage migration ADR remains pending until cleaner-handoff proof exists"
        in normalized
    )
    assert (
        "6. review the first live shadow sample-set packet under the current shadow-safe policy without enabling any live shadow lane"
        in normalized
    )
    assert "- broad public `/api` route-owner cutover" in content
    assert "- non-auth Python router retirement" in content
    assert "- backup/export/restore write ownership handoff" in content
    assert "- restore/import runtime closeout" in content
    assert "- public `/api/v1/conversations` SSE ownership transfer" in content
    assert "- broad token/chat/conversation ownership transfer" in content
    assert "- storage/artifact ownership handoff" in content
    assert "- Rust runtime ownership for the full `memory_rebuild_runtime` domain" in content
    assert "- Python retirement / Phase 5 decommission" in content
    assert "- the narrow Phase 3 candidate-write slice is materially implemented" in content
    assert (
        "- `/api/v1/auth` now exists as a Rust-owned route-family with no mounted Python\n"
        "  auth rollback target, but its reviewed approval scope is still pending"
    ) in content
    assert (
        "- `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and\n"
        "  `GET /api/v1/data/jobs/{job_id}` now exist as a gateway default → Rust hybrid\n"
        "  route-family, but their reviewed approval scope and explicit Python-owned\n"
        "  write/download/storage stop-lines are still pending"
    ) in content
    assert "- the narrow rollback and switch scaffold evidence is recorded" in content
    assert "- only the vectors-only `memory_rebuild_runtime` lane is repo-backed today;" in content
    assert (
        "- the remaining blockers are now primarily **approval / review blockers**, not\n"
        "  missing narrow-lane exercise evidence or missing reviewer-packet preparation"
    ) in content


def test_route_owner_approval_packet_links_current_artifacts_and_live_drills():
    content = _read(PACKET_PATH)

    assert (
        "| `route-owner-manifest-v0.md` | draft v0 | freezes current ownership chain and "
        "rollback targets |"
    ) in content
    assert "route-owner-manifest-v0.md" in content
    assert (
        "| `control-plane-rollback-runbook.md` | approval-ready draft | documents "
        "route-owner / rollback-owner operating rules |"
    ) in content
    assert "control-plane-rollback-runbook.md" in content
    assert (
        "| `job-semantics-adr-template.md` | approval-ready draft | freezes "
        "queue/runtime semantics required before broader job cutover |"
    ) in content
    assert "job-semantics-adr-template.md" in content
    assert (
        "| `storage-migration-adr-template.md` | approval-ready draft | freezes "
        "storage/artifact ownership rules |"
    ) in content
    assert "storage-migration-adr-template.md" in content
    assert (
        "| `storage-mixed-old-new-artifact-drill-20260331.md` | recorded repo-backed compatibility drill | "
        "proves Python discoverability/restore still work against Rust-compatible artifact layout without implying owner transfer |"
    ) in content
    assert "storage-mixed-old-new-artifact-drill-20260331.md" in content
    assert (
        "| `cleanup-authority-live-field-evidence-20260407.md` | recorded live field evidence | "
        "proves current Python worker-backed cleanup execution still runs against mounted storage in the current `blackbox-rust-drill` tmp compose stack without implying cleaner-handoff completion |"
    ) in content
    assert "cleanup-authority-live-field-evidence-20260407.md" in content
    assert (
        "| Storage migration ADR | `storage-migration-adr-template.md`, "
        "`storage-mixed-old-new-artifact-drill-20260331.md`, `cleanup-authority-live-field-evidence-20260407.md`, "
        "`scripts/audit_backend_rust_cleanup_authority_truth.py`, `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, "
        "`verification-evidence.md`, `route-owner-manifest-v0.md`, and `rollback-drill-plan.md` |"
    ) in content
    assert (
        "Approval-ready draft; compatibility drill recorded, cleanup-authority truth stays executable and Python-owned, live field evidence records current worker-backed cleanup execution from the current `blackbox-rust-drill` tmp compose stack, the same stack had degraded postgres/api siblings during that cleanup probe, and a later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only, but cleaner-handoff proof and final external verdict still pending"
        in content
    )
    assert (
        "approved artifact classes, remaining cleanup-handoff preconditions, cleanup-authority stop-line confirmation, same-stack degraded-service stop-line confirmation, same-stack repaired boot/repair context confirmation, same-stack shared-storage visibility confirmation, and any extra artifact compatibility requirements"
        in content
    )
    assert (
        "includes the new compatibility drill plus both cleanup-authority audits and the live field evidence in the packet, keeps that live evidence scoped to the current `blackbox-rust-drill` tmp compose stack plus its degraded-at-probe truth and later same-stack repaired live boot/repair context"
        in content
    )
    assert (
        "adds the fresh healthy-at-probe refresh plus the current shared-storage visibility evidence"
        in content
    )
    assert (
        "| `shadow-mirror-policy.md` | approval-ready draft | constrains "
        "read-only/shadow-safe parity capture |"
    ) in content
    assert "shadow-mirror-policy.md" in content
    assert (
        "| `first-live-shadow-sample-set-packet-20260328.md` | review-ready packet | "
        "collects the first reviewer packet for shadow-safe sample-set review |"
    ) in content
    assert "first-live-shadow-sample-set-packet-20260328.md" in content
    assert (
        "| `memory-rebuild-runtime-phase-c-blockers-20260331.md` | repo-backed Phase C cutover record | "
        "proves only the vectors-only runtime lane moved to Rust while `table_fill` / `all` and broader public memory ownership remain outside the current narrow approval scope |"
    ) in content
    assert "memory-rebuild-runtime-phase-c-blockers-20260331.md" in content
    assert (
        "| `rollback-drill-plan.md` | approval-ready draft | defines rollback "
        "evidence requirements and pass/fail rules |"
    ) in content
    assert "rollback-drill-plan.md" in content
    assert (
        "| `auth-compat-gate-notes.md` | accepted pre-write gate | records "
        "auth/session compatibility stop-lines |"
    ) in content
    assert "auth-compat-gate-notes.md" in content
    assert (
        "| `public-auth-gateway-verification.md` | operator/manual verification checklist | "
        "records the current Rust-owned auth route-family verification and no-Python-rollback path |"
    ) in content
    assert "public-auth-gateway-verification.md" in content
    assert (
        "| `public-backup-read-gateway-verification.md` | operator/manual verification checklist | "
        "records the current backup public-read GET-family gateway verification and no-mounted-public-ingress rollback boundary |"
    ) in content
    assert "public-backup-read-gateway-verification.md" in content
    assert (
        "| `audit_backend_rust_auth_hybrid_truth.py` | repo-backed truth audit | "
        "compatibility-named audit proving the current auth route-family is Rust-owned, keeps the narrow "
        "`AUTH_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split, and has no mounted Python auth rollback target |"
    ) in content
    assert "audit_backend_rust_auth_hybrid_truth.py" in content
    assert (
        "| `audit_backend_rust_backup_public_read_hybrid_truth.py` | repo-backed truth audit | "
        "proves the current backup public-read GET-family hybrid still keeps the narrow gateway boundary, "
        "`BACKUP_READ_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split, and no mounted Python /api/v1/data public ingress rollback target |"
    ) in content
    assert "audit_backend_rust_backup_public_read_hybrid_truth.py" in content
    assert (
        "| `backup-public-read-live-rollback-drill-20260406.md` | recorded historical live drill | "
        "records the historical narrow backup public-read GET-family Python rollback / Rust restore drill as route-family-specific artifact-local evidence |"
    ) in content
    assert "backup-public-read-live-rollback-drill-20260406.md" in content
    assert (
        "| `route-owner-switch-dry-run-template.md` | dry-run template only | "
        "operator scaffold for the narrow switch surface |"
    ) in content
    assert "route-owner-switch-dry-run-template.md" in content
    assert "first-live-shadow-sample-set-packet-20260328.md" in content
    assert (
        "| `route-owner-switch-live-exercise-20260328.md` | recorded live exercise | "
        "proves the draft narrow switch scaffold is operator-exercisable |"
    ) in content
    assert "route-owner-switch-live-exercise-20260328.md" in content
    assert (
        "| `chat-message-stream-rollback-drill-20260328.md` | recorded live drill | "
        "proves narrow chat write-producing internals can roll back/restore |"
    ) in content
    assert "chat-message-stream-rollback-drill-20260328.md" in content
    assert (
        "| `token-usage-rollback-drill-20260328.md` | recorded live drill | "
        "proves narrow token ledger writes can roll back/restore |"
    ) in content
    assert "token-usage-rollback-drill-20260328.md" in content
    assert (
        "| `memory-writeback-rollback-drill-20260328.md` | recorded live drill | "
        "proves narrow writeback lane can roll back/restore |"
    ) in content
    assert "memory-writeback-rollback-drill-20260328.md" in content


def test_route_owner_approval_packet_is_linked_from_summary_docs():
    readme = _read(README_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)

    assert "route-owner-approval-packet-20260328.md" in readme
    assert "route-owner-approval-packet-20260328.md" in deploy_review


def test_route_owner_approval_packet_uses_auth_truth_audit_as_narrow_review_evidence():
    content = _read(PACKET_PATH)
    normalized = " ".join(content.split())

    assert (
        "`route-owner-manifest-v0.md`, `auth-compat-gate-notes.md`, "
        "`public-auth-gateway-verification.md`, `control-plane-rollback-runbook.md`, "
        "`audit_backend_rust_auth_hybrid_truth.py`,"
        in content
    )
    assert (
        "requests an explicit approve/block decision on the current Rust-owned auth boundary "
        "without widening it into broad public `/api` cutover"
        in normalized
    )


def test_route_owner_approval_packet_uses_backup_public_read_truth_audit_as_narrow_review_evidence():
    content = _read(PACKET_PATH)
    normalized = " ".join(content.split())

    assert (
        "`route-owner-manifest-v0.md`, `public-backup-read-gateway-verification.md`, "
        "`control-plane-rollback-runbook.md`, "
        "`audit_backend_rust_backup_public_read_hybrid_truth.py`, "
        "`backup-public-read-live-rollback-drill-20260406.md`,"
        in content
    )
    assert (
        "requests an explicit approve/block decision on the current backup public-read hybrid boundary, "
        "using `backup-public-read-live-rollback-drill-20260406.md` as historical route-family-specific rollback evidence only, "
        "without widening it into backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, "
        "storage/artifact transfer, or broad public `/api` cutover"
        in normalized
    )
    assert (
        "The recorded drill itself ran on the dedicated artifact-local `blackbox-backup-read-rollback-drill` compose stack "
        "using `compose-effective-baseline.env` / `compose-effective-rollback.env` at gateway origin `http://127.0.0.1:4301`, "
        "distinct from the current `blackbox-rust-drill` tmp cleanup probe."
        in normalized
    )
