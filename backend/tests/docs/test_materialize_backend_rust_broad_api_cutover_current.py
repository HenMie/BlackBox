from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts/materialize_backend_rust_broad_api_cutover_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_broad_api_cutover_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _phase5_current():
    return {
        "phase5_completion_current_ready": False,
        "stop_line": {
            "broad_public_api_cutover_ready": True,
            "remaining_python_router_retirement_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": False,
            "rust_only_production_verification_ready": False,
        },
    }


def _python_retirement_current():
    return {
        "current_binding_ready": True,
        "stop_line": {
            "phase5_completion_ready": False,
            "broad_public_api_cutover_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": False,
            "post_retirement_rollback_ready": False,
            "rust_only_production_verification_ready": False,
        },
    }


def _summary(module, **overrides):
    payload = {
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_completion_current": _phase5_current(),
        "python_retirement_current": _python_retirement_current(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_broad_api_cutover_current_binds_rust_default_without_retirement_overclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["summary_kind"] == "broad_api_cutover_current"
    assert summary["current_binding_ready"] is True
    assert summary["current_default_public_api_owner"] == (
        "Rust via DEFAULT_API_UPSTREAM"
    )
    assert summary["gateway_default_cutover"] == {
        "ready": True,
        "default_api_upstream_flipped_to_rust": True,
        "default_api_upstream_points_to": "RUST_API_UPSTREAM",
        "default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM",
        "location_api_uses_default_api_upstream": True,
        "evidence_ref": "docker-entrypoint.sh",
    }
    assert summary["rollback_override"] == {
        "explicit_default_api_upstream_override_preserved": True,
        "rollback_knob": "DEFAULT_API_UPSTREAM",
        "evidence_ref": "docs/backend-rust/route-owner-manifest-v0.md",
    }
    assert summary["stop_line"] == {
        "broad_api_cutover_current_ready": True,
        "broad_api_default_owner_current_ready": True,
        "broad_api_cutover_ready": True,
        "route_family_owner_transfer_ready": True,
        "rollback_override_preserved": True,
        "downstream_false_gates_preserved": True,
        "runtime_scheduler_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
        "rust_only_production_verification_ready": False,
    }
    assert summary["downstream_false_gates"] == {
        "runtime_scheduler_handoff_ready": True,
        "storage_artifact_handoff_ready": True,
        "approval_review_closure_ready": True,
        "python_retirement_ready": True,
        "rust_only_production_verification_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_current_ready": True,
    }
    assert "It does not prove Python retirement." in summary["non_claims"]


def test_broad_api_cutover_current_rejects_python_default_entrypoint():
    module = _load_module()
    entrypoint = (REPO_ROOT / "docker-entrypoint.sh").read_text().replace(
        'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"',
        'default_api_upstream="blackbox-backend:${PYTHON_API_PORT:-8000}"',
    )

    summary = _summary(module, entrypoint=entrypoint)

    assert summary["gateway_default_cutover"][
        "default_api_upstream_flipped_to_rust"
    ] is False
    assert summary["current_binding_ready"] is False
    assert summary["stop_line"]["broad_api_default_owner_current_ready"] is False


def test_broad_api_cutover_current_rejects_downstream_overclaim():
    module = _load_module()
    phase5_current = _phase5_current()
    phase5_current["stop_line"]["storage_artifact_handoff_ready"] = True

    summary = _summary(module, phase5_completion_current=phase5_current)

    assert summary["downstream_false_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["stop_line"]["downstream_false_gates_preserved"] is False
    assert summary["current_binding_ready"] is False
