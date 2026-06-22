from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_storage_handoff_human_authorization_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_handoff_human_authorization_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_storage_handoff_human_authorization_current_binds_real_ledger_event():
    module = _load_module()

    summary = module.build_summary(
        goals_summary=module._read_json(module.DEFAULT_GOALS),
        ledger_events=module._ledger_events(module.DEFAULT_LEDGER),
        goals_ref=".omx/ultragoal/goals.json",
        ledger_ref=".omx/ultragoal/ledger.jsonl",
    )

    assert summary["summary_kind"] == "storage_handoff_human_authorization_current"
    assert summary["current_binding_ready"] is True
    assert summary["authorization_decision"]["approval_status"] == "approved"
    assert summary["authorization_decision"]["sample_verdict_used"] is False
    assert summary["checks"] == {
        "ledger_authorization_event_found": True,
        "ledger_authorization_event_has_required_phrases": True,
        "goal_authority_bound": True,
        "no_sample_verdict_used": True,
        "authorized_gates_complete": True,
        "rollback_and_migration_retention_nonclaims_preserved": True,
    }
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert summary["stop_line"][gate] is True
    assert summary["stop_line"]["storage_handoff_human_authorization_ready"] is True
    assert summary["stop_line"]["post_retirement_rollback_ready"] is False
    assert summary["stop_line"]["migration_strategy_ready"] is False
    assert "It does not use a sample verdict." in summary["non_claims"]


def test_storage_handoff_human_authorization_current_rejects_missing_event():
    module = _load_module()

    summary = module.build_summary(
        goals_summary=module._read_json(module.DEFAULT_GOALS),
        ledger_events=[],
        goals_ref=".omx/ultragoal/goals.json",
        ledger_ref=".omx/ultragoal/ledger.jsonl",
    )

    assert summary["current_binding_ready"] is False
    assert summary["authorization_decision"]["approval_status"] == "missing"
    assert summary["checks"]["ledger_authorization_event_found"] is False
    assert summary["stop_line"]["storage_handoff_human_authorization_ready"] is False
    assert summary["stop_line"]["post_retirement_rollback_ready"] is False
    assert summary["stop_line"]["migration_strategy_ready"] is False


def test_storage_handoff_human_authorization_current_cli_writes_summary_mirror(tmp_path):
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
    assert command["output"] == str(output_path)
    assert command["materialized_summary"] == str(artifacts_dir / "summary.json")
    assert command["goals"] == ".omx/ultragoal/goals.json"
    assert command["ledger"] == ".omx/ultragoal/ledger.jsonl"
