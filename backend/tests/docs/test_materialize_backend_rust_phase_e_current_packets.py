from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_phase_e_current_packets.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_phase_e_current_packets", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _restore_handoff_summary(**gate_overrides):
    gates = {
        "restore_handoff_evidence_packet_ready": True,
        "restore_stage_swap_parity_truth_ready": True,
        "stage_and_swap_parity_plan_ready": True,
        "restore_worker_runtime_unit_ready": True,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    gates.update(gate_overrides)
    return {
        "stop_line": {"restore_handoff_evidence_truth_ready": True},
        "restore_handoff_gates": gates,
    }


def _restore_live_probe_summary(**stop_overrides):
    stop_line = {
        "restore_runtime_live_probe_executable": True,
        "restore_worker_container_ready": True,
        "python_old_restore_consumer_shutdown_proof_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
    }
    stop_line.update(stop_overrides)
    return {"stop_line": stop_line}


def _restore_closeout_summary(**current_overrides):
    current = {
        "restore_closeout_current_ready": True,
        "restore_status_closeout_parity_evidence_ready": True,
    }
    current.update(current_overrides)
    return {"restore_closeout_current": current}


def _restore_rollback_policy_summary(**current_overrides):
    current = {
        "restore_rollback_policy_current_ready": True,
        "restore_in_flight_rollback_policy_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
    }
    current.update(current_overrides)
    return {"restore_rollback_policy_current": current}


def _stop_line_summary(**items):
    return {"stop_line": items}


def test_restore_current_packet_materializes_evidence_only_gate():
    module = _load_module()

    packet = module.build_restore_current_packet(
        restore_handoff_summary=_restore_handoff_summary(),
        restore_handoff_ref="restore/summary.json",
        restore_live_probe_summary=_restore_live_probe_summary(),
        restore_live_probe_ref="restore-live/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        route_owner_schema_summary=_stop_line_summary(
            route_owner_manifest_schema_truth_ready=True
        ),
        route_owner_schema_ref="route-owner/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
        restore_closeout_summary=_restore_closeout_summary(),
        restore_closeout_ref="restore-closeout/summary.json",
        restore_rollback_policy_summary=_restore_rollback_policy_summary(),
        restore_rollback_policy_ref="restore-rollback-policy/summary.json",
    )

    assert packet["restore_handoff_packet"]["ready"] is True
    assert packet["restore_worker_runtime_unit"]["ready"] is True
    assert packet["restore_live_probe_observation"]["ready"] is True
    assert packet["stage_swap_parity_plan"]["ready"] is True
    assert packet["restore_status_closeout_parity_evidence"]["ready"] is True
    assert packet["restore_in_flight_rollback_policy_evidence"]["ready"] is True
    assert packet["rollback_after_rust_restore_effects_evidence"]["ready"] is True
    assert (
        packet["restore_status_closeout_parity_evidence"]["evidence_ref"]
        == "restore-closeout/summary.json#restore_closeout_current.restore_status_closeout_parity_evidence_ready"
    )
    assert (
        packet["restore_in_flight_rollback_policy_evidence"]["evidence_ref"]
        == "restore-rollback-policy/summary.json#restore_rollback_policy_current.restore_in_flight_rollback_policy_ready"
    )
    assert (
        packet["rollback_after_rust_restore_effects_evidence"]["evidence_ref"]
        == "restore-rollback-policy/summary.json#restore_rollback_policy_current.rollback_after_rust_restore_effects_ready"
    )
    assert packet["stop_line"] == {
        "restore_handoff_evidence_truth_ready": True,
        "restore_stage_swap_parity_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "storage_artifact_blocker_truth_ready": True,
    }
    assert "not restore/import status closeout handoff" in packet["non_claims"]
    assert "not restore runtime handoff" in packet["non_claims"]
    assert "not storage/artifact ownership handoff" in packet["non_claims"]
    assert "not Python retirement" in packet["non_claims"]


