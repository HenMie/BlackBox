from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_fresh_local_artifact_worker_smoke.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_fresh_local_artifact_worker_smoke",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _json_clone(payload):
    return json.loads(json.dumps(payload))


def _summary(module, **overrides):
    payload = {
        "drill_entrypoint": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-local-artifact-worker-drill-entrypoint-20260422/summary.json"
            ).read_text()
        ),
        "fresh_smoke": json.loads(
            (
                REPO_ROOT
                / ".omx/artifacts/phase-e-fresh-live-artifact-worker-smoke-20260423/summary.json"
            ).read_text()
        ),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_e_fresh_local_artifact_worker_smoke_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "drill_entrypoint_ready": True,
        "gateway_split_ready": True,
        "fresh_smoke_ready": True,
        "phase_e_fresh_local_artifact_worker_smoke_ready": True,
    }
    assert "fresh phase e local artifact-worker smoke truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )


def test_drill_entrypoint_without_artifact_worker_scaffold_fails_audit():
    module = _load_module()
    drill_entrypoint = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-local-artifact-worker-drill-entrypoint-20260422/summary.json"
        ).read_text()
    )
    modified = _json_clone(drill_entrypoint)
    modified["rust_artifact_worker_storage_scaffold"]["enabled"] = False

    summary = _summary(module, drill_entrypoint=modified)

    assert summary["stop_line"]["drill_entrypoint_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_gateway_without_rust_export_write_route_fails_audit():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()

    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "location = /api/v1/data/export {\n            proxy_pass http://${RUST_API_UPSTREAM};",
            "location = /api/v1/data/export {\n            proxy_pass http://${DEFAULT_API_UPSTREAM};",
            1,
        ),
    )

    assert summary["stop_line"]["gateway_split_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_fresh_smoke_missing_python_stop_writing_nonclaim_fails_audit():
    module = _load_module()
    fresh_smoke = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-fresh-live-artifact-worker-smoke-20260423/summary.json"
        ).read_text()
    )
    modified = _json_clone(fresh_smoke)
    modified["non_claims"] = [
        item
        for item in modified["non_claims"]
        if item != "not Python stop-writing proof"
    ]

    summary = _summary(module, fresh_smoke=modified)

    assert summary["stop_line"]["fresh_smoke_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False


def test_fresh_smoke_claiming_phase_e_complete_fails_audit():
    module = _load_module()
    fresh_smoke = json.loads(
        (
            REPO_ROOT
            / ".omx/artifacts/phase-e-fresh-live-artifact-worker-smoke-20260423/summary.json"
        ).read_text()
    )
    modified = _json_clone(fresh_smoke)
    modified["stop_line"]["phase_e_complete"] = True

    summary = _summary(module, fresh_smoke=modified)

    assert summary["stop_line"]["fresh_smoke_ready"] is False
    assert summary["stop_line"]["phase_e_fresh_local_artifact_worker_smoke_ready"] is False
