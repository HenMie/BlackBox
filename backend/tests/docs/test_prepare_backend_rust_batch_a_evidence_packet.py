from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "prepare_backend_rust_batch_a_evidence_packet.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "prepare_backend_rust_batch_a_evidence_packet",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def test_prepare_batch_a_packet_combined_mode_materializes_full_scaffold(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="combined",
        artifact_dir=artifact_dir,
        attempt_token="attempt-123",
        timestamp_utc="2026-04-09T06:00:00Z",
    )

    packet_root = (
        artifact_dir / "p5-batch-a-exports-backups-first-live-evidence-attempt-123"
    )
    run_metadata = json.loads((packet_root / "shared/run-metadata.json").read_text())
    packet_summary = json.loads((packet_root / "summary.json").read_text())

    assert packet_root.is_dir()
    assert (packet_root / "shared/pre-switch-owner-state.md").is_file()
    assert (packet_root / "shared/post-switch-owner-state.md").is_file()
    assert (packet_root / "exports/rust-write-proof/command.txt").is_file()
    assert (packet_root / "exports/rust-write-proof/published-baseline-status.md").is_file()
    assert (
        packet_root / "exports/python-stop-writing-proof/python-non-emission-check.md"
    ).is_file()
    assert (
        packet_root
        / "backups/rollback-discoverability/duplicate-or-orphan-check.md"
    ).is_file()

    assert run_metadata == {
        "attempt_id": "p5-batch-a-exports-backups-first-live-evidence-attempt-123",
        "timestamp_utc": "2026-04-09T06:00:00Z",
        "artifact_classes": ["exports", "backups"],
        "current_owner_truth": "split: exact-match public POST /api/v1/data/export + GET /api/v1/data/export/{job_id}/download ingress = rust; backup exact-match public POST /api/v1/data/backup plus candidate_write cron producer delegation can land on Rust; export archive discoverability/storage/cleanup + backup archive discoverability/storage/cleanup remain python",
        "target_owner_truth": "rust",
        "rollback_target_truth": "python",
        "scope_note": "First Batch A live evidence attempt for exports and backups",
        "non_claims": [
            "not cleanup-handoff completion",
            "not storage/artifact ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }
    assert packet_summary["exports"]["candidate_ready"] is False
    assert packet_summary["exports"]["ownership_handoff_claimable"] is False
    assert packet_summary["backups"]["candidate_ready"] is False
    assert packet_summary["backups"]["ownership_handoff_claimable"] is False
    assert packet_summary["cleanup_gate_still_outside_batch_a"] is True

    assert summary["mode"] == "combined"
    assert summary["artifact_classes"] == ["exports", "backups"]
    assert summary["packet_root"] == packet_root.as_posix()
    assert summary["packet_run_metadata_path"] == (packet_root / "shared/run-metadata.json").as_posix()
    assert summary["packet_summary_path"] == (packet_root / "summary.json").as_posix()
    assert summary["materialized_file_count"] == 32
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_published_baseline_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False
    assert summary["packet_rollback_target_explicit"] is True
    assert summary["packet_rust_write_proof_ready"] is False
    assert summary["packet_published_baseline_ready"] is False
    assert summary["packet_python_stop_writing_ready"] is False
    assert summary["packet_rollback_discoverability_ready"] is False
    assert summary["packet_external_signoff_ready"] is False
    assert summary["per_class_status"] == {
        "exports": {
            "candidate_ready": False,
            "ownership_handoff_claimable": False,
            "rollback_target_explicit": True,
            "rust_write_proof_ready": False,
            "published_baseline_ready": False,
            "python_stop_writing_ready": False,
            "rollback_discoverability_ready": False,
            "external_signoff_ready": False,
        },
        "backups": {
            "candidate_ready": False,
            "ownership_handoff_claimable": False,
            "rollback_target_explicit": True,
            "rust_write_proof_ready": False,
            "published_baseline_ready": False,
            "python_stop_writing_ready": False,
            "rollback_discoverability_ready": False,
            "external_signoff_ready": False,
        },
    }
    assert summary["source_templates"] == [
        "docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md",
        "docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409",
        "docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409",
        "docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409",
    ]
    assert summary["stop_line"] == {
        "repo_side_batch_a_packet_scaffold_materialized": True,
        "live_batch_a_evidence": False,
        "rust_write_proof": False,
        "published_baseline_rollback_target": False,
        "python_stop_writing_proof": False,
        "rollback_discoverability_after_real_handoff": False,
        "storage_artifact_handoff": False,
        "cleanup_handoff_completion": False,
        "phase5_decommission": False,
        "python_retirement": False,
    }


def test_prepare_batch_a_packet_export_only_mode_materializes_single_class_scaffold(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="export-only",
        artifact_dir=artifact_dir,
        attempt_token="attempt-456",
        timestamp_utc="2026-04-09T06:10:00Z",
    )

    packet_root = artifact_dir / "p5-batch-a-export-first-live-evidence-attempt-456"
    run_metadata = json.loads((packet_root / "run-metadata.json").read_text())
    packet_summary = json.loads((packet_root / "summary.json").read_text())

    assert packet_root.is_dir()
    assert not (packet_root / "shared").exists()
    assert (packet_root / "exports/rust-write-proof/command.txt").is_file()
    assert (packet_root / "exports/rust-write-proof/published-baseline-status.md").is_file()
    assert (packet_root / "run-metadata.json").is_file()
    assert (packet_root / "summary.json").is_file()
    assert not (packet_root / "backups").exists()

    assert run_metadata["attempt_id"] == "batch-a-export-first-live-evidence-attempt-456"
    assert run_metadata["artifact_classes"] == ["exports"]
    assert run_metadata["timestamp_utc"] == "2026-04-09T06:10:00Z"
    assert packet_summary["artifact_class"] == "exports"
    assert packet_summary["candidate_ready"] is False
    assert packet_summary["ownership_handoff_claimable"] is False

    assert summary["mode"] == "export-only"
    assert summary["artifact_classes"] == ["exports"]
    assert summary["materialized_file_count"] == 16
    assert summary["packet_root"] == packet_root.as_posix()
    assert summary["packet_run_metadata_path"] == (packet_root / "run-metadata.json").as_posix()
    assert summary["packet_summary_path"] == (packet_root / "summary.json").as_posix()
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False
    assert summary["per_class_status"] == {
        "exports": {
            "candidate_ready": False,
            "ownership_handoff_claimable": False,
            "rollback_target_explicit": True,
            "rust_write_proof_ready": False,
            "published_baseline_ready": False,
            "python_stop_writing_ready": False,
            "rollback_discoverability_ready": False,
            "external_signoff_ready": False,
        }
    }


def test_prepare_batch_a_packet_export_only_can_ground_compatibility_probe(tmp_path):
    module = _load_module()

    class _Result:
        def __init__(self, stdout: str):
            self.stdout = stdout

    calls: list[list[str]] = []

    def fake_run(command: list[str]):
        calls.append(command)
        if "write-compatible-artifacts" in command:
            return _Result(
                json.dumps(
                    {
                        "backup_path": "/tmp/export-only-probe-root/backups/00000000-0000-0000-0000-000000000222/rust-mixed-2026-04-11.tar.gz",
                        "export_path": "/tmp/export-only-probe-root/exports/00000000-0000-0000-0000-000000000222/00000000-0000-0000-0000-000000000333.tar.gz",
                    }
                )
            )
        if "list-backups" in command:
            return _Result(
                json.dumps(
                    [
                        {
                            "filename": "rust-mixed-2026-04-11.tar.gz",
                            "size_bytes": 321,
                        }
                    ]
                )
            )
        if "export-exists" in command:
            return _Result(
                json.dumps(
                    {
                        "job_id": "00000000-0000-0000-0000-000000000333",
                        "exists": True,
                    }
                )
            )
        raise AssertionError(f"unexpected command: {command}")

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="export-only",
        artifact_dir=artifact_dir,
        attempt_token="export-only-compat-123",
        timestamp_utc="2026-04-11T05:00:00Z",
        populate_current_truth=True,
        populate_compatibility_probe=True,
        probe_storage_root=Path("/tmp/export-only-probe-root"),
        probe_user_id="00000000-0000-0000-0000-000000000222",
        probe_export_job_id="00000000-0000-0000-0000-000000000333",
        probe_backup_filename="rust-mixed-2026-04-11.tar.gz",
        probe_label="export-only-compat-label",
        run_command=fake_run,
    )

    packet_root = (
        artifact_dir / "p5-batch-a-export-first-live-evidence-export-only-compat-123"
    )
    packet_summary = json.loads((packet_root / "summary.json").read_text())
    export_command = (
        packet_root / "exports/rust-write-proof/command.txt"
    ).read_text()
    export_baseline = (
        packet_root / "exports/rust-write-proof/published-baseline-status.md"
    ).read_text()
    export_artifact = (
        packet_root / "exports/rust-write-proof/artifact-path.txt"
    ).read_text()
    export_visibility = json.loads(
        (packet_root / "exports/rust-write-proof/list-visibility-after-write.json").read_text()
    )
    export_post_switch_origin = (
        packet_root / "exports/python-stop-writing-proof/post-switch-artifact-origin.md"
    ).read_text()
    export_non_emission = (
        packet_root / "exports/python-stop-writing-proof/python-non-emission-check.md"
    ).read_text()
    export_pre_rollback = json.loads(
        (packet_root / "exports/rollback-discoverability/pre-rollback-metadata.json").read_text()
    )
    export_post_rollback_list = json.loads(
        (packet_root / "exports/rollback-discoverability/post-rollback-list.json").read_text()
    )
    export_post_rollback_read = (
        packet_root / "exports/rollback-discoverability/post-rollback-read.md"
    ).read_text()
    export_duplicate_check = (
        packet_root / "exports/rollback-discoverability/duplicate-or-orphan-check.md"
    ).read_text()

    assert len(calls) == 3
    assert not (packet_root / "backups").exists()
    assert "write-compatible-artifacts" in export_command
    assert "/tmp/export-only-probe-root" in export_command
    assert "Target artifact worker: `blackbox-rust-export-worker`" in export_baseline
    assert "Current truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13`" in export_baseline
    assert "phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in export_baseline
    assert "phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in export_baseline
    assert "phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json" in export_baseline
    assert export_artifact == "/tmp/export-only-probe-root/exports/00000000-0000-0000-0000-000000000222/00000000-0000-0000-0000-000000000333.tar.gz\n"
    assert export_visibility["exists_after_write"] is True
    assert "Observed artifact: `/tmp/export-only-probe-root/exports/00000000-0000-0000-0000-000000000222/00000000-0000-0000-0000-000000000333.tar.gz`" in export_post_switch_origin
    assert "Was a new artifact emitted by Python after switch: uncertain" in export_non_emission
    assert export_pre_rollback["artifact_path"] == "/tmp/export-only-probe-root/exports/00000000-0000-0000-0000-000000000222/00000000-0000-0000-0000-000000000333.tar.gz"
    assert export_pre_rollback["rollback_attempted"] is False
    assert export_post_rollback_list["list_status"] == "not_attempted"
    assert export_post_rollback_list["rollback_attempted"] is False
    assert "Read/list result: not attempted" in export_post_rollback_read
    assert "Observation summary:" in export_post_rollback_read
    assert "Duplicate deletion observed: unknown" in export_duplicate_check

    assert packet_summary["artifact_class"] == "exports"
    assert packet_summary["candidate_ready"] is False
    assert packet_summary["ownership_handoff_claimable"] is False
    assert "explicit not-attempted follow-up proof-shape files only" in packet_summary["notes"][-1]

    assert summary["artifact_classes"] == ["exports"]
    assert summary["compatibility_probe_grounded"] is True
    assert summary["current_owner_baseline_grounded"] is True
    assert summary["compatibility_probe"]["storage_root"] == "/tmp/export-only-probe-root"
    assert summary["compatibility_probe"]["export_job_id"] == "00000000-0000-0000-0000-000000000333"
    assert summary["grounded_file_count"] == 14
    assert summary["stop_line"]["compatibility_probe_grounded"] is True
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False


def test_prepare_batch_a_packet_backup_only_mode_materializes_single_class_scaffold(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="backup-only",
        artifact_dir=artifact_dir,
        attempt_token="attempt-789",
        timestamp_utc="2026-04-09T06:20:00Z",
    )

    packet_root = artifact_dir / "p5-batch-a-backup-first-live-evidence-attempt-789"
    run_metadata = json.loads((packet_root / "run-metadata.json").read_text())
    packet_summary = json.loads((packet_root / "summary.json").read_text())

    assert packet_root.is_dir()
    assert not (packet_root / "shared").exists()
    assert (packet_root / "backups/rust-write-proof/command.txt").is_file()
    assert (packet_root / "backups/rust-write-proof/published-baseline-status.md").is_file()
    assert (packet_root / "run-metadata.json").is_file()
    assert (packet_root / "summary.json").is_file()
    assert not (packet_root / "exports").exists()

    assert run_metadata["attempt_id"] == "batch-a-backup-first-live-evidence-attempt-789"
    assert run_metadata["artifact_classes"] == ["backups"]
    assert run_metadata["timestamp_utc"] == "2026-04-09T06:20:00Z"
    assert packet_summary["artifact_class"] == "backups"
    assert packet_summary["candidate_ready"] is False
    assert packet_summary["ownership_handoff_claimable"] is False

    assert summary["mode"] == "backup-only"
    assert summary["artifact_classes"] == ["backups"]
    assert summary["materialized_file_count"] == 16
    assert summary["packet_root"] == packet_root.as_posix()
    assert summary["packet_run_metadata_path"] == (packet_root / "run-metadata.json").as_posix()
    assert summary["packet_summary_path"] == (packet_root / "summary.json").as_posix()
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False
    assert summary["per_class_status"] == {
        "backups": {
            "candidate_ready": False,
            "ownership_handoff_claimable": False,
            "rollback_target_explicit": True,
            "rust_write_proof_ready": False,
            "published_baseline_ready": False,
            "python_stop_writing_ready": False,
            "rollback_discoverability_ready": False,
            "external_signoff_ready": False,
        }
    }


@pytest.mark.parametrize(
    ("mode", "attempt_token", "kwargs", "expected_message"),
    [
        (
            "export-only",
            "bad-user-id",
            {"probe_user_id": "user-export-only"},
            "probe user id must be a UUID",
        ),
        (
            "export-only",
            "bad-job-id",
            {"probe_export_job_id": "export-only-proof-job"},
            "probe export job id must be a UUID",
        ),
        (
            "combined",
            "bad-combined-user-id",
            {"probe_user_id": "user-combined"},
            "probe user id must be a UUID",
        ),
        (
            "combined",
            "bad-combined-job-id",
            {"probe_export_job_id": "combined-proof-job"},
            "probe export job id must be a UUID",
        ),
    ],
)
def test_prepare_batch_a_packet_rejects_non_uuid_probe_identifiers_before_subprocess(
    tmp_path,
    mode,
    attempt_token,
    kwargs,
    expected_message,
):
    module = _load_module()

    calls: list[list[str]] = []

    def fake_run(command: list[str]):
        calls.append(command)
        raise AssertionError("run_command should not be called when UUID validation fails")

    artifact_dir = tmp_path / "artifacts"
    packet_root = artifact_dir / f"{module.MODE_CONFIGS[mode].packet_root_prefix}-{attempt_token}"
    with pytest.raises(ValueError, match=expected_message):
        module.prepare_batch_a_evidence_packet(
            mode=mode,
            artifact_dir=artifact_dir,
            attempt_token=attempt_token,
            timestamp_utc="2026-04-11T06:00:00Z",
            populate_current_truth=(mode == "combined"),
            populate_compatibility_probe=True,
            run_command=fake_run,
            **kwargs,
        )

    assert calls == []
    assert not packet_root.exists()


@pytest.mark.parametrize(
    "export_exists_payload",
    [
        {"job_id": "00000000-0000-0000-0000-000000000555", "exists": "true"},
        {"job_id": "00000000-0000-0000-0000-000000000555", "exists": 1},
        {"job_id": "00000000-0000-0000-0000-000000000555"},
    ],
    ids=["string", "int", "missing"],
)
def test_prepare_batch_a_packet_rejects_non_boolean_export_exists_probe_payload(
    tmp_path,
    export_exists_payload,
):
    module = _load_module()

    class _Result:
        def __init__(self, stdout: str):
            self.stdout = stdout

    calls: list[list[str]] = []

    def fake_run(command: list[str]):
        calls.append(command)
        if "write-compatible-artifacts" in command:
            return _Result(
                json.dumps(
                    {
                        "backup_path": "/tmp/non-bool-probe-root/backups/00000000-0000-0000-0000-000000000222/rust-mixed-2026-04-11.tar.gz",
                        "export_path": "/tmp/non-bool-probe-root/exports/00000000-0000-0000-0000-000000000222/00000000-0000-0000-0000-000000000555.tar.gz",
                    }
                )
            )
        if "list-backups" in command:
            return _Result(
                json.dumps(
                    [
                        {
                            "filename": "rust-mixed-2026-04-11.tar.gz",
                            "size_bytes": 321,
                        }
                    ]
                )
            )
        if "export-exists" in command:
            return _Result(json.dumps(export_exists_payload))
        raise AssertionError(f"unexpected command: {command}")

    artifact_dir = tmp_path / "artifacts"
    packet_root = (
        artifact_dir
        / "p5-batch-a-export-first-live-evidence-non-bool-export-exists"
    )
    with pytest.raises(
        ValueError,
        match="storage_mixed_artifact_probe export-exists exists must be a boolean",
    ):
        module.prepare_batch_a_evidence_packet(
            mode="export-only",
            artifact_dir=artifact_dir,
            attempt_token="non-bool-export-exists",
            timestamp_utc="2026-04-11T06:30:00Z",
            populate_compatibility_probe=True,
            probe_storage_root=Path("/tmp/non-bool-probe-root"),
            probe_user_id="00000000-0000-0000-0000-000000000222",
            probe_export_job_id="00000000-0000-0000-0000-000000000555",
            probe_backup_filename="rust-mixed-2026-04-11.tar.gz",
            probe_label="non-bool-export-exists-label",
            run_command=fake_run,
        )

    assert len(calls) == 3
    export_visibility = (
        packet_root / "exports/rust-write-proof/list-visibility-after-write.json"
    )
    if export_visibility.exists():
        assert "exists_after_write" not in export_visibility.read_text()


def test_prepare_batch_a_packet_refuses_to_overwrite_nonempty_packet_root(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    packet_root = artifact_dir / "p5-batch-a-export-first-live-evidence-attempt-locked"
    packet_root.mkdir(parents=True)
    (packet_root / "keep.txt").write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError, match="Refusing to overwrite existing Batch A packet scaffold"):
        module.prepare_batch_a_evidence_packet(
            mode="export-only",
            artifact_dir=artifact_dir,
            attempt_token="attempt-locked",
            timestamp_utc="2026-04-09T06:30:00Z",
        )


@pytest.mark.parametrize(
    "packet_summary",
    [
        {
            "artifact_class": "exports",
            "candidate_ready": "false",
            "ownership_handoff_claimable": False,
            "rollback_target_explicit": True,
            "rust_write_proof_ready": False,
            "published_baseline_ready": False,
            "python_stop_writing_ready": False,
            "rollback_discoverability_ready": False,
            "external_signoff_ready": False,
        },
        {
            "exports": {
                "candidate_ready": False,
                "ownership_handoff_claimable": "false",
                "rollback_target_explicit": True,
                "rust_write_proof_ready": False,
                "published_baseline_ready": False,
                "python_stop_writing_ready": False,
                "rollback_discoverability_ready": False,
                "external_signoff_ready": False,
            },
            "backups": {
                "candidate_ready": False,
                "ownership_handoff_claimable": False,
                "rollback_target_explicit": True,
                "rust_write_proof_ready": False,
                "published_baseline_ready": False,
                "python_stop_writing_ready": False,
                "rollback_discoverability_ready": False,
                "external_signoff_ready": False,
            },
        },
    ],
    ids=["single-class", "combined"],
)
def test_packet_flags_rejects_non_boolean_readiness_values(packet_summary):
    module = _load_module()

    with pytest.raises(
        ValueError,
        match="Batch A packet summary .* must be a boolean",
    ):
        module._packet_flags(packet_summary)


def test_prepare_batch_a_packet_can_ground_current_owner_baseline(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="combined",
        artifact_dir=artifact_dir,
        attempt_token="grounded-123",
        timestamp_utc="2026-04-10T04:00:00Z",
        populate_current_truth=True,
    )

    packet_root = (
        artifact_dir / "p5-batch-a-exports-backups-first-live-evidence-grounded-123"
    )
    packet_summary = json.loads((packet_root / "summary.json").read_text())
    pre_switch = (packet_root / "shared/pre-switch-owner-state.md").read_text()
    post_switch = (packet_root / "shared/post-switch-owner-state.md").read_text()
    export_pre_switch = (
        packet_root
        / "exports/python-stop-writing-proof/pre-switch-python-producer.md"
    ).read_text()
    export_baseline = (
        packet_root / "exports/rust-write-proof/published-baseline-status.md"
    ).read_text()
    export_rollback = (
        packet_root / "exports/rollback-discoverability/rollback-command.txt"
    ).read_text()
    backup_pre_switch = (
        packet_root
        / "backups/python-stop-writing-proof/pre-switch-python-producer.md"
    ).read_text()
    backup_baseline = (
        packet_root / "backups/rust-write-proof/published-baseline-status.md"
    ).read_text()
    backup_rollback = (
        packet_root / "backups/rollback-discoverability/rollback-command.txt"
    ).read_text()

    assert "Current write owner truth: Batch A export/backup boundaries remain split" in pre_switch
    assert "`backend/app/routers/backup.py`" in pre_switch
    assert "`rust/crates/api-shell/src/public_api/mod.rs`" in pre_switch
    assert "Current repo-side Rust export trigger/download contract truth" in pre_switch
    assert "Current shipped split export trigger/download owner truth" in pre_switch
    assert "`new_owner_writes_every_artifact_class`" in pre_switch
    assert "Selected Rust write path under test: unknown" in post_switch
    assert "live Rust write proof" in post_switch

    assert "`backend/app/routers/backup.py::trigger_export`" in export_pre_switch
    assert "`POST /api/v1/data/export`" in export_pre_switch
    assert "`GET /api/v1/data/export/{job_id}/download`" in export_pre_switch
    assert "`GET /api/v1/data/exports` family does not transfer export archive write ownership" in export_pre_switch
    assert "Target artifact worker: `blackbox-rust-export-worker`" in export_baseline
    assert "Current truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13`" in export_baseline
    assert "phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in export_baseline
    assert "phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in export_baseline
    assert "phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json" in export_baseline
    assert "`backend/app/routers/backup.py::trigger_export`" in export_rollback
    assert "`GET /api/v1/data/export/{job_id}/download`" in export_rollback
    assert "`GET /api/v1/data/exports`" in export_rollback

    assert "`POST /api/v1/data/backup`" in backup_pre_switch
    assert "`create_candidate_backup_start(...)`" in backup_pre_switch
    assert "`app.services.backup.backup_user_task`" in backup_pre_switch
    assert "`cleanup_old_backups_if_enabled(...)`" in backup_pre_switch
    assert "Target artifact worker: `blackbox-rust-backup-worker`" in backup_baseline
    assert "Current truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13`" in backup_baseline
    assert "phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in backup_baseline
    assert "phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in backup_baseline
    assert "phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json" in backup_baseline
    assert "`app.services.backup.backup_user_task`" in backup_rollback
    assert "`GET /api/v1/data/backups`" in backup_rollback

    assert packet_summary["exports"]["candidate_ready"] is False
    assert packet_summary["backups"]["candidate_ready"] is False
    assert packet_summary["exports"]["notes"] == [
        "current repo baseline still shows Rust owning exact-match public export trigger/download ingress while Python still owns archive write, discoverability, rollback target, and export cleanup, while `blackbox-rust-export-worker` now has a truthful published baseline/rollback pair `v0.2.12` / `v0.2.13`, and the published `v0.2.13` exact-match export/backup plus same-artifact rollback bundle now removes the old missing-published-smoke blocker, but it still falls short of shipped-path write proof",
        "current-owner baseline grounded from repo truth only; no Rust write attempt was executed",
    ]
    assert packet_summary["backups"]["notes"] == [
        "current repo baseline keeps backup producer ownership split: exact-match public backup trigger and candidate_write cron producer delegation can land on Rust while Python still owns backup archive creation, discoverability, rollback target, and backup cleanup, while `blackbox-rust-backup-worker` now has a truthful published baseline/rollback pair `v0.2.12` / `v0.2.13`, and the published `v0.2.13` exact-match export/backup plus same-artifact rollback bundle now removes the old missing-published-smoke blocker, but it still falls short of shipped-path write proof",
        "current-owner baseline grounded from repo truth only; no Rust write attempt was executed",
    ]

    assert summary["current_owner_baseline_grounded"] is True
    assert summary["grounded_file_count"] == 8
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_published_baseline_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False
    assert "current repo owner baseline grounded from repo truth only" in summary["conclusion"]
    assert summary["stop_line"]["current_owner_baseline_grounded"] is True


def test_prepare_batch_a_packet_can_ground_compatibility_probe(tmp_path):
    module = _load_module()

    class _Result:
        def __init__(self, stdout: str):
            self.stdout = stdout

    calls: list[list[str]] = []

    def fake_run(command: list[str]):
        calls.append(command)
        if "write-compatible-artifacts" in command:
            return _Result(
                json.dumps(
                    {
                        "backup_path": "/tmp/probe-root/backups/00000000-0000-0000-0000-000000000111/rust-mixed-2026-04-10.tar.gz",
                        "export_path": "/tmp/probe-root/exports/00000000-0000-0000-0000-000000000111/00000000-0000-0000-0000-000000000444.tar.gz",
                    }
                )
            )
        if "list-backups" in command:
            return _Result(
                json.dumps(
                    [
                        {
                            "filename": "rust-mixed-2026-04-10.tar.gz",
                            "size_bytes": 123,
                        }
                    ]
                )
            )
        if "export-exists" in command:
            return _Result(
                json.dumps(
                    {
                        "job_id": "00000000-0000-0000-0000-000000000444",
                        "exists": True,
                    }
                )
            )
        raise AssertionError(f"unexpected command: {command}")

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="combined",
        artifact_dir=artifact_dir,
        attempt_token="compat-123",
        timestamp_utc="2026-04-10T05:00:00Z",
        populate_current_truth=True,
        populate_compatibility_probe=True,
        probe_storage_root=Path("/tmp/probe-root"),
        probe_user_id="00000000-0000-0000-0000-000000000111",
        probe_export_job_id="00000000-0000-0000-0000-000000000444",
        probe_backup_filename="rust-mixed-2026-04-10.tar.gz",
        probe_label="compat-label",
        run_command=fake_run,
    )

    packet_root = (
        artifact_dir / "p5-batch-a-exports-backups-first-live-evidence-compat-123"
    )
    packet_summary = json.loads((packet_root / "summary.json").read_text())
    export_command = (
        packet_root / "exports/rust-write-proof/command.txt"
    ).read_text()
    export_artifact = (
        packet_root / "exports/rust-write-proof/artifact-path.txt"
    ).read_text()
    export_stdout = (
        packet_root / "exports/rust-write-proof/stdout.txt"
    ).read_text()
    export_baseline = (
        packet_root / "exports/rust-write-proof/published-baseline-status.md"
    ).read_text()
    export_visibility = json.loads(
        (packet_root / "exports/rust-write-proof/list-visibility-after-write.json").read_text()
    )
    export_post_switch_origin = (
        packet_root / "exports/python-stop-writing-proof/post-switch-artifact-origin.md"
    ).read_text()
    export_non_emission = (
        packet_root / "exports/python-stop-writing-proof/python-non-emission-check.md"
    ).read_text()
    export_pre_rollback = json.loads(
        (packet_root / "exports/rollback-discoverability/pre-rollback-metadata.json").read_text()
    )
    export_post_rollback_list = json.loads(
        (packet_root / "exports/rollback-discoverability/post-rollback-list.json").read_text()
    )
    export_post_rollback_read = (
        packet_root / "exports/rollback-discoverability/post-rollback-read.md"
    ).read_text()
    export_duplicate_check = (
        packet_root / "exports/rollback-discoverability/duplicate-or-orphan-check.md"
    ).read_text()
    backup_command = (
        packet_root / "backups/rust-write-proof/command.txt"
    ).read_text()
    backup_baseline = (
        packet_root / "backups/rust-write-proof/published-baseline-status.md"
    ).read_text()
    backup_artifact = (
        packet_root / "backups/rust-write-proof/artifact-path.txt"
    ).read_text()
    backup_visibility = json.loads(
        (packet_root / "backups/rust-write-proof/list-visibility-after-write.json").read_text()
    )
    backup_post_switch_origin = (
        packet_root / "backups/python-stop-writing-proof/post-switch-artifact-origin.md"
    ).read_text()
    backup_non_emission = (
        packet_root / "backups/python-stop-writing-proof/python-non-emission-check.md"
    ).read_text()
    backup_pre_rollback = json.loads(
        (packet_root / "backups/rollback-discoverability/pre-rollback-metadata.json").read_text()
    )
    backup_post_rollback_list = json.loads(
        (packet_root / "backups/rollback-discoverability/post-rollback-list.json").read_text()
    )
    backup_post_rollback_read = (
        packet_root / "backups/rollback-discoverability/post-rollback-read.md"
    ).read_text()
    backup_duplicate_check = (
        packet_root / "backups/rollback-discoverability/duplicate-or-orphan-check.md"
    ).read_text()

    assert len(calls) == 3
    assert "write-compatible-artifacts" in export_command
    assert "/tmp/probe-root" in export_command
    assert "Target artifact worker: `blackbox-rust-export-worker`" in export_baseline
    assert export_artifact == "/tmp/probe-root/exports/00000000-0000-0000-0000-000000000111/00000000-0000-0000-0000-000000000444.tar.gz\n"
    assert "export-exists" in export_stdout
    assert export_visibility["exists_after_write"] is True
    assert "Observed artifact: `/tmp/probe-root/exports/00000000-0000-0000-0000-000000000111/00000000-0000-0000-0000-000000000444.tar.gz`" in export_post_switch_origin
    assert "Was a new artifact emitted by Python after switch: uncertain" in export_non_emission
    assert export_pre_rollback["artifact_path"] == "/tmp/probe-root/exports/00000000-0000-0000-0000-000000000111/00000000-0000-0000-0000-000000000444.tar.gz"
    assert export_pre_rollback["rollback_attempted"] is False
    assert export_post_rollback_list["list_status"] == "not_attempted"
    assert export_post_rollback_list["rollback_attempted"] is False
    assert "Read/list result: not attempted" in export_post_rollback_read
    assert "Observation summary:" in export_post_rollback_read
    assert "Duplicate deletion observed: unknown" in export_duplicate_check

    assert "write-compatible-artifacts" in backup_command
    assert "Target artifact worker: `blackbox-rust-backup-worker`" in backup_baseline
    assert backup_artifact == "/tmp/probe-root/backups/00000000-0000-0000-0000-000000000111/rust-mixed-2026-04-10.tar.gz\n"
    assert backup_visibility["visible_after_write"] is True
    assert backup_visibility["expected_filename"] == "rust-mixed-2026-04-10.tar.gz"
    assert "Observed artifact: `/tmp/probe-root/backups/00000000-0000-0000-0000-000000000111/rust-mixed-2026-04-10.tar.gz`" in backup_post_switch_origin
    assert "Was a new artifact emitted by Python after switch: uncertain" in backup_non_emission
    assert backup_pre_rollback["artifact_path"] == "/tmp/probe-root/backups/00000000-0000-0000-0000-000000000111/rust-mixed-2026-04-10.tar.gz"
    assert backup_pre_rollback["rollback_attempted"] is False
    assert backup_post_rollback_list["list_status"] == "not_attempted"
    assert backup_post_rollback_list["rollback_attempted"] is False
    assert "Read/list result: not attempted" in backup_post_rollback_read
    assert "Observation summary:" in backup_post_rollback_read
    assert "Duplicate deletion observed: unknown" in backup_duplicate_check

    assert packet_summary["exports"]["candidate_ready"] is False
    assert packet_summary["backups"]["candidate_ready"] is False
    assert "explicit not-attempted follow-up proof-shape files only" in packet_summary["exports"]["notes"][-1]
    assert "explicit not-attempted follow-up proof-shape files only" in packet_summary["backups"]["notes"][-1]

    assert summary["compatibility_probe_grounded"] is True
    assert summary["current_owner_baseline_grounded"] is True
    assert summary["compatibility_probe"]["storage_root"] == "/tmp/probe-root"
    assert summary["compatibility_probe"]["user_id"] == "00000000-0000-0000-0000-000000000111"
    assert summary["compatibility_probe"]["export_job_id"] == "00000000-0000-0000-0000-000000000444"
    assert summary["compatibility_probe"]["backup_filename"] == "rust-mixed-2026-04-10.tar.gz"
    assert summary["grounded_file_count"] == 30
    assert summary["stop_line"]["compatibility_probe_grounded"] is True
    assert summary["packet_published_baseline_ready"] is False
    assert "Rust-compatible artifact probe evidence" in summary["conclusion"]


