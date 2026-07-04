#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MAIN_APP = REPO_ROOT / "backend/app/main.py"
CHARACTERS_ROUTER = REPO_ROOT / "backend/app/routers/characters.py"
CALENDAR_ROUTER = REPO_ROOT / "backend/app/routers/calendar.py"
STICKERS_ROUTER = REPO_ROOT / "backend/app/routers/stickers.py"
USER_PROFILES_ROUTER = REPO_ROOT / "backend/app/routers/user_profiles.py"
PROMPTS_ROUTER = REPO_ROOT / "backend/app/routers/prompts.py"
PROMPT_SCHEMES_ROUTER = REPO_ROOT / "backend/app/routers/prompt_schemes.py"
MODEL_PRESETS_ROUTER = REPO_ROOT / "backend/app/routers/model_presets.py"
MODEL_CONFIG_ROUTER = REPO_ROOT / "backend/app/routers/model_config.py"
ERROR_REPORTS_ROUTER = REPO_ROOT / "backend/app/routers/error_reports.py"
CHARACTER_SERVICE = REPO_ROOT / "backend/app/services/character.py"
STICKER_SERVICE = REPO_ROOT / "backend/app/services/sticker.py"
USER_PROFILE_SERVICE = REPO_ROOT / "backend/app/services/user_profile.py"
PROMPT_SERVICE = REPO_ROOT / "backend/app/services/prompt.py"
MODEL_PRESET_SERVICE = REPO_ROOT / "backend/app/services/model_preset.py"
MODEL_CONFIG_SERVICE = REPO_ROOT / "backend/app/services/model_config.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
LONG_TAIL_CRUD_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/long-tail-crud-current/summary.json"
)


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-long-tail-crud-owner-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _has_none(text: str, *needles: str) -> bool:
    return all(needle not in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_main_app(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "main_app_does_not_mount_long_tail_public_routers": _has_none(
            normalized,
            "app.include_router(calendar.router)",
            "app.include_router(characters.router)",
            "app.include_router(stickers.router)",
            "app.include_router(model_config.router)",
            "app.include_router(model_presets.router)",
            "app.include_router(prompt_schemes.router)",
            "app.include_router(prompts.router)",
            "app.include_router(user_profiles.router)",
            "app.include_router(error_reports.router)",
        ),
        "main_app_does_not_import_long_tail_public_routers": _has_none(
            normalized,
            "app.routers.calendar",
            "app.routers.characters",
            "app.routers.stickers",
            "app.routers.model_config",
            "app.routers.model_presets",
            "app.routers.prompt_schemes",
            "app.routers.prompts",
            "app.routers.user_profiles",
            "app.routers.error_reports",
            "from app.routers import calendar",
            "from app.routers import characters",
            "from app.routers import stickers",
            "from app.routers import model_config",
            "from app.routers import model_presets",
            "from app.routers import prompt_schemes",
            "from app.routers import prompts",
            "from app.routers import user_profiles",
            "from app.routers import error_reports",
        ),
    }


def audit_routers(
    *,
    characters_router: str,
    calendar_router: str,
    stickers_router: str,
    user_profiles_router: str,
    prompts_router: str,
    prompt_schemes_router: str,
    model_presets_router: str,
    model_config_router: str,
    error_reports_router: str,
) -> dict[str, bool]:
    return {
        "characters_router_keeps_python_crud_and_binding_logic": _has_all(
            _normalize(characters_router),
            'router = APIRouter(prefix="/api/v1/characters", tags=["characters"])',
            "await ensure_default_prompt_templates(db, user.id)",
            "await ensure_default_prompt_schemes(db, user.id)",
            "await ensure_default_fill_scheme(db, user.id)",
            "await upsert_auto_fill_config(",
        ),
        "calendar_router_keeps_python_anniversary_crud_logic": _has_all(
            _normalize(calendar_router),
            'router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])',
            "async def get_calendar_month(",
            "async def create_anniversary(",
            "async def update_anniversary(",
            "async def delete_anniversary(",
        ),
        "stickers_router_keeps_python_pack_sticker_and_autotag_logic": _has_all(
            _normalize(stickers_router),
            'router = APIRouter(prefix="/api/v1/stickers", tags=["stickers"])',
            "async def create_pack(",
            "async def add_sticker(",
            "async def search_stickers(",
            "async def auto_tag(",
        ),
        "user_profiles_router_keeps_python_profile_crud_logic": _has_all(
            _normalize(user_profiles_router),
            'router = APIRouter(prefix="/api/v1/user-profiles", tags=["user-profiles"])',
            "async def create_profile(",
            "async def list_profiles(",
            "async def update_profile(",
            "async def set_default(",
        ),
        "prompts_router_keeps_python_template_block_preview_logic": _has_all(
            _normalize(prompts_router),
            'router = APIRouter(prefix="/api/v1/prompts", tags=["prompts"])',
            "async def list_templates(",
            "async def create_template(",
            "async def create_block(",
            "async def render_preview(",
            "summarize_text_metrics",
        ),
        "prompt_schemes_router_keeps_python_scheme_crud_logic": _has_all(
            _normalize(prompt_schemes_router),
            'router = APIRouter(prefix="/api/v1/prompt-schemes", tags=["prompt-schemes"])',
            "async def list_prompt_schemes(",
            "async def create_prompt_scheme(",
            "async def update_prompt_scheme(",
            "async def get_bound_characters(",
        ),
        "model_presets_router_keeps_python_preset_and_validation_logic": _has_all(
            _normalize(model_presets_router),
            'router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])',
            "async def list_presets(",
            "async def get_preset(",
            "async def validate_preset(",
            "validate_api_key",
            "decrypt_api_key",
        ),
        "model_config_router_keeps_python_settings_models_logic": _has_all(
            _normalize(model_config_router),
            'router = APIRouter(prefix="/api/v1/settings/models", tags=["model-config"])',
            "async def list_model_profiles(",
            "async def get_model_profile(",
            "async def upsert_model_profile(",
            "async def _with_embedding_warning(",
        ),
        "error_reports_router_keeps_python_report_ingress_logic": _has_all(
            _normalize(error_reports_router),
            'router = APIRouter(prefix="/api/v1/error-reports", tags=["error-reports"])',
            "async def create_error_report(",
            "await report_error(",
            'return {"status": "reported"}',
        ),
    }


def audit_services(
    *,
    character_service: str,
    sticker_service: str,
    user_profile_service: str,
    prompt_service: str,
    model_preset_service: str,
    model_config_service: str,
    error_log_service: str,
) -> dict[str, bool]:
    return {
        "services_keep_python_product_logic_and_persistence": all(
            [
                _has_all(
                    _normalize(character_service),
                    "async def fill_default_scheme_ids(",
                    "async def validate_template_bindings(",
                    "async def validate_scheme_bindings(",
                ),
                _has_all(
                    _normalize(sticker_service),
                    "async def match_sticker_by_keyword(",
                    "async def resolve_sticker_markers(",
                    "async def auto_tag_sticker(",
                ),
                _has_all(
                    _normalize(user_profile_service),
                    "async def create_user_profile(",
                    "async def update_user_profile(",
                    "async def set_default_profile(",
                ),
                _has_all(
                    _normalize(prompt_service),
                    "def resolve_variables(",
                    "def resolve_variables_with_segments(",
                    "class RenderedBlock:",
                ),
                _has_all(
                    _normalize(model_preset_service),
                    "async def resolve_request_preset_type(",
                    "async def canonicalize_stored_preset_type(",
                ),
                _has_all(
                    _normalize(model_config_service),
                    "async def validate_preset_matches_task(",
                    "async def get_accessible_model_preset(",
                    "async def list_effective_model_profiles(",
                ),
                _has_all(
                    _normalize(error_log_service),
                    "async def report_error(",
                    "async def cleanup_old_error_logs(",
                    "@broker.task async def cleanup_error_logs_task(",
                    "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
                    "python_error_log_cleanup_worker_disabled",
                ),
            ]
        ),
        "error_log_background_task_nuance_stays_python_and_separate": _has_all(
            _normalize(error_log_service),
            "@broker.task async def cleanup_error_logs_task(",
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "python_error_log_cleanup_worker_disabled",
            "deleted_count = await cleanup_old_error_logs(",
            'logger.info("Cleanup: deleted %d error logs older than %d days"',
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_records_long_tail_route_family_retirement": _has_all(
            normalized,
            "| `/api/v1/error-reports` frontend error report create | Rust-owned route-family (gateway exact-match → Rust; no Python error-report rollback target)",
            "Python FastAPI: `backend/app/main.py` intentionally does not import or include `error_reports.router`",
            "| `/api/v1/prompts/variables`, `/api/v1/prompts/templates`, `/api/v1/prompts/render-preview`, and `/api/v1/prompt-schemes` prompt catalogs/writes | Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)",
            "no longer imports or includes `backend/app/routers/prompts.py` or `backend/app/routers/prompt_schemes.py`",
            "| `/api/v1/model-presets` and `/api/v1/settings/models` read/write/validation/assignment model-settings catalog | Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)",
            "no longer imports or includes `backend/app/routers/model_presets.py` or `backend/app/routers/model_config.py`",
            "| `/api/v1/user-profiles` user profile CRUD/default | Rust-owned route-family (gateway prefix → Rust; no Python user-profile rollback target)",
            "Python app no longer mounts `backend/app/routers/user_profiles.py`",
            "| `/api/v1/calendar` anniversary write routes | Rust-owned route-family (gateway regex → Rust; no mounted Python rollback)",
            "| `/api/v1/calendar` month/festival reads | Rust-owned route-family (gateway regex GET/OPTIONS → Rust; no mounted Python rollback)",
            "| `/api/v1/stickers` route-family | Rust-owned route-family (gateway exact/regex CRUD/search/match + POST/OPTIONS auto-tag → Rust; no mounted Python sticker rollback target)",
            "| `/api/v1/characters` memory-toggle writes | Rust-owned route-family (gateway regex memory-toggle exception → Rust; no mounted Python characters rollback target)",
            "| `/api/v1/characters` list/detail + exact DELETE + create/update writes except memory toggles | Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python characters rollback target)",
            "| long-tail CRUD | not part of first write-owner proof |",
        ),
        "manifest_preserves_residual_nonclaims_after_retirement": _has_all(
            normalized,
            "generated-image runtime",
            "media auto-tag/Vision side effects",
            "broad storage/artifact",
            "cron generation, TaskIQ diary worker execution, and residual runtime ownership",
            "cron generation, TaskIQ moment publish/AI-reply worker execution, and residual runtime ownership",
            "auto_fill_if_due",
            "table_fill-all",
            "worker runtime execution",
            "writeback finalize/result shaping",
            "storage/artifact handoff",
            "approval/review closure",
            "Phase 5 decommission",
            "Python retirement",
        ),
        "manifest_does_not_reintroduce_old_python_owned_long_tail_row": _has_none(
            normalized,
            "remaining long-tail CRUD remains explicitly Python-owned",
            "Python FastAPI still mounts the remaining long-tail CRUD routers",
            "Python router still mounted for rollback",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_long_tail_route_family_retirement": _has_all(
            normalized,
            "**long-tail CRUD owner-boundary re-evaluation** is now treated as closed",
            "long-tail public route-family retirement truth is explicit",
            "`backend/app/main.py` no longer imports or mounts the long-tail public routers",
            "characters, calendar, stickers, user-profiles, provider/model/prompt/settings, and exact error-report create are Rust-owned public route families with no mounted Python rollback target",
            "Python `cleanup_error_logs_task`",
            "no generated-image/media Vision or broad storage/artifact ownership handoff",
            "no cron/TaskIQ diary or moments runtime handoff",
            "no auto_fill_if_due/table_fill-all/writeback finalize ownership transfer",
            "no approval/review closure",
            "no Phase 5 decommission",
            "no Python retirement",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_long_tail_crud_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_long_tail_crud_owner_truth.py`",
            "`backend/app/main.py`",
            "`backend/app/routers/characters.py`",
            "`backend/app/routers/calendar.py`",
            "`backend/app/routers/stickers.py`",
            "`backend/app/routers/user_profiles.py`",
            "`backend/app/routers/prompts.py`",
            "`backend/app/routers/prompt_schemes.py`",
            "`backend/app/routers/model_presets.py`",
            "`backend/app/routers/model_config.py`",
            "`backend/app/routers/error_reports.py`",
            "`backend/app/services/error_log.py`",
            "`route-owner-manifest-v0.md`",
            "`phase3-prereq-execution-plan.md`",
        ),
        "readme_keeps_long_tail_crud_nonclaims_explicit": _has_all(
            normalized,
            "The long-tail CRUD owner-boundary truth audit records Rust-owned public route-family retirement for characters, calendar, stickers, user-profiles, provider/model/prompt/settings, and exact error-report create with no mounted Python rollback targets",
            "**not** generated-image/media Vision or broad storage/artifact ownership handoff",
            "**not** cron/TaskIQ diary or moments runtime handoff",
            "**not** auto_fill_if_due/table_fill-all/writeback finalize ownership transfer",
            "**not** approval/review closure",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Long-tail CRUD owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_long_tail_crud_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_long_tail_crud_owner_truth.py --artifacts-dir .omx/artifacts/long-tail-crud-owner-truth-audit",
            "backend/app/main.py",
            "backend/app/routers/characters.py",
            "backend/app/routers/calendar.py",
            "backend/app/routers/stickers.py",
            "backend/app/routers/user_profiles.py",
            "backend/app/routers/prompts.py",
            "backend/app/routers/prompt_schemes.py",
            "backend/app/routers/model_presets.py",
            "backend/app/routers/model_config.py",
            "backend/app/routers/error_reports.py",
            "backend/app/services/error_log.py",
            "route-owner-manifest-v0.md",
            "phase3-prereq-execution-plan.md",
        ),
        "verification_keeps_long_tail_crud_stop_line": _has_all(
            section,
            "does **not** prove generated-image/media Vision or broad storage/artifact ownership handoff",
            "does **not** prove cron/TaskIQ diary or moments runtime handoff",
            "does **not** prove auto_fill_if_due/table_fill-all/writeback finalize ownership transfer",
            "does **not** prove approval/review closure",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def long_tail_crud_current_summary_gates(
    long_tail_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not long_tail_summary:
        return {
            "long_tail_crud_current_ready": False,
            "long_tail_route_family_retirement_ready": False,
            "exact_error_report_route_family_ready": False,
            "cleanup_runtime_boundary_ready": False,
            "long_tail_crud_dependency_chain_ready": False,
            "long_tail_crud_nonclaims_preserved": False,
        }

    route_family_retirement_ready = _evidence_ref_ready(
        long_tail_summary.get("long_tail_route_family_retirement")
    )
    error_report_route_family_ready = _evidence_ref_ready(
        long_tail_summary.get("exact_error_report_route_family")
    )
    cleanup_runtime_boundary_ready = _evidence_ref_ready(
        long_tail_summary.get("cleanup_runtime_boundary")
    )

    stop_line = long_tail_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("long_tail_crud_owner_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
    )

    non_claims = " ".join(long_tail_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove generated-image/media Vision or broad storage/artifact ownership handoff."
        in non_claims
        and "It does not prove cron/TaskIQ diary or moments runtime handoff."
        in non_claims
        and "It does not prove auto_fill_if_due/table_fill-all/writeback finalize ownership transfer."
        in non_claims
        and "It does not prove approval/review closure."
        in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        route_family_retirement_ready
        and error_report_route_family_ready
        and cleanup_runtime_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "long_tail_crud_current_ready": current_ready,
        "long_tail_route_family_retirement_ready": route_family_retirement_ready,
        "exact_error_report_route_family_ready": error_report_route_family_ready,
        "cleanup_runtime_boundary_ready": cleanup_runtime_boundary_ready,
        "long_tail_crud_dependency_chain_ready": dependency_ready,
        "long_tail_crud_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    main_app: str,
    characters_router: str,
    calendar_router: str,
    stickers_router: str,
    user_profiles_router: str,
    prompts_router: str,
    prompt_schemes_router: str,
    model_presets_router: str,
    model_config_router: str,
    error_reports_router: str,
    character_service: str,
    sticker_service: str,
    user_profile_service: str,
    prompt_service: str,
    model_preset_service: str,
    model_config_service: str,
    error_log_service: str,
    route_owner_manifest: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    long_tail_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    main_checks = audit_main_app(main_app)
    router_checks = audit_routers(
        characters_router=characters_router,
        calendar_router=calendar_router,
        stickers_router=stickers_router,
        user_profiles_router=user_profiles_router,
        prompts_router=prompts_router,
        prompt_schemes_router=prompt_schemes_router,
        model_presets_router=model_presets_router,
        model_config_router=model_config_router,
        error_reports_router=error_reports_router,
    )
    service_checks = audit_services(
        character_service=character_service,
        sticker_service=sticker_service,
        user_profile_service=user_profile_service,
        prompt_service=prompt_service,
        model_preset_service=model_preset_service,
        model_config_service=model_config_service,
        error_log_service=error_log_service,
    )
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    long_tail_current = long_tail_crud_current_summary_gates(long_tail_summary)

    stop_line = {
        "main_app_ready": all(main_checks.values()),
        "routers_ready": all(router_checks.values()),
        "services_ready": all(service_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["long_tail_crud_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "long_tail_crud_owner_truth_ready" and not ok
    ]
    if stop_line["long_tail_crud_owner_truth_ready"]:
        conclusion = (
            "Long-tail CRUD owner-boundary truth is explicit and executable across "
            "the Python FastAPI no-mounted-rollback boundary, the compatibility/reference "
            "routers/services, the route-owner manifest, the Phase 3 stop-line, the "
            "README index, and the verification map. The repo records long-tail public "
            "route-family retirement for characters, calendar, stickers, user-profiles, "
            "provider/model/prompt/settings, and exact error-report create with no mounted "
            "Python rollback target, while generated-image/media storage, cron/TaskIQ "
            "diary/moments runtime, auto_fill_if_due/table_fill-all/writeback finalize, "
            "approval/review closure, Phase 5, and Python retirement remain nonclaims."
        )
    else:
        conclusion = (
            "Long-tail CRUD owner-boundary truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "main_app": display_path(MAIN_APP),
            "characters_router": display_path(CHARACTERS_ROUTER),
            "calendar_router": display_path(CALENDAR_ROUTER),
            "stickers_router": display_path(STICKERS_ROUTER),
            "user_profiles_router": display_path(USER_PROFILES_ROUTER),
            "prompts_router": display_path(PROMPTS_ROUTER),
            "prompt_schemes_router": display_path(PROMPT_SCHEMES_ROUTER),
            "model_presets_router": display_path(MODEL_PRESETS_ROUTER),
            "model_config_router": display_path(MODEL_CONFIG_ROUTER),
            "error_reports_router": display_path(ERROR_REPORTS_ROUTER),
            "character_service": display_path(CHARACTER_SERVICE),
            "sticker_service": display_path(STICKER_SERVICE),
            "user_profile_service": display_path(USER_PROFILE_SERVICE),
            "prompt_service": display_path(PROMPT_SERVICE),
            "model_preset_service": display_path(MODEL_PRESET_SERVICE),
            "model_config_service": display_path(MODEL_CONFIG_SERVICE),
            "error_log_service": display_path(ERROR_LOG_SERVICE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "long_tail_crud_current_summary": display_path(
                LONG_TAIL_CRUD_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "main_app": main_checks,
            "routers": router_checks,
            "services": service_checks,
            "route_owner_manifest": manifest_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
            "long_tail_crud_current": long_tail_current,
        },
        "long_tail_crud_current": long_tail_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether long-tail CRUD owner-boundary truth stays explicit "
            "and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        main_app=_read(MAIN_APP),
        characters_router=_read(CHARACTERS_ROUTER),
        calendar_router=_read(CALENDAR_ROUTER),
        stickers_router=_read(STICKERS_ROUTER),
        user_profiles_router=_read(USER_PROFILES_ROUTER),
        prompts_router=_read(PROMPTS_ROUTER),
        prompt_schemes_router=_read(PROMPT_SCHEMES_ROUTER),
        model_presets_router=_read(MODEL_PRESETS_ROUTER),
        model_config_router=_read(MODEL_CONFIG_ROUTER),
        error_reports_router=_read(ERROR_REPORTS_ROUTER),
        character_service=_read(CHARACTER_SERVICE),
        sticker_service=_read(STICKER_SERVICE),
        user_profile_service=_read(USER_PROFILE_SERVICE),
        prompt_service=_read(PROMPT_SERVICE),
        model_preset_service=_read(MODEL_PRESET_SERVICE),
        model_config_service=_read(MODEL_CONFIG_SERVICE),
        error_log_service=_read(ERROR_LOG_SERVICE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        long_tail_summary=_read_json_if_exists(LONG_TAIL_CRUD_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[long-tail-crud-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["long_tail_crud_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
