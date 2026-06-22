from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_storage_handoff_approval_request_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_handoff_approval_request_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _payload(module):
    sources = {
        key: module._read_json(path)
        for key, path in module.SOURCE_PATH_DEFAULTS.items()
    }
    return {
        "cleanup_handoff_current_summary": sources["cleanup_handoff_current"],
        "restore_external_storage_signoff_current_summary": sources[
            "restore_external_storage_signoff_current"
        ],
        "restore_manifest_storage_flip_current_summary": sources[
            "restore_manifest_storage_flip_current"
        ],
        "storage_approval_current_summary": sources["storage_approval_current"],
        "approval_review_closure_current_summary": sources[
            "approval_review_closure_current"
        ],
        "storage_handoff_dependency_blockers_current_summary": sources[
            "storage_handoff_dependency_blockers_current"
        ],
        "storage_artifact_handoff_current_summary": sources[
            "storage_artifact_handoff_current"
        ],
        "phase5_completion_current_summary": sources["phase5_completion_current"],
        "python_retirement_current_summary": sources["python_retirement_current"],
        "storage_handoff_human_authorization_current_summary": sources[
            "storage_handoff_human_authorization_current"
        ],
        "source_refs": module._default_source_refs(module.SOURCE_PATH_DEFAULTS),
    }


def _summary(module, **overrides):
    payload = _payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_storage_handoff_approval_request_current_materializes_authorized_request():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_handoff_approval_request_current"
    assert summary["current_binding_ready"] is True
    assert summary["storage_handoff_approval_request_current_ready"] is True
    assert all(summary["checks"].values())
    assert summary["stop_line"] == {
        "storage_handoff_approval_request_current_ready": True,
        "candidate_request_ready": True,
        "candidate_request_accepted": True,
        "candidate_request_not_accepted": False,
        "external_storage_signoff_verdict_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "cleanup_handoff_evidence_summary_ready": True,
        "storage_approval_verdict_ready": True,
        "approval_review_closure_ready": True,
        "storage_artifact_handoff_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_ready": True,
    }
    assert summary["checks"]["production_python_retirement_current_ready"] is True
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is True
    assert set(summary["ready_foundation_rows"]) == set(
        module.READY_FOUNDATION_IDS
    )
    assert set(summary["blocked_decision_rows"]) == set(
        module.BLOCKED_DECISION_IDS
    )
    assert all(
        row["status"] == "ready" and row["ready"] is True
        for row in summary["ready_foundation_rows"].values()
    )
    assert all(
        row["status"] == "ready" and row["ready"] is True
        for row in summary["blocked_decision_rows"].values()
    )

    packet = summary["approval_request_packet"]
    assert packet["packet_kind"] == "storage_handoff_approval_request_packet"
    assert packet["candidate_request_ready"] is True
    assert packet["candidate_request_accepted"] is True
    assert packet["candidate_request_not_accepted"] is False
    assert packet["human_authorization"]["storage_handoff_human_authorization_ready"] is True
    assert packet["human_authorization"]["sample_verdict_used"] is False
    assert packet["post_retirement_rollback_ready"] is False
    assert packet["migration_strategy_ready"] is False
    assert set(packet["candidate_packets"]) == {
        "cleanup_handoff_evidence_candidate_packet",
        "external_storage_signoff_verdict_candidate_packet",
        "route_owner_manifest_storage_flip_candidate_packet",
        "storage_approval_verdict_candidate_packet",
        "approval_review_closure_candidate_packet",
        "storage_artifact_handoff_candidate_packet",
    }
    assert summary["non_claims"] == list(module.REQUIRED_NON_CLAIMS)
    assert "accepted from source-bound operator authorization" in summary["conclusion"]


def test_storage_handoff_approval_request_rejects_missing_authorization():
    module = _load_module()

    summary = _summary(
        module,
        storage_handoff_human_authorization_current_summary=None,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is False
    assert summary["approval_request_packet"]["candidate_request_ready"] is False
    assert summary["approval_request_packet"]["candidate_request_accepted"] is False
    assert summary["stop_line"]["candidate_request_ready"] is False
    assert summary["stop_line"]["external_storage_signoff_verdict_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_approval_request_rejects_malformed_authorization():
    module = _load_module()
    malformed_authorization = copy.deepcopy(
        _payload(module)["storage_handoff_human_authorization_current_summary"]
    )
    malformed_authorization["authorization_decision"]["sample_verdict_used"] = True

    summary = _summary(
        module,
        storage_handoff_human_authorization_current_summary=malformed_authorization,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_approval_request_cli_writes_summary_mirror(tmp_path):
    output_path = tmp_path / "summary.json"
    artifacts_dir = tmp_path / "artifacts"

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--output",
            str(output_path),
            "--artifacts-dir",
            str(artifacts_dir),
        ],
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    summary = json.loads(output_path.read_text())
    mirrored_summary = json.loads((artifacts_dir / "summary.json").read_text())
    command = json.loads((artifacts_dir / "command.json").read_text())

    assert result.returncode == 0
    assert summary == mirrored_summary
    assert summary["current_binding_ready"] is True
    assert summary["approval_request_packet"]["candidate_request_accepted"] is True
    assert command["output"] == str(output_path)
    assert command["materialized_summary"] == str(artifacts_dir / "summary.json")
    assert set(command["source_refs"]) == set(_load_module().SOURCE_PATH_DEFAULTS)