def test_prepare_batch_a_packet_can_ground_existing_local_artifact_baseline(tmp_path):
    module = _load_module()

    artifact_dir = tmp_path / "artifacts"
    summary = module.prepare_batch_a_evidence_packet(
        mode="combined",
        artifact_dir=artifact_dir,
        attempt_token="local-artifact-123",
        timestamp_utc="2026-04-27T08:00:00Z",
        populate_current_truth=True,
        populate_local_artifact_baseline=True,
    )

    packet_root = (
        artifact_dir
        / "p5-batch-a-exports-backups-first-live-evidence-local-artifact-123"
    )
    packet_summary = json.loads((packet_root / "summary.json").read_text())

    export_command = (
        packet_root / "exports/rust-write-proof/command.txt"
    ).read_text()
    export_stdout = (
        packet_root / "exports/rust-write-proof/stdout.txt"
    ).read_text()
    export_artifact = (
        packet_root / "exports/rust-write-proof/artifact-path.txt"
    ).read_text()
    export_producer = (
        packet_root / "exports/rust-write-proof/producer-identity.md"
    ).read_text()
    export_visibility = json.loads(
        (packet_root / "exports/rust-write-proof/list-visibility-after-write.json").read_text()
    )
    export_post_switch_origin = (
        packet_root / "exports/python-stop-writing-proof/post-switch-artifact-origin.md"
    ).read_text()
    export_non_emission = (
        packet_root / "exports/python-stop-writing-proof/python-non-emission-check.md"
    ).read_text()
    export_pre_rollback = json.loads(
        (packet_root / "exports/rollback-discoverability/pre-rollback-metadata.json").read_text()
    )
    export_post_rollback_list = json.loads(
        (packet_root / "exports/rollback-discoverability/post-rollback-list.json").read_text()
    )
    export_post_rollback_read = (
        packet_root / "exports/rollback-discoverability/post-rollback-read.md"
    ).read_text()
    export_duplicate_check = (
        packet_root / "exports/rollback-discoverability/duplicate-or-orphan-check.md"
    ).read_text()

    backup_command = (
        packet_root / "backups/rust-write-proof/command.txt"
    ).read_text()
    backup_stdout = (
        packet_root / "backups/rust-write-proof/stdout.txt"
    ).read_text()
    backup_artifact = (
        packet_root / "backups/rust-write-proof/artifact-path.txt"
    ).read_text()
    backup_producer = (
        packet_root / "backups/rust-write-proof/producer-identity.md"
    ).read_text()
    backup_visibility = json.loads(
        (packet_root / "backups/rust-write-proof/list-visibility-after-write.json").read_text()
    )
    backup_post_switch_origin = (
        packet_root / "backups/python-stop-writing-proof/post-switch-artifact-origin.md"
    ).read_text()
    backup_non_emission = (
        packet_root / "backups/python-stop-writing-proof/python-non-emission-check.md"
    ).read_text()
    backup_pre_rollback = json.loads(
        (packet_root / "backups/rollback-discoverability/pre-rollback-metadata.json").read_text()
    )
    backup_post_rollback_list = json.loads(
        (packet_root / "backups/rollback-discoverability/post-rollback-list.json").read_text()
    )
    backup_post_rollback_read = (
        packet_root / "backups/rollback-discoverability/post-rollback-read.md"
    ).read_text()
    backup_duplicate_check = (
        packet_root / "backups/rollback-discoverability/duplicate-or-orphan-check.md"
    ).read_text()

    assert "existing local repo-head export proof bundle" in export_command
    assert ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json" in export_command
    assert "completed poll snapshot" in export_stdout
    assert "3e1acfd9-f0cd-47c5-b182-9111d2434a17" in export_stdout
    assert export_artifact == "/tmp/blackbox-phase-e-local-drill/storage/exports/0f359155-b8fa-476e-b1e0-e5e438352351/3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz\n"
    assert "gateway exact-match `POST /api/v1/data/export` routed to Rust API" in export_producer
    assert "published/shipped release-path write proof" in export_producer
    assert export_visibility["grounded_from_existing_local_bundle"] is True
    assert export_visibility["job_id"] == "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    assert export_visibility["download_status"] == 200
    assert export_visibility["export_history_item"]["download_ready"] is True
    assert "Observed producer evidence bundle" in export_post_switch_origin
    assert "Was a new artifact emitted by Python after switch: uncertain" in export_non_emission
    assert export_pre_rollback["rollback_attempted"] is True
    assert export_pre_rollback["artifact_path"] == "unknown"
    assert export_pre_rollback["artifact_identifier"] == "0fe9dcf8-2076-4600-8927-7df91a52f5ee.tar.gz"
    assert export_pre_rollback["rollback_bundle"] == ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json"
    assert export_post_rollback_list["list_status"] == "success"
    assert export_post_rollback_list["visible_after_rollback"] is True
    assert export_post_rollback_list["rollback_attempted"] is True
    assert export_post_rollback_list["artifact_identifier"] == "0fe9dcf8-2076-4600-8927-7df91a52f5ee.tar.gz"
    assert "separate rollback-supplement Rust-produced export artifact" in export_post_rollback_read
    assert "still not completion-grade published/shipped rollback proof" in export_post_rollback_read
    assert "Duplicate deletion observed: unknown" in export_duplicate_check

    assert "existing local repo-head backup proof bundle" in backup_command
    assert ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json" in backup_command
    assert "tar members" in backup_stdout
    assert "37051525-c5f8-4fd7-a571-54d6c205d06c" in backup_stdout
    assert backup_artifact == "/tmp/blackbox-phase-e-local-drill/storage/backups/a77d99ff-0e4e-4dc3-93a4-ee19a08c85bc/2026-04-22.tar.gz\n"
    assert "gateway exact-match `POST /api/v1/data/backup` reached the local Rust stack" in backup_producer
    assert "published/shipped release-path write proof" in backup_producer
    assert backup_visibility["grounded_from_existing_local_bundle"] is True
    assert backup_visibility["job_id"] == "37051525-c5f8-4fd7-a571-54d6c205d06c"
    assert backup_visibility["backup_list_item"]["filename"] == "2026-04-22.tar.gz"
    assert backup_visibility["tar_members"] == [{"name": "data.json", "size": 1850, "type": "file"}]
    assert "Observed producer evidence bundle" in backup_post_switch_origin
    assert "Was a new artifact emitted by Python after switch: uncertain" in backup_non_emission
    assert backup_pre_rollback["rollback_attempted"] is True
    assert backup_pre_rollback["artifact_path"] == "unknown"
    assert backup_pre_rollback["artifact_identifier"] == "2026-04-22.tar.gz"
    assert backup_pre_rollback["rollback_bundle"] == ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json"
    assert backup_post_rollback_list["list_status"] == "success"
    assert backup_post_rollback_list["visible_after_rollback"] is True
    assert backup_post_rollback_list["rollback_attempted"] is True
    assert backup_post_rollback_list["artifact_identifier"] == "2026-04-22.tar.gz"
    assert "separate rollback-supplement Rust-produced backup artifact" in backup_post_rollback_read
    assert "still not completion-grade published/shipped rollback proof" in backup_post_rollback_read
    assert "Duplicate deletion observed: unknown" in backup_duplicate_check

    assert packet_summary["exports"]["candidate_ready"] is False
    assert packet_summary["backups"]["candidate_ready"] is False
    assert packet_summary["exports"]["notes"][-1] == (
        "local repo-head live artifact baseline grounded from existing proof bundles only; published/shipped write proof, Python stop-writing proof, and completion-grade rollback proof remain open"
    )
    assert packet_summary["backups"]["notes"][-1] == (
        "local repo-head live artifact baseline grounded from existing proof bundles only; published/shipped write proof, Python stop-writing proof, and completion-grade rollback proof remain open"
    )

    assert summary["current_owner_baseline_grounded"] is True
    assert summary["local_artifact_baseline_grounded"] is True
    assert summary["grounded_file_count"] == 30
    assert summary["local_artifact_baseline"]["exports"]["live_summary"] == ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json"
    assert summary["local_artifact_baseline"]["exports"]["rollback_summary"] == ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json"
    assert summary["local_artifact_baseline"]["exports"]["live_job_id"] == "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    assert summary["local_artifact_baseline"]["exports"]["rollback_job_id"] == "0fe9dcf8-2076-4600-8927-7df91a52f5ee"
    assert summary["local_artifact_baseline"]["backups"]["live_summary"] == ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json"
    assert summary["local_artifact_baseline"]["backups"]["rollback_summary"] == ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json"
    assert summary["local_artifact_baseline"]["backups"]["live_job_id"] == "37051525-c5f8-4fd7-a571-54d6c205d06c"
    assert summary["local_artifact_baseline"]["backups"]["rollback_job_id"] == "7ae9872f-c170-4480-8ab8-f2a1d5917336"
    assert summary["packet_candidate_ready"] is False
    assert summary["packet_ownership_handoff_claimable"] is False
    assert summary["stop_line"]["current_owner_baseline_grounded"] is True
    assert summary["stop_line"]["local_artifact_baseline_grounded"] is True
    assert "existing local repo-head Rust export/backup live proof bundles and rollback supplements" in summary["conclusion"]


