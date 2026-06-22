import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HANDOFF_FIXTURE = json.loads(
    (FIXTURES_DIR / "storage_artifact_handoff_contracts.json").read_text()
)


def _row(domain: str) -> dict:
    return next(
        item for item in HANDOFF_FIXTURE["contracts"] if item["domain"] == domain
    )


def test_storage_artifact_handoff_contract_has_expected_domains():
    assert [item["domain"] for item in HANDOFF_FIXTURE["contracts"]] == [
        "export_artifact",
        "backup_artifact",
        "restore_artifact",
        "upload_media_generated_image",
        "cleanup_authority",
    ]


def test_storage_artifact_handoff_contract_keeps_all_domains_not_ready():
    assert all(item["handoff_ready"] is False for item in HANDOFF_FIXTURE["contracts"])
    assert _row("export_artifact")["narrow_acceptance_closed"] is True
    assert _row("backup_artifact")["narrow_acceptance_closed"] is True
    assert _row("restore_artifact")["narrow_acceptance_closed"] is False


def test_storage_artifact_handoff_contract_keeps_external_signoff_and_manifest_flip_pending():
    for domain in ["export_artifact", "backup_artifact"]:
        row = _row(domain)
        assert "external_storage_signoff_verdict" in row["required_missing_gates"]
        assert "route_owner_manifest_storage_flip" in row["required_missing_gates"]
        assert "storage/artifact owner remains Python" in row["current_owner"]


def test_storage_artifact_handoff_contract_keeps_restore_media_cleanup_stop_lines_explicit():
    restore = _row("restore_artifact")
    media = _row("upload_media_generated_image")
    cleanup = _row("cleanup_authority")

    assert "restore_executor_live_handoff_evidence" in restore["required_missing_gates"]
    assert "uploads extraction" in restore["python_owned_stop_line"]
    assert "generated_image_runtime_owner_transfer" in media["required_missing_gates"]
    assert "generated_image_storage_handoff" in media["required_missing_gates"]
    assert "rollback_visibility_after_media_handoff" in media["required_missing_gates"]
    assert (
        "generated-image rollback visibility prepare evidence"
        in media["rust_landed_scope"]
    )
    assert "Rust public media route ownership" in media["rust_landed_scope"]
    assert (
        "generated-image runtime/storage side effects"
        in media["python_owned_stop_line"]
    )
    assert "candidate-write-gated retention-execute route" in cleanup["rust_landed_scope"]
    assert cleanup["required_missing_gates"] == [
        "new_owner_writes_every_artifact_class",
        "old_owner_stops_creating_new_artifacts",
        "old_cleanup_path_disabled",
        "rollback_discoverability_after_real_handoff",
        "external_storage_signoff_verdict",
    ]
