from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_batch_a_export_first_live_writer_feasibility.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_batch_a_export_first_live_writer_feasibility",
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
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_catalog": (
            REPO_ROOT / "backend/app/services/backup_catalog.py"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
        ).read_text(),
        "rust_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "rust_public_api_backup": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        "rust_api_candidate_write": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "rust_export_history": (
            REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history.rs"
        ).read_text(),
        "rust_export_history_lookup": (
            REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history_lookup.rs"
        ).read_text(),
        "rust_backup_job_status_lookup": (
            REPO_ROOT / "rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs"
        ).read_text(),
        "rust_storage_probe": (
            REPO_ROOT / "rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs"
        ).read_text(),
        "backup_service_test": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
        ).read_text(),
        "backup_router_test": (
            REPO_ROOT / "backend/tests/api/test_backup_router.py"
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


def test_repo_export_first_live_writer_feasibility_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["feasibility"] == {
        "selected_candidate": "exports",
        "status": "blocked",
        "missing_primitives": [
            "published baseline/rollback pair is closed for blackbox-rust-export-worker on the same gateway exact-match export path, but shipped-path Rust write proof is still missing",
            "no Python stop-writing proof after a controlled export owner flip",
            "no post-handoff rollback discoverability proof after a real export owner flip",
        ],
    }
    assert summary["stop_line"] == {
        "python_export_owner_chain_ready": True,
        "candidate_write_domain_catalog_ready": True,
        "rust_route_surfaces_ready": True,
        "rust_lookup_ports_ready": True,
        "compatibility_probe_boundary_ready": True,
        "rust_runtime_attribution_ready": True,
        "repo_local_export_archive_parity_ready": True,
        "router_candidate_write_non_python_writer_boundary_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "batch_a_export_first_live_writer_feasibility_ready": True,
    }
    assert "export-first live writer feasibility is now explicit and executable" in (
        summary["conclusion"].lower()
    )
    assert "gateway/default traffic for trigger + download still lands on python" not in (
        summary["conclusion"].lower()
    )
    assert (
        "gateway exact-match public trigger + download traffic can now land on rust while storage/artifact ownership remains python"
        in summary["conclusion"].lower()
    )
    assert "isolated local repo-head rust export live proof now exists" in summary["conclusion"].lower()
    assert "repo-local rust-produced export archive/list/download parity" in summary["conclusion"].lower()
    assert "published/shipped release-path artifact-worker proof" in summary["conclusion"].lower()
    assert "still no rust replacement for python `trigger_export" not in summary["conclusion"].lower()


def test_repo_export_first_live_writer_feasibility_conclusion_keeps_local_live_and_rollback_slices_narrow():
    module = _load_module()
    summary = _summary(module)

    assert "isolated local repo-head rust export live proof now exists" in summary["conclusion"].lower()
    assert "local repo-head export rollback discoverability supplement now also exists" in summary["conclusion"].lower()
    assert "same narrow exact-match drill shape" in summary["conclusion"].lower()
    assert "rollback discoverability after a real export owner flip remain missing" in summary["conclusion"].lower()


def test_candidate_write_domain_catalog_without_export_lane_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "    ExportArtifact,\n",
            "",
            1,
        ).replace(
            "        Self::ExportArtifact,\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_domain_catalog_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_candidate_write_domain_catalog_without_restore_trigger_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=candidate_write.replace(
            "    RestoreTrigger,\n",
            "",
            1,
        ).replace(
            "        Self::RestoreTrigger,\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_domain_catalog_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_public_api_mod_without_export_write_route_fails_audit():
    module = _load_module()
    public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_api_mod.replace(
            '.route("/api/v1/data/export", post(backup::trigger_export))\n',
            "",
            1,
        ),
    )

    assert summary["stop_line"]["rust_route_surfaces_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_public_api_mod_without_export_download_route_fails_audit():
    module = _load_module()
    public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_api_mod.replace(
            '.route(\n            "/api/v1/data/export/{job_id}/download",\n            get(backup::download_export),\n        )\n',
            "",
            1,
        ),
    )

    assert summary["stop_line"]["rust_route_surfaces_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_router_trigger_export_missing_candidate_write_non_python_boundary_fails_audit():
    module = _load_module()
    backup_router_test = (REPO_ROOT / "backend/tests/api/test_backup_router.py").read_text()
    summary = _summary(
        module,
        backup_router_test=backup_router_test.replace(
            "async def test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue(",
            "async def removed_non_python_boundary_test(",
            1,
        ),
    )

    assert summary["stop_line"]["router_candidate_write_non_python_writer_boundary_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_python_router_missing_export_enqueue_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "await export_user_task.kiq(str(user.id), str(job.id))",
            "await enqueue_elsewhere(str(user.id), str(job.id))",
            1,
        ),
    )

    assert summary["stop_line"]["python_export_owner_chain_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_python_catalog_without_public_job_visibility_fails_audit():
    module = _load_module()
    backup_catalog = (REPO_ROOT / "backend/app/services/backup_catalog.py").read_text()
    summary = _summary(
        module,
        backup_catalog=backup_catalog.replace(
            "def public_job_result(job: AsyncJob) -> dict | None:",
            "def private_job_result(job: AsyncJob) -> dict | None:",
            1,
        ),
    )

    assert summary["stop_line"]["python_export_owner_chain_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_phase5_missing_export_first_feasibility_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py",
            "removed_batch_a_export_first_live_writer_feasibility.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_phase5_missing_export_local_rollback_supplement_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
            ".omx/artifacts/missing-export-rollback-supplement/summary-live.json",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_readme_missing_export_first_feasibility_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`",
            "`removed_batch_a_export_first_live_writer_feasibility.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_verification_missing_export_first_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index(
        "## Batch A export-first live writer feasibility audit"
    )
    section_end = verification.index("## Storage/artifact blocker truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove storage/artifact ownership handoff",
                "does **not** prove artifact progress",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_readme_missing_export_worker_published_pair_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends\n  to `blackbox-rust-export-worker`",
            "no publish-ready proof language",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_verification_missing_export_worker_published_pair_stopline_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index(
        "## Batch A export-first live writer feasibility audit"
    )
    section_end = verification.index("## Batch A backup-writer feasibility audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`",
                "no publish-ready proof language",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_readme_missing_export_local_rollback_supplement_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
            ".omx/artifacts/missing-export-rollback-supplement/summary-live.json",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_verification_missing_export_local_rollback_supplement_stopline_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index(
        "## Batch A export-first live writer feasibility audit"
    )
    section_end = verification.index("## Batch A backup-writer feasibility audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
                ".omx/artifacts/missing-export-rollback-supplement/summary-live.json",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_export_history_contract_without_completed_download_ready_fails_audit():
    module = _load_module()
    export_history = (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_export_history=export_history.replace(
            'name: "completed_export_history_exposes_download_ready".to_string(),',
            'name: "completed_export_history_no_longer_exposes_download_ready".to_string(),',
            1,
        ),
    )

    assert summary["stop_line"]["rust_lookup_ports_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_public_job_status_lookup_without_backup_type_fails_audit():
    module = _load_module()
    job_status_lookup = (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_backup_job_status_lookup=job_status_lookup.replace(
            'const SUPPORTED_PUBLIC_JOB_TYPES: [&str; 4] = ["backup", "export", "restore", "import"];',
            'const SUPPORTED_PUBLIC_JOB_TYPES: [&str; 3] = ["export", "restore", "import"];',
            1,
        ),
    )

    assert summary["stop_line"]["rust_lookup_ports_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_rust_export_history_lookup_without_no_follow_guard_fails_audit():
    module = _load_module()
    export_history_lookup = (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history_lookup.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_export_history_lookup=export_history_lookup.replace(
            "export_file_exists_no_follow(&self.export_file_path(user_id, job_id))",
            "self.export_file_path(user_id, job_id).exists()",
            1,
        ),
    )

    assert summary["stop_line"]["rust_lookup_ports_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_public_backup_handler_without_failed_export_sanitized_shape_fails_audit():
    module = _load_module()
    public_api_backup = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_backup=public_api_backup.replace(
            '"error_message": "Export failed. Please try again. If the problem persists, contact support.",',
            '"error_message": "traceback should stay private",',
            1,
        ),
    )

    assert summary["stop_line"]["rust_route_surfaces_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_rust_export_runtime_without_worker_payload_attribution_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_api_candidate_write=candidate_write.replace(
            "    fn export_execute_payload_uses_rust_worker_task_name() {\n",
            "    fn export_execute_payload_lost_dedicated_worker_task_name() {\n",
            1,
        ),
    )

    assert summary["stop_line"]["rust_runtime_attribution_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_rust_export_runtime_without_same_artifact_trace_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_api_candidate_write=candidate_write.replace(
            "    async fn export_runtime_traces_start_queue_and_execute_for_same_artifact() {\n",
            "    async fn export_runtime_trace_no_longer_couples_same_artifact() {\n",
            1,
        ),
    )

    assert summary["stop_line"]["rust_runtime_attribution_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False


def test_python_export_trigger_without_no_python_task_assertion_fails_audit():
    module = _load_module()
    router_test = (REPO_ROOT / "backend/tests/api/test_backup_router.py").read_text()
    target = (
        "async def test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue("
    )
    start = router_test.index(target)
    assertion = "    mock_db.add.assert_not_called()\n"
    assertion_index = router_test.index(assertion, start)
    summary = _summary(
        module,
        backup_router_test=router_test[:assertion_index]
        + router_test[assertion_index + len(assertion) :],
    )

    assert summary["stop_line"]["router_candidate_write_non_python_writer_boundary_ready"] is False
    assert summary["stop_line"]["batch_a_export_first_live_writer_feasibility_ready"] is False