def test_readme_and_verification_index_batch_a_packet_helper_nonclaim_boundary():
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert "`prepare_backend_rust_batch_a_evidence_packet.py` now materializes" in readme
    assert "combined/export-only/backup-only Batch A packet scaffold" in normalized_readme
    assert "template/stub tree" in normalized_readme
    assert "current repo owner baseline" in normalized_readme
    assert "published-baseline-status.md" in normalized_readme
    assert "Rust-compatible export/backup artifact captures" in normalized_readme
    assert "generated combined/export-only packet" in normalized_readme
    assert "explicit not-attempted proof-shape placeholders" in normalized_readme
    assert "--populate-local-artifact-baseline" in normalized_readme
    assert "existing local Rust export/backup live proof bundles plus the matching rollback supplements" in normalized_readme
    assert "blackbox-rust-export-worker" in normalized_readme
    assert "blackbox-rust-backup-worker" in normalized_readme
    assert "**not** live Batch A evidence" in readme
    assert "**not** storage/artifact ownership handoff" in readme
    assert "**not** Phase 5 decommission" in readme
    assert "**not** Python retirement" in readme

    assert (
        "python3 scripts/prepare_backend_rust_batch_a_evidence_packet.py --mode combined"
        in normalized_verification
    )
    assert "--mode export-only" in normalized_verification
    assert "--mode backup-only" in normalized_verification
    assert "--populate-current-owner-baseline" in normalized_verification
    assert "published-baseline-status.md" in normalized_verification
    assert "--populate-compatibility-probe" in normalized_verification
    assert "--populate-local-artifact-baseline" in normalized_verification
    assert "local repo-head Phase E export/backup live proof bundles plus the matching rollback supplements" in normalized_verification
    assert "--mode export-only --populate-current-owner-baseline --populate-compatibility-probe" in normalized_verification
    assert "must be UUIDs" in verification
    assert "blackbox-rust-export-worker" in normalized_verification
    assert "blackbox-rust-backup-worker" in normalized_verification
    assert "explicit not-attempted proof-shape placeholders" in normalized_verification
    assert "does **not** prove live Batch A evidence" in verification
    assert "does **not** prove live Rust write proof" in verification
    assert "does **not** prove Python stop-writing proof" in verification
    assert (
        "does **not** prove rollback discoverability after a real handoff"
        in verification
    )


