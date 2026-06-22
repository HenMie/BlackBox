from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_storage_migration_adr_approval_current.py"
)
STORAGE_COMPATIBILITY_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-compatibility-current/summary.json"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_migration_adr_approval_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _compatibility_summary(module):
    if STORAGE_COMPATIBILITY_CURRENT.exists():
        return module._read_json(STORAGE_COMPATIBILITY_CURRENT)
    storage_compatibility_script = (
        REPO_ROOT / "scripts" / "materialize_backend_rust_storage_compatibility_current.py"
    )
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_compatibility_current",
        storage_compatibility_script,
    )
    assert spec is not None
    assert spec.loader is not None
    storage_module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = storage_module
    spec.loader.exec_module(storage_module)
    return storage_module.build_summary(
        truth_summary=storage_module._build_truth_summary()
    )


def _summary(module, compatibility_summary=None):
    return module.build_summary(
        storage_compatibility_current_summary=(
            _compatibility_summary(module)
            if compatibility_summary is None
            else compatibility_summary
        ),
        source_refs={
            "storage_compatibility_current": (
                ".omx/artifacts/storage-compatibility-current/summary.json"
            ),
            "storage_migration_adr": (
                "docs/backend-rust/storage-migration-adr-template.md"
            ),
        },
    )


def test_storage_migration_adr_approval_current_materializes_repo_local_ready_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_migration_adr_approval_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["storage_migration_adr_approval"] == {
        "ready": True,
        "storage_migration_adr_ref": (
            "docs/backend-rust/storage-migration-adr-template.md"
        ),
        "storage_compatibility_current_ref": (
            ".omx/artifacts/storage-compatibility-current/summary.json"
        ),
        "approval_scope": "repo-local storage migration ADR approval evidence only",
    }
    assert summary["stop_line"] == {
        "storage_migration_adr_approval_ready": True,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "external storage sign-off" in summary["conclusion"]


def test_storage_migration_adr_approval_current_rejects_missing_compatibility_binding():
    module = _load_module()
    compatibility = copy.deepcopy(_compatibility_summary(module))
    compatibility["current_binding_ready"] = False

    summary = _summary(module, compatibility_summary=compatibility)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_compatibility_current_bound"] is False
    assert summary["stop_line"]["storage_migration_adr_approval_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_storage_migration_adr_approval_current_rejects_missing_adr_ready_gate():
    module = _load_module()
    compatibility = copy.deepcopy(_compatibility_summary(module))
    compatibility["stop_line"]["storage_migration_adr_ready"] = False

    summary = _summary(module, compatibility_summary=compatibility)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