def test_restore_current_packet_rejects_missing_status_closeout_or_rollback_refs():
    module = _load_module()

    missing_packet = module.build_restore_current_packet(
        restore_handoff_summary=_restore_handoff_summary(),
        restore_handoff_ref="restore/summary.json",
        restore_live_probe_summary=_restore_live_probe_summary(),
        restore_live_probe_ref="restore-live/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        route_owner_schema_summary=_stop_line_summary(
            route_owner_manifest_schema_truth_ready=True
        ),
        route_owner_schema_ref="route-owner/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
    )

    assert missing_packet["restore_status_closeout_parity_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert missing_packet["restore_in_flight_rollback_policy_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert missing_packet["rollback_after_rust_restore_effects_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }

    false_packet = module.build_restore_current_packet(
        restore_handoff_summary=_restore_handoff_summary(),
        restore_handoff_ref="restore/summary.json",
        restore_live_probe_summary=_restore_live_probe_summary(),
        restore_live_probe_ref="restore-live/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        route_owner_schema_summary=_stop_line_summary(
            route_owner_manifest_schema_truth_ready=True
        ),
        route_owner_schema_ref="route-owner/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
        restore_closeout_summary=_restore_closeout_summary(
            restore_closeout_current_ready=False
        ),
        restore_closeout_ref="restore-closeout/summary.json",
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            restore_in_flight_rollback_policy_ready=False,
            rollback_after_rust_restore_effects_ready=False,
        ),
        restore_rollback_policy_ref="restore-rollback-policy/summary.json",
    )

    assert false_packet["restore_status_closeout_parity_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert false_packet["restore_in_flight_rollback_policy_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert false_packet["rollback_after_rust_restore_effects_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }


def test_restore_current_packet_allows_partial_in_flight_rollback_policy_evidence():
    module = _load_module()

    packet = module.build_restore_current_packet(
        restore_handoff_summary=_restore_handoff_summary(),
        restore_handoff_ref="restore/summary.json",
        restore_live_probe_summary=_restore_live_probe_summary(),
        restore_live_probe_ref="restore-live/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        route_owner_schema_summary=_stop_line_summary(
            route_owner_manifest_schema_truth_ready=True
        ),
        route_owner_schema_ref="route-owner/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
        restore_closeout_summary=_restore_closeout_summary(),
        restore_closeout_ref="restore-closeout/summary.json",
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            restore_rollback_policy_current_ready=False,
            restore_in_flight_rollback_policy_ready=True,
            rollback_after_rust_restore_effects_ready=False,
        ),
        restore_rollback_policy_ref="restore-rollback-policy/summary.json",
    )

    assert packet["restore_in_flight_rollback_policy_evidence"] == {
        "ready": True,
        "evidence_ref": (
            "restore-rollback-policy/summary.json"
            "#restore_rollback_policy_current.restore_in_flight_rollback_policy_ready"
        ),
    }
    assert packet["rollback_after_rust_restore_effects_evidence"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert "not restore runtime handoff" in packet["non_claims"]
    assert "not storage/artifact ownership handoff" in packet["non_claims"]


def test_restore_current_packet_rejects_missing_live_probe_observation():
    module = _load_module()

    packet = module.build_restore_current_packet(
        restore_handoff_summary=_restore_handoff_summary(),
        restore_handoff_ref="restore/summary.json",
        restore_live_probe_summary=_restore_live_probe_summary(
            queue_drain_no_dual_consumer_observation_ready=False
        ),
        restore_live_probe_ref="restore-live/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        route_owner_schema_summary=_stop_line_summary(
            route_owner_manifest_schema_truth_ready=True
        ),
        route_owner_schema_ref="route-owner/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
    )

    assert packet["restore_live_probe_observation"] == {"ready": False, "evidence_ref": ""}


