from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_storage_approval_readiness_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_storage_approval_readiness_truth",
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
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "live_field_evidence": (
            REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
        ).read_text(),
        "cleanup_authority_truth": (
            REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
        ).read_text(),
        "cleanup_authority_live_evidence_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_live_evidence.py"
        ).read_text(),
        "storage_approval_readiness_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/storage_approval_readiness.rs"
        ).read_text(),
        "storage_approval_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "storage_approval_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_storage_approval_readiness_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "storage_migration_adr_ready": True,
        "route_owner_approval_packet_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "live_field_evidence_ready": True,
        "cleanup_authority_truth_ready": True,
        "cleanup_authority_live_evidence_audit_ready": True,
        "storage_approval_rust_readiness_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "storage_approval_readiness_truth_ready": True,
    }
    assert "storage approval-readiness truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["storage_approval_current_verdict"] == {
        "storage_approval_verdict_ready": False,
        "storage_approval_verdict_field_shape_ready": False,
        "storage_approval_verdict_nonclaims_preserved": False,
    }
    assert summary["files"]["storage_approval_readiness_rs"] == (
        "rust/crates/api-shell/src/storage_approval_readiness.rs"
    )
    assert summary["files"]["storage_approval_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
    )
    assert summary["storage_approval_rust_readiness"] == {
        "storage_approval_rust_readiness_ready": True,
        "verdict_shape_ready": True,
        "required_fields_ready": True,
        "approved_artifact_classes_ready": True,
        "verdict_validation_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": "rust/crates/api-shell/src/storage_approval_readiness.rs",
        "probe_ref": (
            "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
        ),
        "storage_artifact_handoff_ready": False,
        "live_cleanup_handoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage approval Rust readiness is approval-chain evidence only; "
            "it does not prove storage/artifact handoff, live cleanup handoff, "
            "broad /api cutover, or Python retirement."
        ),
    }
    assert summary["checks"]["storage_approval_rust_readiness"] == summary[
        "storage_approval_rust_readiness"
    ]


def _storage_approval_summary(
    *,
    non_claims: list[str] | None = None,
    stop_line: dict | None = None,
    verdict: dict | None = None,
):
    verdict = verdict or {
        "external_storage_approver_identity": "storage-reviewer",
        "verdict": "approved",
        "verdict_date": "2026-06-02",
        "approved_artifact_classes": [
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
        ],
        "cleanup_handoff_summary_ref": (
            ".omx/artifacts/cleanup-handoff-current/summary.json"
        ),
        "route_owner_manifest_storage_flip_ref": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_migration_adr_approval_ref": (
            ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
        ),
        "remaining_preconditions": [],
        "owner_handoff_claimed": False,
    }
    return {
        "stop_line": stop_line
        or {
            "storage_approval_verdict_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
        },
        "storage_approval_verdict": verdict,
        "non_claims": non_claims
        or [
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove live cleanup handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_storage_approval_current_verdict_can_satisfy_approval_only():
    module = _load_module()
    summary = _summary(module, storage_approval_summary=_storage_approval_summary())

    assert summary["storage_approval_current_verdict"] == {
        "storage_approval_verdict_ready": True,
        "storage_approval_verdict_field_shape_ready": True,
        "storage_approval_verdict_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is True
    assert "separate from storage/artifact ownership handoff" in summary["conclusion"]


def test_storage_approval_current_verdict_rejects_owner_handoff_claim():
    module = _load_module()
    verdict = _storage_approval_summary()["storage_approval_verdict"]
    verdict["owner_handoff_claimed"] = True
    summary = _summary(
        module,
        storage_approval_summary=_storage_approval_summary(verdict=verdict),
    )

    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_field_shape_ready"
    ] is False
    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] is False


def test_storage_approval_readiness_source_preserves_false_handoff_gates():
    module = _load_module()
    readiness_source = (
        REPO_ROOT / "rust/crates/api-shell/src/storage_approval_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_approval_readiness_rs=readiness_source.replace(
            "storage_artifact_handoff_ready: false",
            "storage_artifact_handoff_ready: true",
            1,
        ),
    )

    assert summary["storage_approval_rust_readiness"][
        "false_handoff_gates_preserved"
    ] is False
    assert summary["storage_approval_rust_readiness"][
        "storage_approval_rust_readiness_ready"
    ] is False
    assert summary["stop_line"]["storage_approval_rust_readiness_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_approval_probe_exposes_sample_verdict_mode():
    module = _load_module()
    probe_source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        storage_approval_readiness_probe_rs=probe_source.replace(
            "--sample-verdict",
            "--removed-sample-verdict",
        ),
    )

    assert summary["storage_approval_rust_readiness"]["probe_ready"] is False
    assert summary["storage_approval_rust_readiness"][
        "storage_approval_rust_readiness_ready"
    ] is False
    assert summary["stop_line"]["storage_approval_rust_readiness_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_approval_current_verdict_requires_nonclaims():
    module = _load_module()
    summary = _summary(
        module,
        storage_approval_summary=_storage_approval_summary(
            non_claims=["Storage approval proves Python retirement."]
        ),
    )

    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_nonclaims_preserved"
    ] is False
    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] is False


