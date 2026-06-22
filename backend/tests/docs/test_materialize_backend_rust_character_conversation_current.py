from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_character_conversation_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_character_conversation_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "character_conversation_truth_summary": module._build_character_conversation_truth_summary(),
        "public_route_family_matrix_summary": module._build_public_route_family_matrix_summary(),
        "route_owner_manifest_schema_summary": module._build_route_owner_manifest_schema_summary(),
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_character_conversation_current_materializes_current_boundaries_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "character_conversation_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["character_gateway_boundary"]["ready"] is True
    assert summary["conversation_read_boundary"]["ready"] is True
    assert summary["conversation_write_sse_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "character_conversation_contract_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "broad_api_default_unchanged": True,
    }
    assert "not table_fill/all runtime ownership" in summary["non_claims"]
    assert (
        "not table_fill/all runtime ownership"
        in summary["non_claims"]
    )
    assert "character list/detail/create/update/exact DELETE" in summary["conclusion"]
    assert "branch-switch, message edit/delete, delete-from, and chat-import Rust public ownership" in summary["conclusion"]


def test_character_conversation_current_rejects_missing_character_gateway_boundary():
    module = _load_module()
    payload = _fixture_payload(module)
    truth = copy.deepcopy(payload["character_conversation_truth_summary"])
    truth["stop_line"]["character_delete_boundary_ready"] = False

    summary = _summary(module, character_conversation_truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["character_gateway_boundary_ready"] is False
    assert summary["character_gateway_boundary"]["ready"] is False


def test_character_conversation_current_rejects_missing_read_boundary():
    module = _load_module()
    payload = _fixture_payload(module)
    truth = copy.deepcopy(payload["character_conversation_truth_summary"])
    truth["stop_line"]["character_public_handler_prep_ready"] = False

    summary = _summary(module, character_conversation_truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["conversation_read_boundary_ready"] is False
    assert summary["conversation_read_boundary"]["ready"] is False


def test_character_conversation_current_rejects_missing_write_sse_boundary():
    module = _load_module()
    payload = _fixture_payload(module)
    truth = copy.deepcopy(payload["character_conversation_truth_summary"])
    truth["stop_line"]["conversation_message_send_boundary_ready"] = False

    summary = _summary(module, character_conversation_truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["conversation_write_sse_boundary_ready"] is False
    assert summary["conversation_write_sse_boundary"]["ready"] is False


def test_character_conversation_current_rejects_route_matrix_dependency_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["public_route_family_matrix_summary"])
    matrix["stop_line"]["public_route_family_matrix_truth_ready"] = False

    summary = _summary(module, public_route_family_matrix_summary=matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["public_route_family_matrix_truth_ready"] is False
    assert summary["checks"]["character_conversation_dependency_chain_ready"] is False


def test_character_conversation_current_rejects_route_owner_schema_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    schema = copy.deepcopy(payload["route_owner_manifest_schema_summary"])
    schema["stop_line"]["g004_schema_gate_ready"] = False

    summary = _summary(module, route_owner_manifest_schema_summary=schema)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_schema_truth_ready"] is False
    assert summary["checks"]["character_conversation_dependency_chain_ready"] is False


def test_character_conversation_current_rejects_sse_overclaim():
    module = _load_module()

    summary = _summary(
        module,
        non_claims=[
            "Character/conversation evidence proves conversation/streaming message send/regeneration or SSE ownership transfer."
        ],
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["character_conversation_nonclaims_preserved"] is False