def test_media_current_packet_materializes_evidence_only_boundary():
    module = _load_module()

    packet = module.build_media_current_packet(
        media_owner_summary=_stop_line_summary(
            media_owner_truth_ready=True,
            media_route_sources_ready=True,
        ),
        media_owner_ref="media/summary.json",
        broad_api_summary=_stop_line_summary(broad_public_api_blocker_truth_ready=True),
        broad_api_ref="broad/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
    )

    assert packet["metadata_list_exception"]["ready"] is True
    assert packet["candidate_write_helper_boundary"]["ready"] is True
    assert packet["route_family_storage_boundary"]["ready"] is True
    assert packet["stop_line"] == {
        "media_owner_truth_ready": True,
        "broad_api_default_unchanged": True,
        "route_family_cutover_blocked": True,
        "storage_artifact_handoff_blocked": True,
    }
    assert "It does not prove media upload/delete/file-serving ownership handoff." in packet[
        "non_claims"
    ]
    assert "It does not prove Python retirement." in packet["non_claims"]


def test_media_current_packet_rejects_missing_broad_api_blocker_truth():
    module = _load_module()

    packet = module.build_media_current_packet(
        media_owner_summary=_stop_line_summary(media_owner_truth_ready=True),
        media_owner_ref="media/summary.json",
        broad_api_summary=_stop_line_summary(broad_public_api_blocker_truth_ready=False),
        broad_api_ref="broad/summary.json",
        public_route_family_summary=_stop_line_summary(
            public_route_family_matrix_truth_ready=True
        ),
        public_route_family_ref="route-family/summary.json",
        storage_artifact_blocker_summary=_stop_line_summary(
            storage_artifact_blocker_truth_ready=True
        ),
        storage_artifact_blocker_ref="storage/summary.json",
    )

    assert packet["stop_line"]["broad_api_default_unchanged"] is False


def test_resolve_json_path_accepts_directory_with_named_summary(tmp_path):
    module = _load_module()
    summary_path = tmp_path / "public-route-family-matrix-truth-summary.json"
    summary_path.write_text('{"stop_line": {}}')

    assert module._resolve_json_path(tmp_path) == summary_path


def test_main_accepts_optional_restore_current_summaries_without_media_kwargs(
    tmp_path, monkeypatch
):
    module = _load_module()

    def write_summary(name, payload):
        path = tmp_path / name
        path.mkdir()
        (path / "summary.json").write_text(json.dumps(payload, ensure_ascii=False))
        return path

    restore_handoff = write_summary("restore-handoff", _restore_handoff_summary())
    restore_live = write_summary("restore-live", _restore_live_probe_summary())
    restore_closeout = write_summary("restore-closeout", _restore_closeout_summary())
    restore_rollback = write_summary(
        "restore-rollback", _restore_rollback_policy_summary()
    )
    media_owner = write_summary(
        "media-owner",
        _stop_line_summary(media_owner_truth_ready=True, media_route_sources_ready=True),
    )
    broad_api = write_summary(
        "broad-api", _stop_line_summary(broad_public_api_blocker_truth_ready=True)
    )
    public_route_family = write_summary(
        "public-route-family",
        _stop_line_summary(public_route_family_matrix_truth_ready=True),
    )
    route_owner_schema = write_summary(
        "route-owner-schema",
        _stop_line_summary(route_owner_manifest_schema_truth_ready=True),
    )
    storage_artifact = write_summary(
        "storage-artifact",
        _stop_line_summary(storage_artifact_blocker_truth_ready=True),
    )
    restore_output = tmp_path / "restore-output.json"
    media_output = tmp_path / "media-output.json"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "materialize_backend_rust_phase_e_current_packets.py",
            "--restore-handoff-summary",
            str(restore_handoff),
            "--restore-live-probe-summary",
            str(restore_live),
            "--restore-closeout-summary",
            str(restore_closeout),
            "--restore-rollback-policy-summary",
            str(restore_rollback),
            "--media-owner-summary",
            str(media_owner),
            "--broad-api-summary",
            str(broad_api),
            "--public-route-family-summary",
            str(public_route_family),
            "--route-owner-schema-summary",
            str(route_owner_schema),
            "--storage-artifact-blocker-summary",
            str(storage_artifact),
            "--restore-output",
            str(restore_output),
            "--media-output",
            str(media_output),
        ],
    )

    assert module.main() == 0
    assert restore_output.exists()
    assert media_output.exists()

    media_packet = json.loads(media_output.read_text())
    assert "restore_closeout" not in media_packet["source_summaries"]
    assert "restore_rollback_policy" not in media_packet["source_summaries"]
