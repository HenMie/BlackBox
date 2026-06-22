from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_character_write_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_character_write_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "character_write_truth_summary": module._build_character_write_truth_summary(),
        "character_conversation_truth_summary": module._build_character_conversation_truth_summary(),
        "public_route_family_matrix_summary": module._build_public_route_family_matrix_summary(),
        "route_owner_manifest_schema_summary": module._build_route_owner_manifest_schema_summary(),
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_character_write_current_materializes_preflight_boundary_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "character_write_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["create_preflight_boundary"]["ready"] is True
    assert summary["update_preflight_boundary"]["ready"] is True
    assert summary["python_side_effect_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "character_write_contract_truth_ready": True,
        "character_conversation_contract_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "broad_api_default_unchanged": True,
    }
    assert "not memory-write side-effect ownership beyond character row/default auto-fill config setup" in summary["non_claims"]
    assert "gateway-routed Rust public POST/PATCH handlers" in summary["conclusion"]


def test_character_write_current_rejects_missing_create_preflight_boundary():
    module = _load_module()
    payload = _fixture_payload(module)
    write = copy.deepcopy(payload["character_write_truth_summary"])
    write["stop_line"]["rust_contract_surface_ready"] = False

    summary = _summary(module, character_write_truth_summary=write)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["create_preflight_boundary_ready"] is False
    assert summary["create_preflight_boundary"]["ready"] is False


def test_character_write_current_rejects_character_conversation_dependency_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    conversation = copy.deepcopy(payload["character_conversation_truth_summary"])
    conversation["stop_line"]["character_conversation_contract_truth_ready"] = False

    summary = _summary(module, character_conversation_truth_summary=conversation)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["character_conversation_contract_truth_ready"] is False
    assert summary["checks"]["character_write_dependency_chain_ready"] is False


def test_character_write_current_rejects_route_matrix_dependency_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    route_matrix = copy.deepcopy(payload["public_route_family_matrix_summary"])
    route_matrix["stop_line"]["public_route_family_matrix_truth_ready"] = False

    summary = _summary(module, public_route_family_matrix_summary=route_matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["public_route_family_matrix_truth_ready"] is False
    assert summary["checks"]["character_write_dependency_chain_ready"] is False


def test_character_write_current_rejects_broad_api_default_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    route_matrix = copy.deepcopy(payload["public_route_family_matrix_summary"])
    route_matrix["stop_line"]["python_gateway_truth_ready"] = False

    summary = _summary(module, public_route_family_matrix_summary=route_matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["checks"]["character_write_dependency_chain_ready"] is False
