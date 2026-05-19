from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_route_owner_manifest_schema_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_route_owner_manifest_schema_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "public_route_family_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        "public_route_family_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _fixture() -> dict:
    return json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )


def test_repo_route_owner_manifest_schema_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "contract_schema_ready": True,
        "audit_commands_and_nginx_knobs_ready": True,
        "phase_gates_and_stop_lines_ready": True,
        "manifest_pointer_ready": True,
        "docs_index_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
    }
    assert "schema-only G004 proof" in summary["conclusion"]


def test_fixture_missing_required_schema_field_fails_audit():
    module = _load_module()
    fixture = _fixture()
    fixture["contracts"][0].pop("nginx_env_knob")

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["contract_schema"][
        "fixture_rows_have_required_schema_fields"
    ] is False
    assert summary["stop_line"]["contract_schema_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_schema_truth_ready"] is False


def test_fixture_owner_alias_drift_fails_audit():
    module = _load_module()
    fixture = _fixture()
    fixture["contracts"][0]["db_owner"] = "Rust"

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["contract_schema"][
        "owner_aliases_match_existing_columns"
    ] is False
    assert summary["stop_line"]["contract_schema_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_schema_truth_ready"] is False


def test_fixture_missing_repo_local_audit_command_fails_audit():
    module = _load_module()
    fixture = _fixture()
    fixture["contracts"][0]["audit_command"] = "python3 scripts/missing_audit.py"

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["audit_commands_and_nginx_knobs"][
        "audit_command_scripts_exist"
    ] is False
    assert summary["stop_line"]["audit_commands_and_nginx_knobs_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_schema_truth_ready"] is False


def test_observability_security_row_missing_stop_line_boundary_fails_audit():
    module = _load_module()
    fixture = _fixture()
    provider = next(
        row
        for row in fixture["contracts"]
        if row["route_family"]
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )
    provider["stop_line"] = provider["stop_line"].replace(
        "public HTTPS-only custom base_url validation",
        "custom base_url validation",
    )

    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["details"]["phase_gates_and_stop_lines"][
        "observability_security_rows_have_audit_commands_and_stop_lines"
    ] is False
    assert summary["stop_line"]["phase_gates_and_stop_lines_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_schema_truth_ready"] is False


def test_manifest_missing_machine_readable_pointer_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()

    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "## Machine-readable row schema",
            "## Machine readable row schema",
            1,
        ),
    )

    assert summary["details"]["manifest_pointer"][
        "manifest_points_to_machine_readable_truth_sources"
    ] is False
    assert summary["stop_line"]["manifest_pointer_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_schema_truth_ready"] is False
