from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_moments_diary_cron_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_moments_diary_cron_owner_truth",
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
        "moments_service": (REPO_ROOT / "backend/app/services/moments.py").read_text(),
        "diary_service": (REPO_ROOT / "backend/app/services/diary.py").read_text(),
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "diary_router": (REPO_ROOT / "backend/app/routers/diary.py").read_text(),
        "diary_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
        ).read_text(),
        "moments_router": (REPO_ROOT / "backend/app/routers/moments.py").read_text(),
        "moments_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
        ).read_text(),
        "public_api_mod_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase3_execution_plan": (
            REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_moments_diary_cron_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "moments_service_ready": True,
        "diary_service_ready": True,
        "taskiq_scheduler_ready": True,
        "public_handler_prep_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "moments_diary_cron_owner_truth_ready": True,
    }
    assert "moments/diary cron owner-boundary truth is explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_handler_prep_is_unmounted_and_guarded"
    ] is True
    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_handler_prep_is_unmounted_and_guarded"
    ] is True


def test_moments_service_missing_cron_schedule_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            '@broker.task(schedule=[{"cron": "* * * * *"}])',
            "@broker.task",
            1,
        ),
    )

    assert summary["stop_line"]["moments_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_service_missing_fixed_time_gate_fails_audit():
    module = _load_module()
    diary = (REPO_ROOT / "backend/app/services/diary.py").read_text()
    summary = _summary(
        module,
        diary_service=diary.replace(
            "if not _is_fixed_time_hit(user_now, rule.time):",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["diary_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_route_owner_manifest_missing_cron_exclusion_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| moments / diary cron domains | cron and auto-post semantics still Python-owned |",
            "| moments / diary cron domains | ready for migration |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_public_handler_prep_rejects_gateway_mounted_route():
    module = _load_module()
    summary = _summary(
        module,
        public_api_mod_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text() + '\n.route("/api/v1/diary", get(diary::get_diary_by_date))\n',
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_handler_prep_is_unmounted_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_diary_public_handler_prep_missing_query_guard_fails_audit():
    module = _load_module()
    diary_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
    ).read_text()
    summary = _summary(
        module,
        diary_public_api_rs=diary_public_api_rs.replace(
            "diary_public_handler_prep_is_read_only_query_shape",
            "diary_public_handler_prep_query_shape_removed",
            1,
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_handler_prep_is_unmounted_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_handler_prep_rejects_gateway_mounted_route():
    module = _load_module()
    summary = _summary(
        module,
        public_api_mod_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text() + '\n.route("/api/v1/moments/feed", get(moments::get_moments_feed))\n',
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_handler_prep_is_unmounted_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_handler_prep_missing_interaction_query_guard_fails_audit():
    module = _load_module()
    moments_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_public_api_rs=moments_public_api_rs.replace(
            "moments_public_handler_prep_is_read_only_query_shape",
            "moments_public_handler_prep_query_shape_removed",
            1,
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_handler_prep_is_unmounted_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_diary_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    diary_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
    ).read_text()
    for sentinel in (
        "get_diary_by_date_valid_request_reaches_db_pool_boundary",
        "list_diary_entries_valid_request_reaches_db_pool_boundary",
        "list_diary_dates_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            diary_public_api_rs=diary_public_api_rs.replace(
                sentinel,
                "diary_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["public_handler_prep"][
            "rust_diary_read_handler_prep_is_unmounted_and_guarded"
        ] is False
        assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    moments_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
    ).read_text()
    for sentinel in (
        "get_moments_feed_valid_request_reaches_db_pool_boundary",
        "list_interactions_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            moments_public_api_rs=moments_public_api_rs.replace(
                sentinel,
                "moments_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["public_handler_prep"][
            "rust_moments_read_handler_prep_is_unmounted_and_guarded"
        ] is False
        assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_phase3_execution_plan_missing_scheduler_stop_line_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "wired directly to the Python broker",
            "wired directly to Rust",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_readme_missing_moments_diary_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
            "`removed_moments_diary_cron_owner_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_verification_missing_auto_generation_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove auto-post or auto-generation handoff",
            "does **not** prove generation state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False
