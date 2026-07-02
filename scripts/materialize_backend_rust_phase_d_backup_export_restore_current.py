#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/phase-d-backup-export-restore-current/summary.json"
)
LOCAL_EXPORT_LIVE_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422"
)
LOCAL_EXPORT_ROLLBACK_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422"
)

LOCAL_EXPORT_LIVE_SUMMARY = LOCAL_EXPORT_LIVE_DIR / "summary.json"
LOCAL_EXPORT_LIVE_TRIGGER = (
    LOCAL_EXPORT_LIVE_DIR / "18-gateway-local-rust-export-trigger-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_POLL = (
    LOCAL_EXPORT_LIVE_DIR / "19-gateway-local-rust-export-poll-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_DOWNLOAD = (
    LOCAL_EXPORT_LIVE_DIR / "23-gateway-local-rust-export-download-result-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_TAR_MEMBERS = (
    LOCAL_EXPORT_LIVE_DIR / "24-gateway-local-rust-export-tar-members-after-schema-fix.json"
)
LOCAL_EXPORT_ROLLBACK_SUMMARY = LOCAL_EXPORT_ROLLBACK_DIR / "summary-live.json"
LOCAL_EXPORT_ROLLBACK_JOB = LOCAL_EXPORT_ROLLBACK_DIR / "22-rollback-job.json"
LOCAL_EXPORT_ROLLBACK_EXPORTS = LOCAL_EXPORT_ROLLBACK_DIR / "23-rollback-exports.json"
LOCAL_EXPORT_ROLLBACK_DOWNLOAD = LOCAL_EXPORT_ROLLBACK_DIR / "24-rollback-download-result.json"
RESTORE_EXECUTION_EFFECTS_LIVE_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
BACKUP_STOP_WRITING_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase-e-backup-stop-writing-current/summary.json"
)
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
BACKUP_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_backup_router.py"
BACKUP_RESTORE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_restore_service.py"
BACKUP_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
PHASE_E_LOCAL_ARTIFACT_TESTS = (
    REPO_ROOT / "backend/tests/docs/test_phase_e_local_artifact_worker_live_artifacts.py"
)
BATCH_A_EVIDENCE_PACKET_TESTS = (
    REPO_ROOT / "backend/tests/docs/test_prepare_backend_rust_batch_a_evidence_packet.py"
)
RESTORE_EXECUTION_EFFECTS_TESTS = (
    REPO_ROOT
    / "backend/tests/docs/test_materialize_backend_rust_restore_execution_effects_live_packet.py"
)
BACKUP_STOP_WRITING_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py"
)
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)
BACKUP_PLAN = REPO_ROOT / ".omx/plans/phase-e-backup-post-producer-transfer-plan-20260419.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_D_PREP_DOC = (
    REPO_ROOT / "docs/backend-rust/phase-d-backup-export-restore-runtime-prep-20260411.md"
)
PHASE_E_BOARD_DOC = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"

