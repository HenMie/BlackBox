from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_cleanup_authority_live_evidence.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_cleanup_authority_live_evidence",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "live_field_evidence": (
            REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_cleanup_authority_live_evidence_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "live_field_evidence_ready": True,
        "storage_migration_adr_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "cleanup_authority_live_evidence_ready": True,
    }
    assert "cleanup-authority live field evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_live_doc_missing_python_owned_nonclaim_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "later cleanup state",
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_tmp_compose_scope_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "The recorded probe is specific to the current `blackbox-rust-drill` tmp compose\nstack rather than a generic claim about every compose shape.\n\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_storage_adr_missing_live_field_evidence_pointer_fails_audit():
    module = _load_module()
    storage_adr = (
        REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
    ).read_text()
    summary = _summary(
        module,
        storage_migration_adr=storage_adr.replace(
            "cleanup-authority-live-field-evidence-20260407.md",
            "removed-cleanup-authority-live-field-evidence.md",
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_packet_missing_live_cleanup_field_evidence_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`removed-cleanup-authority-live-field-evidence.md`",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_live_cleanup_field_evidence_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "worker-backed cleanup execution against live storage mounts",
            "cleanup execution recorded elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_tmp_compose_scope_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp\n  compose stack, whose worker bind-mounts\n  `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_verification_missing_rust_cleanup_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove any Rust cleanup path",
            "does **not** prove later cleanup state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_degraded_sibling_boundary_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "`blackbox-rust-drill-postgres-1` was still restarting",
            "`blackbox-rust-drill-postgres-1` was previously inspected",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_repair_followup_bundle_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "Later same-stack repair follow-up:",
            "Later removed repair follow-up:",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_python_storage_visibility_truth_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`,\n  `blackbox-rust-drill-blackbox-worker-1`, and\n  `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted",
            "the current cleanup-visible services now appeared to bind-mount",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_rust_no_storage_mount_truth_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`,\n  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no",
            "the current Rust services already shared",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_same_stack_rollback_support_stop_line_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "`rollback_support_assessment.truthful_same_stack_cleanup_rollback_supported = false`",
            "`rollback_support_assessment` is recorded separately",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_same_stack_rollback_reason_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "Rust services in the same stack still lack that mount",
            "Rust services were inspected separately",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_live_doc_missing_mainline_refresh_summary_path_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            ".omx/artifacts/cleanup-live-field-evidence-20260408-mainline/summary.json",
            ".omx/artifacts/removed-cleanup-live-field-evidence-mainline/summary.json",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_degraded_sibling_boundary_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "`blackbox-rust-drill-postgres-1` kept restarting with",
            "`blackbox-rust-drill-postgres-1` was seen with",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_repair_followup_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            ".omx/artifacts/removed-live-repair-attempt/",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_fresh_refresh_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            ".omx/artifacts/removed-cleanup-authority-live-field-evidence-refresh/",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_phase5_missing_fresh_refresh_api_recovery_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "while the current API tail no longer showed",
            "while the current API tail was not inspected for",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_verification_missing_fresh_refresh_postgres_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "postgres logs still retained the historical",
            "postgres logs were previously sampled for",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_verification_missing_live_field_evidence_only_scope_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "This verification maps cleanup-authority live field evidence only:",
            "This verification maps cleanup-authority truth only:",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False


def test_verification_missing_repair_followup_bundle_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["cleanup_authority_live_evidence_ready"] is False
