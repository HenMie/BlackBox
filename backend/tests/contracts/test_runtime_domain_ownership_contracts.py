import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
OWNERSHIP_FIXTURE = json.loads(
    (FIXTURES_DIR / "runtime_domain_ownership_contracts.json").read_text()
)


def test_runtime_domain_ownership_contract_has_expected_domains():
    domains = [item["domain"] for item in OWNERSHIP_FIXTURE["ownership_surfaces"]]
    assert domains == [
        "chat_message_stream",
        "token_usage_ledger",
        "memory_writeback",
        "export_artifact",
        "backup_artifact",
        "memory_rebuild_control_plane",
        "backup_public_read_shadow_control_plane",
        "backup_restore_vector_rebuild_followup",
        "memory_rebuild_runtime",
    ]


def test_runtime_domain_ownership_contract_marks_export_artifact_as_internal_control_plane_only():
    control_plane_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "export_artifact"
    )
    assert control_plane_row["surface"] == "split_public_trigger_plus_internal_runtime"
    assert control_plane_row["owner"] == "rust"
    assert "split public POST /api/v1/data/export trigger + GET /api/v1/data/export/{job_id}/download file-serving surface" in control_plane_row["notes"]
    assert "broad storage/artifact owner flip remains Python-owned" in control_plane_row["notes"]


def test_runtime_domain_ownership_contract_marks_backup_artifact_as_internal_runtime_only():
    runtime_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "backup_artifact"
    )
    assert runtime_row["surface"] == "split_public_trigger_plus_internal_runtime"
    assert runtime_row["owner"] == "rust"
    assert "split public POST /api/v1/data/backup trigger plus internal backup start + worker execution primitives" in runtime_row["notes"]
    assert "broad storage/artifact owner flip remains Python-owned" in runtime_row["notes"]


def test_runtime_domain_ownership_contract_marks_memory_rebuild_runtime_rust_owned_for_vectors_lane():
    runtime_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "memory_rebuild_runtime"
    )
    assert runtime_row["surface"] == "job_runtime"
    assert runtime_row["owner"] == "rust"
    assert "vectors-mode memory rebuild enqueue" in runtime_row["notes"]
    assert "table_fill/all" in runtime_row["notes"]


def test_runtime_domain_ownership_contract_marks_memory_rebuild_control_plane_rust_owned():
    control_plane_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "memory_rebuild_control_plane"
    )
    assert control_plane_row["surface"] == "internal_control_plane"
    assert control_plane_row["owner"] == "rust"


def test_runtime_domain_ownership_contract_marks_backup_shadow_control_plane_rust_owned():
    control_plane_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "backup_public_read_shadow_control_plane"
    )
    assert control_plane_row["surface"] == "internal_control_plane"
    assert control_plane_row["owner"] == "rust"
    assert "public /api/v1/data traffic" in control_plane_row["notes"]
    assert "rollback target" in control_plane_row["notes"]


def test_runtime_domain_ownership_contract_marks_backup_restore_followup_rust_owned():
    control_plane_row = next(
        item
        for item in OWNERSHIP_FIXTURE["ownership_surfaces"]
        if item["domain"] == "backup_restore_vector_rebuild_followup"
    )
    assert control_plane_row["surface"] == "internal_control_plane"
    assert control_plane_row["owner"] == "rust"
    assert "warning aggregation" in control_plane_row["notes"]
    assert "storage/artifact rollback" in control_plane_row["notes"]
