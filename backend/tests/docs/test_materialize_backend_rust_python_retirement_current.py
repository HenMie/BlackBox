from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_python_retirement_current.py"
AUTHORIZATION_REF = ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_python_retirement_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module, phase5_summary=None):
    phase5 = phase5_summary
    if phase5 is None:
        phase5 = module._read_json_if_exists(module.PHASE5_COMPLETION_CURRENT)
    return module._build_truth_summary(
        phase5,
        phase5_completion_source=module.PHASE5_COMPLETION_CURRENT,
    )


def _summary(module, **overrides):
    if "phase5_summary" in overrides:
        truth = _truth_summary(module, overrides.pop("phase5_summary"))
    else:
        truth = _truth_summary(module)
    truth.update(overrides.pop("truth_overrides", {}))
    assert not overrides
    return module.build_summary(truth_summary=truth)


def _assert_authorized_closeout(module, summary):
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is True
    assert summary["checks"]["authorized_closeout_bound"] is True
    assert summary["checks"]["no_sample_verdict_used"] is True
    assert summary["authorized_by"] == AUTHORIZATION_REF
    assert summary["authorized_closeout"] == {
        "ready": True,
        "authorization_ref": AUTHORIZATION_REF,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    authorization = summary["storage_handoff_human_authorization_current"]
    assert authorization["storage_handoff_human_authorization_ready"] is True
    assert authorization["sample_verdict_used"] is False
    assert authorization["post_retirement_rollback_ready"] is False
    assert authorization["migration_strategy_ready"] is False
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert authorization[gate] is True


def test_default_phase5_summary_resolver_prefers_latest_numbered_audit(tmp_path, monkeypatch):
    module = _load_module()
    artifact_root = tmp_path / ".omx" / "artifacts"
    current = artifact_root / "phase5-completion-current" / "summary.json"
    canonical = artifact_root / "phase5-completion-readiness-truth-audit" / "summary.json"
    stale = artifact_root / "phase5-completion-readiness-truth-audit-g084" / "summary.json"
    latest = artifact_root / "phase5-completion-readiness-truth-audit-g088" / "summary.json"
    explicit = artifact_root / "explicit" / "summary.json"
    for path in (current, canonical, stale, latest, explicit):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")

    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(module, "PHASE5_COMPLETION_CURRENT", current)
    monkeypatch.setattr(module, "PHASE5_COMPLETION_READINESS_AUDIT_CURRENT", canonical)
    monkeypatch.setattr(
        module,
        "LEGACY_PHASE5_COMPLETION_CURRENT",
        artifact_root
        / "phase5-readiness-after-runtime-standard-current"
        / "summary.json",
    )

    assert module._resolve_phase5_summary_path(current) == current
    assert module._resolve_phase5_summary_path(canonical) == latest
    assert module._resolve_phase5_summary_path(explicit) == explicit


def test_python_retirement_current_materializes_authorized_production_closeout():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "python_retirement_current"
    _assert_authorized_closeout(module, summary)
    assert summary["production_python_retirement_ready"] is True
    assert summary["python_retirement_still_blocked"] is False
    assert summary["post_retirement_rollback_still_blocked"] is True
    assert summary["migration_strategy_still_blocked"] is True
    assert summary["storage_artifact_handoff_still_blocked"] is False
    assert summary["retirement_dependency_chain_still_blocked"] is False
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["production_python_retirement_ready"] is True
    assert summary["checks"]["post_retirement_rollback_still_blocked"] is True
    assert summary["checks"]["migration_strategy_still_blocked"] is True
    assert summary["checks"]["storage_artifact_handoff_still_blocked"] is False
    assert summary["checks"]["approval_review_closure_still_blocked"] is False
    assert summary["checks"]["retirement_dependency_chain_still_blocked"] is False
    assert summary["stop_line"] == {
        "phase5_completion_ready": True,
        "broad_public_api_cutover_ready": True,
        "runtime_scheduler_handoff_ready": True,
        "storage_artifact_handoff_ready": True,
        "approval_review_closure_ready": True,
        "python_retirement_ready": True,
        "post_retirement_strategy_current_ready": True,
        "python_rollback_runtime_removal_current_ready": True,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
        "rust_only_production_verification_ready": True,
    }
    assert summary["retirement_domains"]["post_retirement_rollback_ready"]["ready"] is False
    assert summary["retirement_domains"]["migration_strategy_ready"]["ready"] is False
    assert "Python retirement current is closed for the production runtime" in summary["conclusion"]
    assert "rollback-profile Python removal" in summary["conclusion"]
    assert "migration-history removal" in summary["conclusion"]


def test_python_retirement_current_rejects_tampered_phase5_authorization():
    module = _load_module()
    phase5 = copy.deepcopy(module._read_json_if_exists(module.PHASE5_COMPLETION_CURRENT))
    phase5["storage_handoff_human_authorization_current"]["sample_verdict_used"] = True

    summary = _summary(module, phase5_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("storage_handoff_human_authorization_current_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_python_retirement_current_rejects_tampered_authorization_ref():
    module = _load_module()
    phase5 = copy.deepcopy(module._read_json_if_exists(module.PHASE5_COMPLETION_CURRENT))
    phase5["authorized_closeout"]["authorization_ref"] = (
        ".omx/artifacts/not-the-current-authorization/summary.json"
    )

    summary = _summary(module, phase5_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("authorized_closeout_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_python_retirement_current_rejects_missing_phase5_context():
    module = _load_module()

    summary = _summary(module, phase5_summary=None, truth_overrides={"source_phase5_completion_summary": None})

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["checks"].get("storage_handoff_human_authorization_current_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False