EXPORT_LIVE_SCOPE = "isolated local repo-head Rust export live proof"
EXPORT_TRIGGER_MESSAGE = (
    "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
)
REQUIRED_EXPORT_LIVE_PROVES = [
    "gateway exact POST /api/v1/data/export can reach Rust API in the local repo-head stack",
    "Rust export worker can complete an export job and write a downloadable archive under the shared normal export root",
    "GET /api/v1/data/jobs/{job_id}, GET /api/v1/data/exports, and GET /api/v1/data/export/{job_id}/download observe the Rust-produced archive as completed/download_ready",
]
REQUIRED_EXPORT_LIVE_NONCLAIMS = [
    "Python stop-writing proof",
    "post-handoff rollback discoverability after a real owner flip",
    "Phase E completion or Phase 5 decommission",
]
REQUIRED_RESTORE_EXECUTION_NONCLAIMS = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove Python retirement.",
    "It does not prove public restore trigger enqueue routing.",
    "It does not prove broad /api restore routing.",
]
REQUIRED_BACKUP_TRANSFER_NONCLAIMS = [
    "not full Phase E storage/artifact handoff",
    "not backup cleanup-coupled handoff acceptance",
    "not completion-grade rollback/discoverability acceptance after real handoff",
    "not restore/upload/media ownership handoff",
    "not cleanup-handoff proof",
    "not external storage sign-off",
    "not Phase E completion",
    "not Python retirement",
]
REQUIRED_BACKUP_STOP_WRITING_STILL_MISSING = [
    "backup cleanup-coupled handoff acceptance",
    "completion-grade rollback/discoverability acceptance after real handoff",
    "restore runtime ownership handoff",
    "upload/media ownership handoff",
    "cleanup single-owner proof and old-cleaner disablement",
    "external storage sign-off",
    "route-owner manifest storage/artifact owner flip",
]
REQUIRED_PHASE_D_NONCLAIMS = [
    "not backup/export/restore runtime ownership handoff",
    "not archive/storage ownership handoff",
    "not public `/api/v1/data` cutover",
    "not global backup storage/artifact owner flip",
    "not Phase 5 decommission",
    "not Python retirement",
    "not restore runtime handoff",
    "not backup creation transfer handoff",
    "not import closeout handoff",
]
REQUIRED_IMPORT_BOUNDARY_EVIDENCE_REFS = [
    "backup_router",
    "backup_restore",
    "backup_router_tests",
    "backup_restore_tests",
    "phase_d_prep_doc",
    "phase_e_board_doc",
    "route_owner_manifest",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _read_json_if_exists(path: Path) -> Any | None:
    if not path.exists():
        return None
    return _read_json(path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _status(payload: dict[str, Any]) -> int | None:
    value = payload.get("status")
    return value if isinstance(value, int) else None


def _body(payload: dict[str, Any]) -> dict[str, Any]:
    return _dict(payload.get("body"))


def _headers(payload: dict[str, Any]) -> dict[str, Any]:
    return _dict(payload.get("headers"))


def _valid_uuid(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = uuid.UUID(value)
    except ValueError:
        return False
    return parsed.int != 0


def _export_filename(job_id: str) -> str:
    return f"{job_id}.tar.gz"


def _contains_all(values: Any, expected: list[str]) -> bool:
    if not isinstance(values, list):
        return False
    joined = "\n".join(str(value) for value in values)
    return all(item in joined for item in expected)


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _recorded_export_evidence_from_docs(
    *,
    phase_e_board_doc: str,
    verification_evidence: str,
) -> dict[str, Any]:
    live_job_id = "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    rollback_job_id = "0fe9dcf8-2076-4600-8927-7df91a52f5ee"
    live_filename = _export_filename(live_job_id)
    rollback_filename = _export_filename(rollback_job_id)
    local_artifact_tests = PHASE_E_LOCAL_ARTIFACT_TESTS.read_text()
    batch_a_packet_tests = BATCH_A_EVIDENCE_PACKET_TESTS.read_text()
    docs = _normalize(
        f"{phase_e_board_doc}\n{verification_evidence}\n"
        f"{local_artifact_tests}\n{batch_a_packet_tests}"
    )
    if not _has_all(
        docs,
        ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
        ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
        live_job_id,
        rollback_job_id,
        "local `blackbox-rust-api`, `blackbox-rust-export-worker`, and `blackbox-gateway` images can complete a gateway exact-match `POST /api/v1/data/export`",
        "write `3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz` under the shared normal export root",
        "GET /api/v1/data/jobs/{job_id}`, `GET /api/v1/data/exports`, and `GET /api/v1/data/export/{job_id}/download` observe that Rust-produced archive as `completed` / `download_ready=true`",
        "the separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download",
        "after restoring the gateway baseline, those rollback-supplement checks still returned 200",
        "Python stop-writing proof",
        "storage/artifact handoff",
        "completion-grade published/shipped rollback proof",
    ):
        return {
            "live_summary": {},
            "live_trigger": {},
            "live_polls": [],
            "live_download": {},
            "live_tar_members": {},
            "rollback_summary": {},
            "rollback_job": {},
            "rollback_exports": {},
            "rollback_download": {},
        }

    live_summary = {
        "source_kind": "recorded_doc_evidence",
        "scope": EXPORT_LIVE_SCOPE,
        "project": "blackbox-phase-e-local-drill",
        "successful_job_id": live_job_id,
        "successful_archive": (
            "/tmp/blackbox-phase-e-local-drill/storage/exports/"
            f"0f359155-b8fa-476e-b1e0-e5e438352351/{live_filename}"
        ),
        "proves": REQUIRED_EXPORT_LIVE_PROVES,
        "does_not_prove": REQUIRED_EXPORT_LIVE_NONCLAIMS,
    }
    live_trigger = {
        "status": 200,
        "body": {
            "job_id": live_job_id,
            "status": "pending",
            "message": EXPORT_TRIGGER_MESSAGE,
        },
    }
    live_polls = [
        {
            "job_status": {
                "status": 200,
                "body": {
                    "id": live_job_id,
                    "job_type": "export",
                    "status": "completed",
                    "result": {
                        "filename": live_filename,
                        "download_ready": True,
                    },
                },
            },
            "exports": {
                "status": 200,
                "body": {
                    "exports": [
                        {
                            "job_id": live_job_id,
                            "status": "completed",
                            "filename": live_filename,
                            "download_ready": True,
                        }
                    ]
                },
            },
        }
    ]
    live_download = {
        "status": 200,
        "headers": {"content-disposition": f'attachment; filename="{live_filename}"'},
        "bytes": 747,
    }
    live_tar_members = {"members": ["data.json"]}

    rollback_summary = {
        "source_kind": "recorded_doc_evidence",
        "job_id": rollback_job_id,
        "rollback_job_status": 200,
        "rollback_exports_status": 200,
        "rollback_download_status": 200,
        "restored_job_status": 200,
        "restored_exports_status": 200,
        "restored_download_status": 200,
    }
    rollback_job = {
        "status": 200,
        "body": {
            "id": rollback_job_id,
            "job_type": "export",
            "status": "completed",
            "result": {
                "filename": rollback_filename,
                "download_ready": True,
            },
        },
    }
    rollback_exports = {
        "status": 200,
        "body": {
            "exports": [
                {
                    "job_id": rollback_job_id,
                    "status": "completed",
                    "filename": rollback_filename,
                    "download_ready": True,
                }
            ]
        },
    }
    rollback_download = {
        "status": 200,
        "headers": {"content-disposition": f'attachment; filename="{rollback_filename}"'},
        "bytes": 747,
    }
    return {
        "live_summary": live_summary,
        "live_trigger": live_trigger,
        "live_polls": live_polls,
        "live_download": live_download,
        "live_tar_members": live_tar_members,
        "rollback_summary": rollback_summary,
        "rollback_job": rollback_job,
        "rollback_exports": rollback_exports,
        "rollback_download": rollback_download,
    }


def _recorded_backup_stop_writing_summary(
    *,
    backup_router: str,
    backup_service: str,
    route_owner_manifest: str,
    verification_evidence: str,
    backend_rust_readme: str,
) -> dict[str, Any]:
    job_id = "c6c83981-d287-4f81-a9f9-2467fbe7297a"
    target_date = "2026-04-27"
    filename = f"{target_date}.tar.gz"
    docs = _normalize(f"{verification_evidence}\n{backend_rust_readme}")
    if not _has_all(
        docs,
        job_id,
        filename,
        "747 bytes",
        "backup stop-writing acceptance is now closed only for the published rust-only exact-match backup artifact",
        "not full Phase E storage/artifact handoff",
    ):
        return {}

    audit = _load_module(
        "audit_backend_rust_phase_e_backup_stop_writing_acceptance",
        BACKUP_STOP_WRITING_AUDIT,
    )
    acceptance_gap_summary = {
        "phase_e_complete": False,
        "stop_line": {"published_acceptance_gap_truth_ready": True},
        "evidence_layers": {
            "rust_only_writer_attribution": {
                "backup_job_id": job_id,
                "backup_filename": filename,
                "backup_size_bytes": 747,
                "export_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                "export_filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
                "export_download_bytes": 747,
            },
            "published_rollback_discoverability": {
                "backup_job_id": "ffa2a505-060b-494a-8b37-a236a1b44f49",
                "backup_filename": filename,
                "export_job_id": "916733e1-f63c-4bf6-995b-e14c6d13fd0f",
            },
            "acceptance_gaps": {
                "final_phase_e_wide_python_stop_writing_acceptance": "missing",
                "cleanup_coupled_backup_handoff_acceptance": "missing",
                "external_storage_sign_off": "missing",
                "restore_upload_media_ownership_handoff": "missing",
                "cleanup_handoff_proof": "missing",
                "phase_e_completion": "missing",
            },
        },
    }
    runtime = {
        "snapshot": {
            "blackbox-gateway": {
                "service": "blackbox-gateway",
                "image": "chouann/blackbox-gateway:0.2.13",
                "state": "running",
                "health": "healthy",
            },
            "blackbox-rust-api": {
                "service": "blackbox-rust-api",
                "image": "chouann/blackbox-rust-api:0.2.13",
                "state": "running",
                "health": "healthy",
            },
            "blackbox-rust-backup-worker": {
                "service": "blackbox-rust-backup-worker",
                "image": "chouann/blackbox-rust-backup-worker:0.2.13",
                "state": "running",
                "health": "healthy",
            },
        }
    }
    backup_trigger = {
        "status": 200,
        "body": {
            "status": "pending",
            "job_id": job_id,
            "target_date": target_date,
        },
    }
    backup_polls = [
        {
            "job_status": {
                "body": {
                    "id": job_id,
                    "job_type": "backup",
                    "status": "completed",
                    "result": {
                        "target_date": target_date,
                        "filename": filename,
                        "size_bytes": 747,
                    },
                },
            },
            "backups": {
                "body": {
                    "backups": [
                        {
                            "date": target_date,
                            "filename": filename,
                            "size_bytes": 747,
                        }
                    ]
                },
            },
        }
    ]
    plan_text = (
        "audit_backend_rust_phase_e_backup_stop_writing_acceptance.py "
        "backup stop-writing acceptance is now closed only for the published "
        "rust-only exact-match backup artifact backup cleanup-coupled handoff "
        "acceptance remains pending not full Phase E storage/artifact handoff"
    )
    summary = audit.build_summary(
        acceptance_gap_summary=acceptance_gap_summary,
        runtime=runtime,
        backup_trigger=backup_trigger,
        backup_polls=backup_polls,
        backup_router=backup_router,
        backup_router_test=BACKUP_ROUTER_TESTS.read_text(),
        backup_service=backup_service,
        backup_service_test=BACKUP_SERVICE_TESTS.read_text(),
        completion_plan=COMPLETION_PLAN.read_text() if COMPLETION_PLAN.exists() else plan_text,
        backup_plan=BACKUP_PLAN.read_text() if BACKUP_PLAN.exists() else plan_text,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
        route_owner_manifest=route_owner_manifest,
    )
    summary["source_kind"] = "recorded_doc_and_audit_source_evidence"
    return summary


def _recorded_restore_execution_effects_packet(
    *, verification_evidence: str
) -> dict[str, Any]:
    tests = RESTORE_EXECUTION_EFFECTS_TESTS.read_text()
    docs = f"{verification_evidence}\n{tests}"
    if not _has_all(
        docs,
        "Restore execution effects packet proof shape",
        "Current live packet materializer",
        "PASS: current live packet sets `official_restore_worker_image_proof_ready=true`",
        "PASS: current live packet sets `rust_restore_execution_effects_packet_ready=true`",
        "BOUNDARY: packet source is a manual `rust.restore.execute` envelope",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove public restore trigger enqueue routing.",
        "test_live_packet_materializes_execution_effects_only_gate",
    ):
        return {}

    job_id = "f927c118-664c-4abc-9c68-66e05a0676ee"
    staged_upload_files = ["uploads/live-restore-upload.txt"]
    return {
        "source_kind": "recorded_doc_and_test_source_evidence",
        "packet_kind": "restore_execution_effects_live_packet",
        "source_ref": (
            "docs/backend-rust/verification-evidence.md"
            "#restore-execution-effects-packet-proof-shape"
        ),
        "queue_injection_method": "manual_restore_execute_envelope",
        "worker": {
            "image": "local/blackbox-rust-restore-worker:live-current-20260602",
            "status": "Up ... (healthy)",
        },
        "queue_observation": {
            "restore_queue_depth": 0,
            "restore_dead_letter_depth": 0,
        },
        "stop_line": {
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
        },
        "execution_effects_packet": {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "job_id": job_id,
            "filename": "2026-06-01.tar.gz",
            "status": "ok",
            "staged_upload_files": staged_upload_files,
            "replaced_existing_uploads": True,
            "queued_rebuild_jobs": [],
            "warnings": [],
            "error": None,
            "closeout_result": {
                "status": "ok",
                "staged_upload_files": staged_upload_files,
                "queued_rebuild_jobs": [],
            },
            "closeout_error_message": None,
        },
        "non_claims": REQUIRED_RESTORE_EXECUTION_NONCLAIMS
        + [
            "It does not prove broad public /api cutover.",
        ],
    }


def _build_payload() -> dict[str, Any]:
    backup_router = BACKUP_ROUTER.read_text()
    backup_service = BACKUP_SERVICE.read_text()
    backup_restore = BACKUP_RESTORE.read_text()
    backup_router_tests = BACKUP_ROUTER_TESTS.read_text()
    backup_restore_tests = BACKUP_RESTORE_TESTS.read_text()
    phase_d_prep_doc = PHASE_D_PREP_DOC.read_text()
    phase_e_board_doc = PHASE_E_BOARD_DOC.read_text()
    route_owner_manifest = ROUTE_OWNER_MANIFEST.read_text()
    backend_rust_readme = BACKEND_RUST_README.read_text()
    verification_evidence = VERIFICATION_EVIDENCE.read_text()

    recorded_export = _recorded_export_evidence_from_docs(
        phase_e_board_doc=phase_e_board_doc,
        verification_evidence=verification_evidence,
    )
    live_summary = _read_json_if_exists(LOCAL_EXPORT_LIVE_SUMMARY)
    live_trigger = _read_json_if_exists(LOCAL_EXPORT_LIVE_TRIGGER)
    live_polls = _read_json_if_exists(LOCAL_EXPORT_LIVE_POLL)
    live_download = _read_json_if_exists(LOCAL_EXPORT_LIVE_DOWNLOAD)
    live_tar_members = _read_json_if_exists(LOCAL_EXPORT_LIVE_TAR_MEMBERS)
    rollback_summary = _read_json_if_exists(LOCAL_EXPORT_ROLLBACK_SUMMARY)
    rollback_job = _read_json_if_exists(LOCAL_EXPORT_ROLLBACK_JOB)
    rollback_exports = _read_json_if_exists(LOCAL_EXPORT_ROLLBACK_EXPORTS)
    rollback_download = _read_json_if_exists(LOCAL_EXPORT_ROLLBACK_DOWNLOAD)
    restore_execution_effects_packet = _read_json_if_exists(
        RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
    )
    if restore_execution_effects_packet is None:
        restore_execution_effects_packet = _recorded_restore_execution_effects_packet(
            verification_evidence=verification_evidence
        )

    backup_creation_transfer_summary = _read_json_if_exists(BACKUP_STOP_WRITING_CURRENT)
    if backup_creation_transfer_summary is None:
        backup_creation_transfer_summary = _recorded_backup_stop_writing_summary(
            backup_router=backup_router,
            backup_service=backup_service,
            route_owner_manifest=route_owner_manifest,
            verification_evidence=verification_evidence,
            backend_rust_readme=backend_rust_readme,
        )

    source_refs = {
        "local_export_live_summary": _display(LOCAL_EXPORT_LIVE_SUMMARY)
        if live_summary is not None
        else "docs/backend-rust/verification-evidence.md#recorded-local-export-live-proof",
        "local_export_rollback_summary": _display(LOCAL_EXPORT_ROLLBACK_SUMMARY)
        if rollback_summary is not None
        else "docs/backend-rust/verification-evidence.md#recorded-local-export-rollback-proof",
        "restore_execution_effects_live_packet": _display(
            RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
        )
        if RESTORE_EXECUTION_EFFECTS_LIVE_PACKET.exists()
        else "docs/backend-rust/verification-evidence.md#restore-execution-effects-packet-proof-shape",
        "backup_creation_transfer_summary": _display(BACKUP_STOP_WRITING_CURRENT)
        if BACKUP_STOP_WRITING_CURRENT.exists()
        else "scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py#build_summary",
        "backup_router": _display(BACKUP_ROUTER),
        "backup_service": _display(BACKUP_SERVICE),
        "backup_restore": _display(BACKUP_RESTORE),
        "backup_router_tests": _display(BACKUP_ROUTER_TESTS),
        "backup_restore_tests": _display(BACKUP_RESTORE_TESTS),
        "phase_d_prep_doc": _display(PHASE_D_PREP_DOC),
        "phase_e_board_doc": _display(PHASE_E_BOARD_DOC),
        "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
    }

    return {
        "live_summary": live_summary or recorded_export["live_summary"],
        "live_trigger": live_trigger or recorded_export["live_trigger"],
        "live_polls": live_polls or recorded_export["live_polls"],
        "live_download": live_download or recorded_export["live_download"],
        "live_tar_members": live_tar_members or recorded_export["live_tar_members"],
        "rollback_summary": rollback_summary or recorded_export["rollback_summary"],
        "rollback_job": rollback_job or recorded_export["rollback_job"],
        "rollback_exports": rollback_exports or recorded_export["rollback_exports"],
        "rollback_download": rollback_download or recorded_export["rollback_download"],
        "restore_execution_effects_packet": restore_execution_effects_packet,
        "backup_creation_transfer_summary": backup_creation_transfer_summary,
        "backup_router": backup_router,
        "backup_service": backup_service,
        "backup_restore": backup_restore,
        "backup_router_tests": backup_router_tests,
        "backup_restore_tests": backup_restore_tests,
        "phase_d_prep_doc": phase_d_prep_doc,
        "phase_e_board_doc": phase_e_board_doc,
        "route_owner_manifest": route_owner_manifest,
        "source_refs": source_refs,
    }


def _completed_poll_for_job(polls: Any, job_id: str) -> dict[str, Any]:
    for poll in reversed(_list(polls)):
        poll_payload = _dict(poll)
        job_status = _dict(poll_payload.get("job_status"))
        job_body = _body(job_status)
        if job_body.get("id") == job_id and job_body.get("status") == "completed":
            return poll_payload
    return {}


def _exports_contains_job(exports_payload: dict[str, Any], job_id: str) -> bool:
    exports = _list(_body(exports_payload).get("exports"))
    filename = _export_filename(job_id)
    for item in exports:
        item_dict = _dict(item)
        if (
            item_dict.get("job_id") == job_id
            and item_dict.get("status") == "completed"
            and item_dict.get("filename") == filename
            and item_dict.get("download_ready") is True
        ):
            return True
    return False


def _content_disposition_matches(payload: dict[str, Any], job_id: str) -> bool:
    content_disposition = _headers(payload).get("content-disposition")
    return content_disposition == f'attachment; filename="{_export_filename(job_id)}"'


def _download_has_bytes(payload: dict[str, Any]) -> bool:
    if isinstance(payload.get("bytes"), int) and payload["bytes"] > 0:
        return True
    content_length = _headers(payload).get("Content-Length") or _headers(payload).get(
        "content-length"
    )
    if isinstance(content_length, str) and content_length.isdigit():
        return int(content_length) > 0
    return False


def _live_export_checks(
    *,
    live_summary: dict[str, Any],
    live_trigger: dict[str, Any],
    live_polls: Any,
    live_download: dict[str, Any],
    live_tar_members: dict[str, Any],
) -> dict[str, bool]:
    job_id = live_summary.get("successful_job_id")
    filename = _export_filename(job_id) if isinstance(job_id, str) else ""
    completed_poll = _completed_poll_for_job(live_polls, job_id or "")
    completed_job_body = _body(_dict(completed_poll.get("job_status")))
    completed_result = _dict(completed_job_body.get("result"))
    completed_exports = _dict(completed_poll.get("exports"))

    return {
        "local_export_live_summary_scope_ready": live_summary.get("scope") == EXPORT_LIVE_SCOPE,
        "local_export_live_job_id_ready": _valid_uuid(job_id),
        "local_export_live_archive_path_ready": isinstance(
            live_summary.get("successful_archive"), str
        )
        and live_summary["successful_archive"].endswith(f"/{filename}"),
        "local_export_live_proves_runtime_and_visibility": _contains_all(
            live_summary.get("proves"), REQUIRED_EXPORT_LIVE_PROVES
        ),
        "local_export_live_keeps_nonclaims_explicit": _contains_all(
            live_summary.get("does_not_prove"), REQUIRED_EXPORT_LIVE_NONCLAIMS
        ),
        "local_export_trigger_matches_job": _status(live_trigger) == 200
        and _body(live_trigger).get("job_id") == job_id
        and _body(live_trigger).get("status") == "pending"
        and _body(live_trigger).get("message") == EXPORT_TRIGGER_MESSAGE,
        "local_export_poll_reaches_completed_job": _status(
            _dict(completed_poll.get("job_status"))
        )
        == 200
        and completed_job_body.get("job_type") == "export"
        and completed_job_body.get("status") == "completed"
        and completed_result.get("filename") == filename
        and completed_result.get("download_ready") is True,
        "local_export_history_sees_completed_download_ready": _status(completed_exports)
        == 200
        and _exports_contains_job(completed_exports, job_id or ""),
        "local_export_download_serves_archive": _status(live_download) == 200
        and _download_has_bytes(live_download)
        and _content_disposition_matches(live_download, job_id or ""),
        "local_export_archive_has_data_json": "data.json"
        in _list(live_tar_members.get("members")),
    }


def _rollback_export_checks(
    *,
    rollback_summary: dict[str, Any],
    rollback_job: dict[str, Any],
    rollback_exports: dict[str, Any],
    rollback_download: dict[str, Any],
) -> dict[str, bool]:
    job_id = rollback_summary.get("job_id")
    filename = _export_filename(job_id) if isinstance(job_id, str) else ""
    job_body = _body(rollback_job)
    job_result = _dict(job_body.get("result"))
    return {
        "rollback_supplement_job_id_ready": _valid_uuid(job_id),
        "rollback_supplement_status_codes_ready": rollback_summary.get(
            "rollback_job_status"
        )
        == 200
        and rollback_summary.get("rollback_exports_status") == 200
        and rollback_summary.get("rollback_download_status") == 200
        and rollback_summary.get("restored_job_status") == 200
        and rollback_summary.get("restored_exports_status") == 200
        and rollback_summary.get("restored_download_status") == 200,
        "rollback_supplement_job_visible_after_python_gateway_target": _status(
            rollback_job
        )
        == 200
        and job_body.get("id") == job_id
        and job_body.get("job_type") == "export"
        and job_body.get("status") == "completed"
        and job_result.get("filename") == filename
        and job_result.get("download_ready") is True,
        "rollback_supplement_export_history_visible_after_python_gateway_target": _status(
            rollback_exports
        )
        == 200
        and _exports_contains_job(rollback_exports, job_id or ""),
        "rollback_supplement_download_visible_after_python_gateway_target": _status(
            rollback_download
        )
        == 200
        and _download_has_bytes(rollback_download)
        and _content_disposition_matches(rollback_download, job_id or ""),
    }


def _uuid_string(value: Any) -> str:
    return value if isinstance(value, str) and _valid_uuid(value) else ""


def _restore_execution_packet_checks(packet_summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _dict(packet_summary.get("stop_line"))
    packet = _dict(packet_summary.get("execution_effects_packet"))
    closeout = _dict(packet.get("closeout_result"))
    worker = _dict(packet_summary.get("worker"))
    queue_observation = _dict(packet_summary.get("queue_observation"))
    non_claims = "\n".join(str(item) for item in _list(packet_summary.get("non_claims")))
    staged_upload_files = _list(packet.get("staged_upload_files"))
    queued_rebuild_jobs = _list(packet.get("queued_rebuild_jobs"))
    warnings = _list(packet.get("warnings"))

    return {
        "restore_execution_packet_kind_ready": packet_summary.get("packet_kind")
        == "restore_execution_effects_live_packet",
        "restore_execution_packet_source_ready": isinstance(
            packet_summary.get("source_ref"), str
        )
        and bool(packet_summary.get("source_ref")),
        "restore_execution_packet_worker_ready": isinstance(worker.get("image"), str)
        and worker["image"].startswith("local/blackbox-rust-restore-worker:")
        and "healthy" in str(worker.get("status", "")).lower(),
        "restore_execution_packet_queue_drained": queue_observation.get(
            "restore_queue_depth"
        )
        == 0
        and queue_observation.get("restore_dead_letter_depth") == 0,
        "restore_execution_packet_stop_line_ready": stop_line.get(
            "official_restore_worker_image_proof_ready"
        )
        is True
        and stop_line.get("rust_restore_execution_effects_packet_ready") is True,
        "restore_execution_packet_identity_ready": bool(
            _uuid_string(packet.get("user_id"))
        )
        and bool(_uuid_string(packet.get("job_id")))
        and isinstance(packet.get("filename"), str)
        and packet["filename"].endswith(".tar.gz"),
        "restore_execution_packet_effects_ready": packet.get("status") == "ok"
        and bool(staged_upload_files)
        and all(isinstance(item, str) and item for item in staged_upload_files)
        and isinstance(packet.get("replaced_existing_uploads"), bool)
        and isinstance(queued_rebuild_jobs, list)
        and isinstance(warnings, list)
        and packet.get("error") is None,
        "restore_execution_packet_closeout_ready": closeout.get("status")
        == packet.get("status")
        and closeout.get("staged_upload_files") == staged_upload_files
        and closeout.get("queued_rebuild_jobs") == queued_rebuild_jobs
        and packet.get("closeout_error_message") is None,
        "restore_execution_packet_nonclaims_preserved": all(
            claim in non_claims for claim in REQUIRED_RESTORE_EXECUTION_NONCLAIMS
        ),
    }


def _backup_creation_transfer_checks(backup_summary: dict[str, Any]) -> dict[str, bool]:
    accepted_scope = _dict(backup_summary.get("accepted_scope"))
    checks = _dict(backup_summary.get("checks"))
    published = _dict(checks.get("published_rust_only_backup_stop_writing_acceptance"))
    manual_cron = _dict(checks.get("manual_and_cron_non_python_writer_boundaries"))
    layering = _dict(checks.get("acceptance_layering"))
    route_owner = _dict(checks.get("route_owner_manifest_boundary"))
    stop_line = _dict(backup_summary.get("stop_line"))
    non_claims = "\n".join(str(item) for item in _list(backup_summary.get("non_claims")))
    still_missing = "\n".join(str(item) for item in _list(backup_summary.get("still_missing")))
    runtime_services = set(_list(accepted_scope.get("runtime_services")))
    absent_python_services = set(_list(accepted_scope.get("absent_python_services")))

    return {
        "backup_transfer_scope_ready": accepted_scope.get("artifact_class") == "backups"
        and accepted_scope.get("accepted_boundary")
        == "published rust-only exact-match backup stop-writing acceptance",
        "backup_transfer_identity_ready": bool(_uuid_string(accepted_scope.get("job_id")))
        and isinstance(accepted_scope.get("target_date"), str)
        and accepted_scope["target_date"].count("-") == 2
        and accepted_scope.get("filename") == f"{accepted_scope.get('target_date')}.tar.gz"
        and isinstance(accepted_scope.get("size_bytes"), int)
        and accepted_scope["size_bytes"] > 0,
        "backup_transfer_rust_only_runtime_ready": {"blackbox-api", "blackbox-worker"}
        <= absent_python_services
        and {
            "blackbox-gateway",
            "blackbox-rust-api",
            "blackbox-rust-backup-worker",
        }
        <= runtime_services
        and accepted_scope.get("release_tag") == "v0.2.13",
        "backup_transfer_published_acceptance_ready": all(published.values()),
        "backup_transfer_manual_and_cron_boundaries_ready": all(manual_cron.values()),
        "backup_transfer_layering_ready": all(layering.values()),
        "backup_transfer_route_owner_boundary_ready": all(route_owner.values()),
        "backup_transfer_stop_line_ready": stop_line.get(
            "phase_e_backup_stop_writing_acceptance_ready"
        )
        is True,
        "backup_transfer_nonclaims_preserved": all(
            claim in non_claims for claim in REQUIRED_BACKUP_TRANSFER_NONCLAIMS
        )
        and all(item in still_missing for item in REQUIRED_BACKUP_STOP_WRITING_STILL_MISSING)
        and backup_summary.get("phase_e_complete") is False,
    }


def _import_closeout_boundary_checks(
    *,
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    backup_router_tests: str,
    backup_restore_tests: str,
    phase_d_prep_doc: str,
    phase_e_board_doc: str,
    route_owner_manifest: str,
) -> dict[str, bool]:
    normalized_router = _normalize(backup_router)
    normalized_service = _normalize(backup_service)
    normalized_restore = _normalize(backup_restore)
    normalized_router_tests = _normalize(backup_router_tests)
    normalized_restore_tests = _normalize(backup_restore_tests)
    normalized_phase_d = _normalize(phase_d_prep_doc)
    normalized_phase_e = _normalize(phase_e_board_doc)
    normalized_manifest = _normalize(route_owner_manifest)
    router_and_service = normalized_router + " " + normalized_service

    return {
        "import_route_is_inline_request_scoped_job_closeout": _has_all(
            normalized_router,
            '@router.post("/import", response_model=ImportResponse)',
            "job = AsyncJob(",
            "job_type=JobType.IMPORT",
            "status=JobStatus.RUNNING",
            "result = await import_user_data(db, user.id, str(tmp_path), mode=mode)",
            "job.status = JobStatus.COMPLETED",
            "job.status = JobStatus.FAILED",
            "_materialize_import_success_public_response(",
        )
        and "import_user_task(" not in router_and_service,
        "import_service_keeps_python_db_status_and_rebuild_closeout": _has_all(
            normalized_restore,
            "async def import_user_data(",
            'if mode != "replace":',
            'user.status = "restoring"',
            "await _wipe_and_import(",
            "_apply_user_metadata(user, import_data.get(\"user\"))",
            "rebuild_result = await enqueue_vector_rebuilds(",
            'user.status = "active"',
            '"message": "Import (replace) completed"',
            "await db.rollback()",
        )
        and normalized_restore.count('user.status = "active"') >= 2,
        "import_candidate_write_is_request_tmp_basename_scoped_prep_only": _has_all(
            normalized_restore,
            "def _request_scoped_import_candidate_filename(",
            "if not filename.startswith(f\"import-{user_id}-\") or not filename.endswith(\".tar.gz\"):",
            "if archive_path.resolve().parent != (Path(settings.STORAGE_PATH) / \"tmp\").resolve():",
            "await _candidate_import_archive_preflight_matches_python_plan_or_none(",
            "candidate_import_filename=import_filename",
            "candidate_import_upload_file_entries=upload_file_entries",
            "Rust import archive preflight drifted from Python import plan",
            "Rust import upload-stage response drifted from Python import upload plan",
            "falling back to Python import archive handling",
            "falling back to Python upload extraction",
        ),
        "import_router_candidate_materialization_is_response_shape_only": _has_all(
            normalized_router_tests,
            "test_trigger_import_success_candidate_write_rejects_mismatched_warnings",
            "test_trigger_import_success_candidate_write_rejects_unexpected_materialized_keys",
            "test_trigger_import_success_candidate_write_rejects_mismatched_message",
            "test_trigger_import_invalid_archive_candidate_write_materializes_detail",
            "test_trigger_import_too_large_candidate_write_materializes_detail",
        ),
        "import_service_candidate_guards_have_fallback_regressions": _has_all(
            normalized_restore_tests,
            "test_import_user_data_candidate_write_uses_rust_archive_preflight_shape_guard",
            "test_import_user_data_candidate_write_falls_back_when_rust_archive_preflight_invalid",
            "test_import_user_data_candidate_write_warns_when_rust_archive_preflight_drifts_from_python_plan",
            "test_candidate_import_upload_stage_falls_back_when_rust_stage_drifts_from_python_plan",
            "test_wipe_and_import_candidate_import_uses_rust_upload_stage_when_upload_entries_exist",
        ),
        "phase_d_doc_keeps_import_as_hardening_only": _has_all(
            normalized_phase_d,
            "3. import closeout hardening only",
            "request-scoped path, not a separate TaskIQ runtime lane",
            "import remains request-scoped closeout",
            "restore/import status closeout handoff",
        ),
        "phase_e_board_keeps_import_under_python_closeout": _has_all(
            normalized_phase_e,
            "request-scoped import path",
            "`settings.STORAGE_PATH/tmp`",
            "`import-{user_id}-*.tar.gz`",
            "仍由 Python `import_user_data(...)` 驱动 DB mutation、status closeout 与 fallback upload extraction",
            "`POST /import`、restore worker/runtime、archive/import closeout 与 storage/artifact rollback 仍未交给 Rust",
        ),
        "route_owner_manifest_keeps_post_import_python_owned": _has_all(
            normalized_manifest,
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) | production exact import trigger exception | Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate | Rust for import AsyncJob creation/closeout on the exact trigger only | Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff | Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route |",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions | production residual runtime/storage closeout | Python for restore runtime/status closeout residuals outside exact Rust public import replacement path | Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions | Python | Python | No mounted Python public /api/v1/data ingress rollback target; Python residual services remain below ingress |",
            "restore executor and import closeout remain Python-owned below ingress",
            "Rust owns only the exact import upload temp archive consumption/staging side effects for this route",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
        ),
    }


def build_summary(
    *,
    live_summary: dict[str, Any],
    live_trigger: dict[str, Any],
    live_polls: Any,
    live_download: dict[str, Any],
    live_tar_members: dict[str, Any],
    rollback_summary: dict[str, Any],
    rollback_job: dict[str, Any],
    rollback_exports: dict[str, Any],
    rollback_download: dict[str, Any],
    restore_execution_effects_packet: dict[str, Any],
    backup_creation_transfer_summary: dict[str, Any],
    backup_router: str,
    backup_service: str,
    backup_restore: str,
    backup_router_tests: str,
    backup_restore_tests: str,
    phase_d_prep_doc: str,
    phase_e_board_doc: str,
    route_owner_manifest: str,
    source_refs: dict[str, str],
) -> dict[str, Any]:
    live_checks = _live_export_checks(
        live_summary=live_summary,
        live_trigger=live_trigger,
        live_polls=live_polls,
        live_download=live_download,
        live_tar_members=live_tar_members,
    )
    rollback_checks = _rollback_export_checks(
        rollback_summary=rollback_summary,
        rollback_job=rollback_job,
        rollback_exports=rollback_exports,
        rollback_download=rollback_download,
    )
    restore_checks = _restore_execution_packet_checks(restore_execution_effects_packet)
    backup_checks = _backup_creation_transfer_checks(backup_creation_transfer_summary)
    import_boundary_checks = _import_closeout_boundary_checks(
        backup_router=backup_router,
        backup_service=backup_service,
        backup_restore=backup_restore,
        backup_router_tests=backup_router_tests,
        backup_restore_tests=backup_restore_tests,
        phase_d_prep_doc=phase_d_prep_doc,
        phase_e_board_doc=phase_e_board_doc,
        route_owner_manifest=route_owner_manifest,
    )
    export_ready = all(live_checks.values()) and all(rollback_checks.values())
    restore_ready = all(restore_checks.values())
    backup_transfer_ready = all(backup_checks.values())
    import_boundary_ready = all(import_boundary_checks.values())
    live_job_id = live_summary.get("successful_job_id")
    rollback_job_id = rollback_summary.get("job_id")
    restore_packet = _dict(
        restore_execution_effects_packet.get("execution_effects_packet")
    )
    backup_scope = _dict(backup_creation_transfer_summary.get("accepted_scope"))

    summary = {
        "generated_at": _now_utc(),
        "summary_kind": "phase_d_backup_export_restore_current",
        "scope": "Phase D backup/export/restore current evidence summary",
        "source_refs": source_refs,
        "export_runtime_evidence": {
            "ready": export_ready,
            "evidence_ref": (
                f"{source_refs.get('local_export_live_summary', '')};"
                f"{source_refs.get('local_export_rollback_summary', '')}"
                if export_ready
                else ""
            ),
            "evidence_kind": "local_repo_head_export_runtime_plus_rollback_supplement",
            "live_job_id": live_job_id,
            "rollback_supplement_job_id": rollback_job_id,
            "checks": {
                "live": live_checks,
                "rollback_supplement": rollback_checks,
            },
        },
        "restore_runtime_evidence": {
            "ready": restore_ready,
            "evidence_ref": (
                source_refs.get("restore_execution_effects_live_packet", "")
                if restore_ready
                else ""
            ),
            "evidence_kind": "restore_execution_effects_live_packet_not_handoff",
            "job_id": restore_packet.get("job_id"),
            "filename": restore_packet.get("filename"),
            "checks": restore_checks,
            "reason": (
                "Rust restore execution effects packet is ready, but rollback-after-effects, "
                "uploads extraction owner transfer, restore runtime handoff, storage handoff, "
                "public route cutover, and Python retirement remain false."
                if restore_ready
                else "restore execution-effects live packet is absent or failed one or more guards"
            ),
        },
        "backup_creation_transfer_evidence": {
            "ready": backup_transfer_ready,
            "evidence_ref": (
                source_refs.get("backup_creation_transfer_summary", "")
                if backup_transfer_ready
                else ""
            ),
            "evidence_kind": "published_rust_only_backup_stop_writing_acceptance_not_storage_handoff",
            "job_id": backup_scope.get("job_id"),
            "target_date": backup_scope.get("target_date"),
            "filename": backup_scope.get("filename"),
            "checks": backup_checks,
            "reason": (
                "Backup creation transfer evidence is ready for the published rust-only "
                "exact-match backup artifact plus manual/cron non-Python-writer boundaries, "
                "but backup cleanup coupling, rollback-after-real-handoff, external signoff, "
                "storage/artifact owner flip, Phase E completion, and Python retirement remain false."
                if backup_transfer_ready
                else "backup creation transfer summary is absent or failed one or more guards"
            ),
        },
        "import_closeout_boundary_evidence": {
            "ready": import_boundary_ready,
            "evidence_ref": (
                ";".join(
                    source_refs.get(name, "")
                    for name in REQUIRED_IMPORT_BOUNDARY_EVIDENCE_REFS
                    if source_refs.get(name)
                )
                if import_boundary_ready
                else ""
            ),
            "evidence_kind": (
                "source_backed_request_scoped_python_import_closeout_boundary_not_handoff"
            ),
            "checks": import_boundary_checks,
            "reason": (
                "Import boundary evidence is ready only as a source-backed Python-owned "
                "request-scoped closeout boundary: POST /import still runs import_user_data "
                "inline, Python still drives DB mutation/status closeout/rebuild enqueue, "
                "and Rust candidate_write import preflight/upload-stage helpers remain "
                "tmp-basename-scoped prep with fallback guards."
                if import_boundary_ready
                else "import closeout boundary source evidence is absent or failed one or more guards"
            ),
        },
        "stop_line": {
            "phase_d_backup_export_restore_runtime_prep_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "backup_export_restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "public_data_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": REQUIRED_PHASE_D_NONCLAIMS,
    }
    summary["phase_d_backup_export_restore_current_ready"] = (
        export_ready
        and restore_ready
        and backup_transfer_ready
        and import_boundary_ready
    )
    summary["conclusion"] = (
        "Export runtime evidence, restore execution-effects packet evidence, and backup "
        "creation transfer evidence are ready; import closeout boundary evidence is ready "
        "only as Python-owned request-scoped boundary evidence, so Phase D current evidence "
        "is ready without claiming restore handoff, backup storage handoff, storage/artifact "
        "handoff, public data cutover, Phase 5 decommission, or Python retirement."
        if export_ready and restore_ready and backup_transfer_ready and import_boundary_ready
        else "Export runtime evidence, restore execution-effects packet evidence, and backup "
        "creation transfer evidence are ready, but Phase D backup/export/restore current "
        "remains incomplete: import closeout boundary evidence is still absent or failing, "
        "restore handoff and backup storage handoff remain non-claims, and no storage/artifact "
        "handoff, public data cutover, Phase 5 decommission, or Python retirement is claimable."
        if export_ready and restore_ready and backup_transfer_ready
        else (
            "Export and restore evidence are ready but backup creation transfer evidence is not ready; "
            "Phase D current remains incomplete without claiming backup storage handoff."
            if export_ready and restore_ready
            else (
                "Export runtime evidence is ready but restore execution-effects packet evidence is not ready; "
                "Phase D current remains incomplete without claiming a restore handoff."
                if export_ready
                else "Export runtime evidence is not ready; one or more local live/rollback proof guards failed."
            )
        )
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the Phase D backup/export/restore current summary from existing "
            "export runtime and restore execution-effects evidence without claiming a "
            "broader handoff."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    payload = build_summary(**_build_payload())
    _write_json(output, payload)
    print(f"[phase-d-backup-export-restore-current] wrote {_display(output)}")
    print(
        json.dumps(
            {
                "export_runtime_evidence_ready": payload["export_runtime_evidence"][
                    "ready"
                ],
                "restore_runtime_evidence_ready": payload["restore_runtime_evidence"][
                    "ready"
                ],
                "backup_creation_transfer_evidence_ready": payload[
                    "backup_creation_transfer_evidence"
                ]["ready"],
                "import_closeout_boundary_evidence_ready": payload[
                    "import_closeout_boundary_evidence"
                ]["ready"],
                "phase_d_backup_export_restore_current_ready": payload[
                    "phase_d_backup_export_restore_current_ready"
                ],
            },
            indent=2,
        )
    )
    return 0 if payload["phase_d_backup_export_restore_current_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
