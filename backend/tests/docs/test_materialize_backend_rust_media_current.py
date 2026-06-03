from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_media_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_media_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "truth_summary": module._build_truth_summary(),
        "media_fixture_row": module._media_fixture_row(),
        "storage_artifact_handoff_summary": module._read_json_if_exists(
            module.STORAGE_HANDOFF_CURRENT
        ),
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_media_current_materializes_metadata_exception_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "media_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["metadata_list_exception"]["ready"] is True
    assert summary["candidate_write_helper_boundary"]["ready"] is True
    assert summary["route_family_storage_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "media_owner_truth_ready": True,
        "broad_api_default_unchanged": True,
        "route_family_cutover_blocked": True,
        "storage_artifact_handoff_blocked": True,
    }
    assert "It does not prove media upload/delete/file-serving ownership handoff." in summary[
        "non_claims"
    ]
    assert "metadata-list GET/OPTIONS Rust exception" in summary["conclusion"]


def test_media_current_rejects_missing_metadata_exception():
    module = _load_module()
    payload = _fixture_payload(module)
    row = copy.deepcopy(payload["media_fixture_row"])
    row["cutover_ready"] = True

    summary = _summary(module, media_fixture_row=row)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["metadata_list_exception_ready"] is False
    assert summary["metadata_list_exception"]["ready"] is False


def test_media_current_rejects_missing_helper_boundary():
    module = _load_module()
    payload = _fixture_payload(module)
    truth = copy.deepcopy(payload["truth_summary"])
    truth["checks"]["media_route_sources"][
        "candidate_write_media_route_uses_rust_list_upload_delete_below_handoff"
    ] = False

    summary = _summary(module, truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["candidate_write_helper_boundary_ready"] is False
    assert summary["candidate_write_helper_boundary"]["ready"] is False


def test_media_current_rejects_storage_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    storage = copy.deepcopy(payload["storage_artifact_handoff_summary"])
    storage["stop_line"]["storage_artifact_handoff_ready"] = True

    summary = _summary(module, storage_artifact_handoff_summary=storage)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_artifact_handoff_blocked"] is False
    assert summary["route_family_storage_boundary"]["ready"] is False


def test_media_current_rejects_truth_audit_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    truth = copy.deepcopy(payload["truth_summary"])
    truth["stop_line"]["media_owner_truth_ready"] = False

    summary = _summary(module, truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["media_owner_truth_ready"] is False
    assert summary["checks"]["media_dependency_chain_ready"] is False
