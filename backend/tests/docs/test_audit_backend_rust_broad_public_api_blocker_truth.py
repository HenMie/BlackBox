from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_broad_public_api_blocker_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_broad_public_api_blocker_truth",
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
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "public_auth_gateway_verification": (
            REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
        ).read_text(),
        "public_backup_read_gateway_verification": (
            REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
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


def test_repo_broad_public_api_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "gateway_ready": True,
        "entrypoint_ready": True,
        "python_main_ready": True,
        "manifest_ready": True,
        "gateway_docs_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "broad_public_api_blocker_truth_ready": True,
    }
    assert "default public `/api` surface lands on rust" in summary[
        "conclusion"
    ].lower()
    assert summary["phase_f_readiness"][
        "current_default_public_api_owner"
    ] == "Rust via DEFAULT_API_UPSTREAM"
    assert summary["phase_f_readiness"]["phase_f_broad_cutover_ready"] is True
    assert summary["phase_f_readiness"]["leader_only_f3_cutover_allowed_now"] is True
    assert summary["broad_public_api_cutover_current"] == {
        "broad_public_api_cutover_current_ready": True,
        "gateway_default_cutover_ready": True,
        "route_family_owner_transfer_ready": True,
        "cutover_dependency_chain_ready": True,
        "broad_public_api_nonclaims_preserved": True,
    }
    assert summary["p0_p3_status_current_partial_progress"] == {
        "p0_p3_status_current_partial_progress_ready": False,
        "p0_p3_status_truth_ready": False,
        "phase5_blocker_current_partial_progress_ready": False,
        "phase5_blocker_truth_ready": False,
        "python_retirement_current_partial_progress_ready": False,
        "python_retirement_blocker_truth_ready": False,
        "phase5_current_partial_progress_ready": False,
        "phase5_completion_truth_ready": False,
        "phase5_completion_still_blocked": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase_f_broad_cutover_still_blocked": False,
        "leader_only_f3_cutover_still_blocked": False,
        "storage_artifact_partial_progress_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "python_retirement_still_blocked": False,
        "safe_current_lane_still_bounded_prep": False,
        "remaining_flow_plan_still_approval_first_only": False,
        "phase_e_g_gap_closure_still_blocked": False,
    }


def test_p0_p3_partial_progress_artifact_tracks_blocker_fields():
    module = _load_module()

    assert module.P0_P3_STATUS_CURRENT_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "p0-p3-after-phase5-blocker-fields-v3"
        / "summary.json"
    )


def _p0_p3_status_partial_progress_summary():
    return {
        "stop_line": {
            "p0_p3_status_truth_ready": True,
        },
        "phase5_blocker_current_partial_progress": {
            "phase5_blocker_current_partial_progress_ready": True,
            "phase5_blocker_truth_ready": True,
            "python_retirement_current_partial_progress_ready": True,
            "python_retirement_blocker_truth_ready": True,
            "phase5_current_partial_progress_ready": True,
            "phase5_completion_truth_ready": True,
            "phase5_completion_still_blocked": True,
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
        },
    }