def test_storage_approval_current_verdict_rejects_docs_path_route_owner_manifest_ref():
    module = _load_module()
    verdict = _storage_approval_summary()["storage_approval_verdict"]
    verdict["route_owner_manifest_storage_flip_ref"] = (
        "docs/backend-rust/route-owner-manifest-v0.md"
    )
    summary = _summary(
        module,
        storage_approval_summary=_storage_approval_summary(verdict=verdict),
    )

    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_field_shape_ready"
    ] is False
    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] is False


def test_storage_approval_current_verdict_rejects_placeholder_cleanup_handoff_ref():
    module = _load_module()
    verdict = _storage_approval_summary()["storage_approval_verdict"]
    verdict["cleanup_handoff_summary_ref"] = "cleanup-handoff/summary.json"
    summary = _summary(
        module,
        storage_approval_summary=_storage_approval_summary(verdict=verdict),
    )

    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_field_shape_ready"
    ] is False
    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] is False


def test_storage_approval_current_verdict_rejects_docs_path_storage_migration_adr_ref():
    module = _load_module()
    verdict = _storage_approval_summary()["storage_approval_verdict"]
    verdict["storage_migration_adr_approval_ref"] = (
        "docs/backend-rust/storage-migration-adr-template.md"
    )
    summary = _summary(
        module,
        storage_approval_summary=_storage_approval_summary(verdict=verdict),
    )

    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_field_shape_ready"
    ] is False
    assert summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] is False