def test_batch_a_first_live_evidence_shape_keeps_export_contract_nonclaim_boundary():
    batch_shape = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-first-live-evidence-shape-20260409.md"
    ).read_text()
    export_shape = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-export-first-evidence-instance-shape-20260409.md"
    ).read_text()
    backup_shape = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-backup-first-evidence-instance-shape-20260409.md"
    ).read_text()
    bundle_template = (
        REPO_ROOT
        / "docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md"
    ).read_text()

    assert "current repo-side Rust export trigger/download contract truth" in batch_shape
    assert "published-baseline-status.md" in batch_shape
    assert "published_baseline_ready" in batch_shape
    assert "current shipped split export trigger/download owner truth" in batch_shape
    assert "repo-side public Rust export trigger/download contract presence alone" in batch_shape

    assert "repo-side Rust public `POST /api/v1/data/export` contract exists" in export_shape
    assert "repo-side Rust public `GET /api/v1/data/export/{job_id}/download` contract exists" in export_shape
    assert "exact-match trigger + download ingress can now land on Rust" in export_shape
    assert "archive write/discoverability/storage/cleanup still remain Python" in export_shape
    assert "repo-side public trigger/download contract presence only" in export_shape
    assert "published-baseline-status.md" in export_shape
    assert "published_baseline_ready" in export_shape

    assert "published-baseline-status.md" in backup_shape
    assert "published_baseline_ready" in backup_shape

    assert "Current repo-side Rust export trigger/download contract truth:" in bundle_template
    assert "Current shipped split export trigger/download owner truth:" in bundle_template
    assert "repo-side public Rust export trigger/download contract presence alone" in bundle_template
    assert "published-baseline-status.md" in bundle_template
    assert "published_baseline_ready" in bundle_template