def test_p0_p3_status_partial_progress_is_blocker_context_only():
    module = _load_module()
    summary = _summary(
        module,
        p0_p3_status_partial_progress_summary=(
            _p0_p3_status_partial_progress_summary()
        ),
    )

    assert summary["p0_p3_status_current_partial_progress"] == {
        "p0_p3_status_current_partial_progress_ready": True,
        "p0_p3_status_truth_ready": True,
        "phase5_blocker_current_partial_progress_ready": True,
        "phase5_blocker_truth_ready": True,
        "python_retirement_current_partial_progress_ready": True,
        "python_retirement_blocker_truth_ready": True,
        "phase5_current_partial_progress_ready": True,
        "phase5_completion_truth_ready": True,
        "phase5_completion_still_blocked": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase_f_broad_cutover_still_blocked": True,
        "leader_only_f3_cutover_still_blocked": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
    }
    assert summary["phase_f_readiness"]["phase_f_broad_cutover_ready"] is True
    assert summary["broad_public_api_cutover_current"][
        "broad_public_api_cutover_current_ready"
    ] is True
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_p0_p3_status_partial_progress_rejects_cutover_overclaim():
    module = _load_module()
    p0_summary = _p0_p3_status_partial_progress_summary()
    p0_summary["phase5_blocker_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] = False

    summary = _summary(module, p0_p3_status_partial_progress_summary=p0_summary)

    assert summary["p0_p3_status_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] is False
    assert summary["p0_p3_status_current_partial_progress"][
        "p0_p3_status_current_partial_progress_ready"
    ] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_p0_p3_status_partial_progress_rejects_f3_cutover_overclaim():
    module = _load_module()
    p0_summary = _p0_p3_status_partial_progress_summary()
    p0_summary["phase5_blocker_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] = False

    summary = _summary(module, p0_p3_status_partial_progress_summary=p0_summary)

    assert summary["p0_p3_status_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] is False
    assert summary["p0_p3_status_current_partial_progress"][
        "p0_p3_status_current_partial_progress_ready"
    ] is False
    assert summary["phase_f_readiness"]["leader_only_f3_cutover_allowed_now"] is True
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def _broad_api_cutover_summary(*, route_transfer=None, non_claims=None):
    return {
        "gateway_default_cutover": {
            "default_api_upstream_flipped_to_rust": True,
            "evidence_ref": "broad-api/gateway-default-cutover.json",
        },
        "route_family_owner_transfer": route_transfer
        if route_transfer is not None
        else {
            "ready": True,
            "evidence_ref": "broad-api/route-family-owner-transfer.json",
        },
        "stop_line": {
            "broad_api_cutover_ready": True,
            "route_family_owner_transfer_ready": True,
            "storage_artifact_handoff_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "production_security_signoff_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove Python retirement.",
        ],
    }


def test_broad_public_api_cutover_summary_can_satisfy_current_cutover_only():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(),
    )

    assert summary["broad_public_api_cutover_current"] == {
        "broad_public_api_cutover_current_ready": True,
        "gateway_default_cutover_ready": True,
        "route_family_owner_transfer_ready": True,
        "cutover_dependency_chain_ready": True,
        "broad_public_api_nonclaims_preserved": True,
    }
    assert summary["phase_f_readiness"]["phase_f_broad_cutover_ready"] is True
    assert summary["phase_f_readiness"]["leader_only_f3_cutover_allowed_now"] is True
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_broad_public_api_cutover_summary_accepts_current_default_with_downstream_false_gates():
    module = _load_module()
    cutover_summary = {
        "gateway_default_cutover": {
            "default_api_upstream_flipped_to_rust": True,
            "evidence_ref": "docker-entrypoint.sh",
        },
        "route_family_owner_transfer": {
            "ready": True,
            "evidence_ref": "docs/backend-rust/route-owner-manifest-v0.md",
        },
        "stop_line": {
            "broad_api_cutover_current_ready": True,
            "broad_api_default_owner_current_ready": True,
            "route_family_owner_transfer_ready": True,
            "rollback_override_preserved": True,
            "downstream_false_gates_preserved": True,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "It does not prove restore/import runtime closeout.",
            "It does not prove runtime/scheduler handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove approval/review closure.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }

    summary = _summary(module, broad_api_cutover_summary=cutover_summary)

    assert summary["broad_public_api_cutover_current"] == {
        "broad_public_api_cutover_current_ready": True,
        "gateway_default_cutover_ready": True,
        "route_family_owner_transfer_ready": True,
        "cutover_dependency_chain_ready": True,
        "broad_public_api_nonclaims_preserved": True,
    }
    assert summary["phase_f_readiness"][
        "current_default_public_api_owner"
    ] == "Rust via DEFAULT_API_UPSTREAM"
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_broad_public_api_cutover_summary_rejects_missing_route_transfer_evidence():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(
            route_transfer={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["broad_public_api_cutover_current"][
        "route_family_owner_transfer_ready"
    ] is False
    assert summary["broad_public_api_cutover_current"][
        "broad_public_api_cutover_current_ready"
    ] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_broad_public_api_cutover_summary_rejects_python_retirement_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        broad_api_cutover_summary=_broad_api_cutover_summary(
            non_claims=["Broad API cutover proves Python retirement."],
        ),
    )

    assert summary["broad_public_api_cutover_current"][
        "broad_public_api_nonclaims_preserved"
    ] is False
    assert summary["broad_public_api_cutover_current"][
        "broad_public_api_cutover_current_ready"
    ] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is True


def test_phase_f_readiness_matrix_names_current_exceptions_and_python_families():
    module = _load_module()
    summary = _summary(module)
    readiness = summary["phase_f_readiness"]

    exception_routes = {
        row["route_family"] for row in readiness["hybrid_public_route_exceptions"]
    }
    assert exception_routes == {
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/usage/tokens",
        "/api/v1/user-profiles",
        "/api/v1/media metadata/upload/file-serving/delete",
        "/api/v1/providers/credentials CRUD + official validation",
        "/api/v1/prompts templates/blocks/render-preview + /api/v1/prompt-schemes",
        "/api/v1/model-presets + /api/v1/settings/models read/write/assignment",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
        "/api/v1/calendar anniversary writes",
        "/api/v1/calendar month/festival reads",
        "/api/v1/stickers route-family",
        "/api/v1/moments + /api/v1/diary public HTTP route-family",
        "/api/v1/conversations + chat import Rust-owned route-family",
        "/api/v1/memory GET reads + vector-clear DELETE + table-scheme CRUD + table-fill generate/apply + table-fill scheme/block writes + auto-config GET/PUT + rebuild control-plane + writeback status polling + health/audit/visibility support + record CRUD/search",
        "/api/v1/admin read plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log delete, cleanup trigger, and task-default assignment",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/data import trigger",
    }
    for row in readiness["hybrid_public_route_exceptions"]:
        if row["route_family"] in {
            "/api/v1/auth",
            "/api/v1/error-reports",
            "/api/v1/usage/tokens",
            "/api/v1/user-profiles",
            "/api/v1/providers/credentials CRUD + official validation",
            "/api/v1/prompts templates/blocks/render-preview + /api/v1/prompt-schemes",
            "/api/v1/model-presets + /api/v1/settings/models read/write/assignment",
            "/api/v1/characters memory-toggle writes",
                "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
                "/api/v1/media metadata/upload/file-serving/delete",
                "/api/v1/moments + /api/v1/diary public HTTP route-family",
                "/api/v1/stickers route-family",
                "/api/v1/memory GET reads + vector-clear DELETE + table-scheme CRUD + table-fill generate/apply + table-fill scheme/block writes + auto-config GET/PUT + rebuild control-plane + writeback status polling + health/audit/visibility support + record CRUD/search",
                "/api/v1/admin read plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log delete, cleanup trigger, and task-default assignment",
                "/api/v1/data backup public-read GET family",
            }:
            assert row["phase_f_status"] == (
                "route-family retired Python rollback target only; not broad cutover"
            )
        elif row["route_family"] == "/api/v1/conversations + chat import Rust-owned route-family":
            assert row["phase_f_status"] == (
                "route-family retired Python rollback; still not broad cutover"
            )
        else:
            assert row["phase_f_status"] == "exception only; not broad cutover"

    python_routes = {
        row["route_family"]
        for row in readiness["remaining_public_python_route_families"]
    }
    assert "/api/v1/conversations SSE/streaming message send/regeneration" not in python_routes
    assert "/api/v1/conversations message send/regeneration" not in python_routes
    assert "/api/v1/admin non-maintenance worker/runtime residual" not in python_routes
    for route in [
        "/api/v1/memory runtime residuals: table_fill-all worker runtime/auto_fill_if_due orchestration/writeback finalize/result shaping after public route-family mount retirement",
        "/api/v1/media generated-image runtime + auto-tag/Vision + broad storage residuals",
        "/api/v1/moments cron generation/AI-reply-worker/TaskIQ residual + /api/v1/diary cron generation/TaskIQ residual",
    ]:
        assert route in python_routes
    assert "Phase E storage/artifact handoff is not complete" in readiness["blocked_by"]
    assert "Python retirement is not complete" in readiness["blocked_by"]
    assert "F3 broad /api default owner flip is complete for public ingress" in readiness["safe_current_phase_f_lane"]


def test_gateway_missing_default_api_proxy_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "proxy_pass http://${REMOVED_DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_extra_untracked_public_rust_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location /api/ {\n",
            "        location ^~ /api/v1/admin/ {\n"
            "            proxy_pass http://${RUST_API_UPSTREAM};\n"
            "        }\n\n"
            "        location /api/ {\n",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_missing_exact_backup_trigger_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/data/backup {\n",
            "        location = /api/v1/data/backup-disabled {\n",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_wrong_exact_backup_trigger_upstream_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/data/backup {\n"
            "            proxy_pass http://${RUST_API_UPSTREAM};",
            "        location = /api/v1/data/backup {\n"
            "            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False



def test_gateway_missing_exact_restore_trigger_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/data/restore {\n",
            "        location = /api/v1/data/restore-disabled {\n",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_missing_calendar_anniversary_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {\n",
            "        location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries-disabled$\" {\n",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_wrong_calendar_anniversary_exception_upstream_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {\n"
            "            proxy_pass http://${RUST_API_UPSTREAM};",
            "        location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {\n"
            "            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_rejects_loose_uuid_rust_route_exceptions():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    replacements = (
        (
            "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" {",
            "location ~ \"^/api/v1/data/export/[0-9A-Fa-f-]+/download$\" {",
        ),
        (
            "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f-]+$\" {",
        ),
        (
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f-]+/memory-toggles$\" {",
        ),
        (
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f-]+/anniversaries$\" {",
        ),
        (
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f-]+/anniversaries/[0-9A-Fa-f-]+$\" {",
        ),
    )

    for canonical, loose in replacements:
        summary = _summary(module, nginx_conf=nginx_conf.replace(canonical, loose, 1))

        assert summary["stop_line"]["gateway_ready"] is False, loose
        assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_missing_media_metadata_list_exception_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/media {\n",
            "        location = /api/v1/media-disabled {\n",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_media_metadata_list_without_method_fallback_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "            error_page 418 = @default_api_upstream;\n"
            "            if ($request_method !~ ^(GET|OPTIONS)$) {\n"
            "                return 418;\n"
            "            }\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_gateway_wrong_exact_restore_trigger_upstream_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/data/restore {\n"
            "            proxy_pass http://${RUST_API_UPSTREAM};",
            "        location = /api/v1/data/restore {\n"
            "            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False

def test_entrypoint_missing_default_public_api_upstream_fails_audit():
    module = _load_module()
    entrypoint = (REPO_ROOT / "docker-entrypoint.sh").read_text()
    summary = _summary(
        module,
        entrypoint=entrypoint.replace(
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            1,
        ),
    )

    assert summary["stop_line"]["entrypoint_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_python_main_readding_backup_router_mount_fails_audit():
    module = _load_module()
    python_main = (REPO_ROOT / "backend/app/main.py").read_text()
    summary = _summary(
        module,
        python_main=python_main + "\napp.include_router(backup.router)\n",
    )

    assert summary["stop_line"]["python_main_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_manifest_missing_default_python_rule_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "- traffic owner = Python",
            "- traffic owner = Rust",
            1,
        ),
    )

    assert summary["stop_line"]["manifest_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_auth_doc_missing_default_api_boundary_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_auth_gateway_verification=doc.replace(
            "broader `location /api/` still points to `DEFAULT_API_UPSTREAM`",
            "route ownership handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_docs_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_backup_doc_missing_default_api_boundary_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_backup_read_gateway_verification=doc.replace(
            "Rolling this route family back by changing\n`BACKUP_READ_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM`\npublic `/api/` default unchanged",
            "backup route handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_docs_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_phase5_blockers_missing_broad_public_rust_default_phrase_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "DEFAULT_API_UPSTREAM status is handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_phase5_blockers_missing_broad_public_backup_exception_evidence_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "removed-public-backup-read-gateway-verification.md",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_readme_missing_broad_public_api_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_broad_public_api_blocker_truth.py`",
            "`removed_broad_public_api_blocker_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False


def test_verification_missing_broad_public_api_truth_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit",
            "python3 scripts/removed_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["broad_public_api_blocker_truth_ready"] is False