def test_storage_adr_missing_approval_ready_stop_line_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "Status: approval-ready draft",
            "Status: approved handoff",
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_packet_missing_cleaner_handoff_pending_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "keeps the ADR pending until cleaner-handoff proof exists",
            "marks the ADR ready for handoff now",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_packet_missing_storage_scope_capture_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "same-stack shared-storage visibility confirmation",
            "scope note",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_packet_missing_live_cleanup_evidence_reference_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`removed-cleanup-authority-live-field-evidence.md`",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_route_owner_manifest_missing_python_storage_columns_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "storage/artifact ownership remains Python until storage ADR approval",
            "storage ownership is approved",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_route_owner_manifest_collapsed_restore_import_row_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "| `/api/v1/data` restore/import writes (`POST /restore`, `POST /import`) | Python | production | Python | Python | Python | Python | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_cleanup_authority_truth_missing_default_python_cleaner_gate_fails_audit():
    module = _load_module()
    cleanup_truth = (
        REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
    ).read_text()
    summary = _summary(
        module,
        cleanup_authority_truth=cleanup_truth.replace(
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = False",
            1,
        ),
    )

    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_cleanup_authority_truth_missing_old_cleaner_future_proof_fails_audit():
    module = _load_module()
    cleanup_truth = (
        REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
    ).read_text()
    summary = _summary(
        module,
        cleanup_authority_truth=cleanup_truth.replace(
            "Python-only and still treats old-cleaner disablement as a missing future",
            "Rust cleanup is now fully handed off.",
            1,
        ),
    )

    assert summary["stop_line"]["cleanup_authority_truth_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_live_field_evidence_missing_present_state_stop_line_fails_audit():
    module = _load_module()
    live_doc = (
        REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    ).read_text()
    summary = _summary(
        module,
        live_field_evidence=live_doc.replace(
            "Status: recorded live field evidence for Python-owned cleanup authority only",
            "Status: cleanup handoff completed",
            1,
        ),
    )

    assert summary["stop_line"]["live_field_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_adr_missing_tmp_compose_scope_line_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp\ncompose stack, whose Python and Rust storage-visible services all\nbind-mount `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage`\nin `docker inspect`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_adr_missing_degraded_sibling_truth_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "`blackbox-rust-drill-postgres-1` kept restarting with",
            "`blackbox-rust-drill-postgres-1` was observed with",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_adr_missing_repair_followup_truth_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            ".omx/artifacts/removed-live-repair-attempt/",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_live_evidence_audit_missing_present_state_stop_line_fails_audit():
    module = _load_module()
    audit_script = (
        REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_live_evidence.py"
    ).read_text()
    summary = _summary(
        module,
        cleanup_authority_live_evidence_audit=audit_script.replace(
            "present-state Python-owned cleanup only",
            "later cleanup state",
            1,
        ),
    )

    assert summary["stop_line"]["cleanup_authority_live_evidence_audit_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_readme_missing_storage_approval_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_storage_approval_readiness_truth.py`",
            "`removed_storage_approval_readiness_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_readme_missing_live_cleanup_audit_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "29b. `audit_backend_rust_cleanup_authority_live_evidence.py` now audits that\n   recorded field evidence across the storage ADR, route-owner packet, Phase 5\n   blocker matrix, README, and verification map so summary layers keep it\n   framed as present-state Python ownership only rather than as handoff proof.",
            "29b. removed cleanup live evidence audit reference.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_readme_missing_storage_visibility_split_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "That same refresh records the current Python storage-visible services\n"
            "   `blackbox-rust-drill-blackbox-api-1`,\n"
            "   `blackbox-rust-drill-blackbox-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-scheduler-1` plus current Rust services\n"
            "   `blackbox-rust-drill-blackbox-rust-api-1`,\n"
            "   `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1`,\n"
            "   `blackbox-rust-drill-blackbox-rust-export-worker-1`, and\n"
            "   `blackbox-rust-drill-blackbox-rust-backup-worker-1` all sharing the same\n"
            "   `/app/backend/storage` bind mount source in `docker inspect`.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_adr_missing_storage_visibility_capture_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "same-stack shared-storage visibility confirmation,",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_packet_missing_storage_visibility_split_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "the refreshed live remount evidence also records the current Python storage-visible services and the Rust services all bind-mounting `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`",
            "storage visibility details removed",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_storage_approval_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove external approver sign-off",
            "does **not** prove approval state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_degraded_sibling_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "degraded postgres\nand API siblings during that probe, while the later same-stack repaired live\nboot/repair evidence remains operational context only rather than approval or\nhandoff proof.",
            "later runtime state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_repair_followup_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "later same-stack repaired live\nboot/repair evidence remains operational context only rather than approval or\nhandoff proof.",
            "later runtime state.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_live_cleanup_evidence_reference_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "to confirm `storage-migration-adr-template.md`,\n`route-owner-approval-packet-20260328.md`,\n`cleanup-authority-live-field-evidence-20260407.md`,\n`scripts/audit_backend_rust_cleanup_authority_truth.py`,\n`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, and\n`phase5-decommission-blockers-20260329.md` still keep storage migration at\napproval-ready plus approver-pending state, with cleanup authority still\nfrozen as a Python-owned stop line and the recorded live worker-backed cleanup\nexecution still framed as present-state Python ownership only, rather than\ndrifting into handoff claims.",
            "storage approval section missing live cleanup evidence reference",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_storage_visibility_split_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "It also keeps the current shared-storage visibility\n"
            "explicit: the Python storage-visible services and the current Rust services\n"
            "all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in\n"
            "`docker inspect`. The current same-stack\n"
            "Python cleanup probe still remains present-state operational context only, not\n"
            "rollback discoverability after a real handoff or a rollback-capable\n"
            "control plane; that future claim still requires a dedicated post-handoff\n"
            "cleanup rollback drill artifact.\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_storage_adr_missing_post_handoff_rollback_discoverability_stop_line_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            "It also does **not** prove rollback discoverability after a real handoff; that\nfuture claim requires a dedicated post-handoff cleanup rollback drill artifact\nrather than reusing the current same-stack Python cleanup probe.",
            "It remains operational context only.",
            1,
        ),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_packet_missing_post_handoff_rollback_drill_boundary_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "do not treat that same-stack probe bundle as rollback discoverability after a real handoff, because that future claim still requires a dedicated post-handoff cleanup rollback drill artifact",
            "keep the ADR pending until cleaner-handoff proof exists",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False


def test_verification_missing_post_handoff_rollback_boundary_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "present-state operational context only, not\nrollback discoverability after a real handoff or a rollback-capable\ncontrol plane; that future claim still requires a dedicated post-handoff\ncleanup rollback drill artifact.",
            "present-state operational context only.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_approval_readiness_truth_ready"] is False
