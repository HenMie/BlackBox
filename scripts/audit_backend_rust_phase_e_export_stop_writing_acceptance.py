#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

ACCEPTANCE_GAP_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json"
)
RUST_ONLY_DIR = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427"
)
RUST_ONLY_RUNTIME = RUST_ONLY_DIR / "00-runtime-snapshot.json"
RUST_ONLY_EXPORT_TRIGGER = RUST_ONLY_DIR / "02-export-trigger.json"
RUST_ONLY_EXPORT_POLLS = RUST_ONLY_DIR / "03-export-polls.json"
RUST_ONLY_EXPORT_DOWNLOAD = RUST_ONLY_DIR / "04-export-download.json"

BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)
EXPORT_PROOF_CHECKLIST = (
    REPO_ROOT / ".omx/plans/phase-e-export-shipped-proof-checklist-20260421.md"
)
EXPORT_PROOF_HARNESS = REPO_ROOT / ".omx/plans/phase-e-export-proof-harness-slice-20260421.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir

    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"phase-e-export-stop-writing-acceptance-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _is_strict_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _dict_payload(payload: dict[str, Any], *keys: str) -> tuple[dict[str, Any], bool]:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict):
            return {}, False
        current = current.get(key)
    if not isinstance(current, dict):
        return {}, False
    return current, True


def _final_export_poll(export_polls: list[dict[str, Any]]) -> dict[str, Any]:
    if not export_polls:
        return {}
    return export_polls[-1]


def _final_export_job_body(export_polls: list[dict[str, Any]]) -> dict[str, Any]:
    return _final_export_poll(export_polls).get("job_status", {}).get("body", {})


def _final_export_history_items(export_polls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _final_export_poll(export_polls).get("exports", {}).get("body", {}).get(
        "exports", []
    )


def _artifact_name(job_id: object) -> str | None:
    if not _is_nonempty_str(job_id):
        return None
    return f"{job_id}.tar.gz"


def audit_rust_only_export_stop_writing(
    *,
    runtime: dict[str, Any],
    export_trigger: dict[str, Any],
    export_polls: list[dict[str, Any]],
    export_download: dict[str, Any],
) -> tuple[dict[str, bool], dict[str, Any]]:
    snapshot = runtime.get("snapshot", {})
    expected_services = {
        "blackbox-gateway": "chouann/blackbox-gateway:0.2.13",
        "blackbox-rust-api": "chouann/blackbox-rust-api:0.2.13",
        "blackbox-rust-export-worker": "chouann/blackbox-rust-export-worker:0.2.13",
    }
    expected_images_match = {
        service: snapshot.get(service, {}).get("image")
        for service in expected_services
    } == expected_services
    expected_services_healthy = all(
        snapshot.get(service, {}).get("state") == "running"
        and snapshot.get(service, {}).get("health") == "healthy"
        for service in expected_services
    )

    trigger_body = export_trigger.get("body", {})
    trigger_job_id = trigger_body.get("job_id")
    expected_filename = _artifact_name(trigger_job_id)
    job_body = _final_export_job_body(export_polls)
    job_result, job_result_shape_valid = _dict_payload(job_body, "result")
    history_items = _final_export_history_items(export_polls)
    matching_history_item = next(
        (item for item in history_items if item.get("job_id") == trigger_job_id),
        None,
    )

    observed_filename = job_result.get("filename")
    observed_size = job_result.get("size_bytes")
    download_disposition = export_download.get("headers", {}).get(
        "content-disposition", ""
    )

    checks = {
        "published_rust_only_runtime_uses_expected_export_images": expected_images_match
        and expected_services_healthy,
        "published_rust_only_runtime_excludes_python_api_and_worker": "blackbox-api"
        not in snapshot
        and "blackbox-worker" not in snapshot,
        "published_rust_only_trigger_accepted_export_request": export_trigger.get("status")
        == 200
        and trigger_body.get("status") == "pending"
        and _is_nonempty_str(trigger_job_id),
        "same_export_job_result_is_object": job_result_shape_valid,
        "same_export_job_completed_with_job_id_filename_and_size": job_body.get("id")
        == trigger_job_id
        and _is_nonempty_str(trigger_job_id)
        and job_body.get("job_type") == "export"
        and job_body.get("status") == "completed"
        and job_result_shape_valid
        and job_result.get("download_ready") is True
        and observed_filename == expected_filename
        and _is_nonempty_str(observed_filename)
        and _is_strict_positive_int(observed_size),
        "same_export_job_visible_in_history": bool(matching_history_item)
        and matching_history_item.get("status") == "completed"
        and matching_history_item.get("filename") == observed_filename
        and matching_history_item.get("size_bytes") == observed_size
        and matching_history_item.get("download_ready") is True,
        "same_export_artifact_download_matches_status_and_history": export_download.get(
            "status"
        )
        == 200
        and export_download.get("body_bytes") == observed_size
        and _is_nonempty_str(observed_filename)
        and observed_filename in download_disposition,
    }

    accepted_scope = {
        "artifact_class": "exports",
        "accepted_boundary": "published rust-only exact-match export stop-writing acceptance",
        "job_id": trigger_job_id,
        "filename": observed_filename,
        "size_bytes": observed_size,
        "absent_python_services": ["blackbox-api", "blackbox-worker"],
        "runtime_services": sorted(expected_services),
        "release_tag": "v0.2.13",
    }
    return checks, accepted_scope


def audit_router_non_python_boundary(
    *,
    backup_router: str,
    backup_router_test: str,
) -> dict[str, bool]:
    candidate_branch_pos = backup_router.find("if rust_candidate_write_enabled():")
    python_job_pos = backup_router.find("job = AsyncJob(", candidate_branch_pos)
    python_enqueue_pos = backup_router.find("await export_user_task.kiq", candidate_branch_pos)

    return {
        "router_candidate_write_branch_precedes_python_async_job_creation": (
            candidate_branch_pos != -1
            and python_job_pos != -1
            and candidate_branch_pos < python_job_pos
        ),
        "router_candidate_write_branch_precedes_python_export_task_enqueue": (
            candidate_branch_pos != -1
            and python_enqueue_pos != -1
            and candidate_branch_pos < python_enqueue_pos
        ),
        "router_test_asserts_no_python_async_job_creation": (
            "test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue"
            in backup_router_test
            and "mock_db.add.assert_not_called()" in backup_router_test
            and "mock_db.commit.assert_not_awaited()" in backup_router_test
            and "mock_db.refresh.assert_not_awaited()" in backup_router_test
        ),
        "router_test_asserts_no_python_export_task_enqueue": (
            "test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue"
            in backup_router_test
            and "mock_export_task.kiq.assert_not_awaited()" in backup_router_test
            and '"app.routers.backup.rust_candidate_write_enabled"' in backup_router_test
        ),
    }


def audit_acceptance_layering(
    *,
    acceptance_gap_summary: dict[str, Any],
    accepted_scope: dict[str, Any],
) -> dict[str, bool]:
    layers, layers_shape_valid = _dict_payload(
        acceptance_gap_summary,
        "evidence_layers",
    )
    rollback_layer, rollback_shape_valid = _dict_payload(
        layers,
        "published_rollback_discoverability",
    )
    attribution_layer, attribution_shape_valid = _dict_payload(
        layers,
        "rust_only_writer_attribution",
    )
    acceptance_gaps, acceptance_gaps_shape_valid = _dict_payload(
        layers,
        "acceptance_gaps",
    )
    stop_line, stop_line_shape_valid = _dict_payload(
        acceptance_gap_summary,
        "stop_line",
    )

    return {
        "acceptance_gap_summary_shape_is_valid": layers_shape_valid
        and rollback_shape_valid
        and attribution_shape_valid
        and acceptance_gaps_shape_valid
        and stop_line_shape_valid,
        "published_acceptance_gap_truth_is_ready": stop_line.get(
            "published_acceptance_gap_truth_ready"
        )
        is True
        and acceptance_gap_summary.get("phase_e_complete") is False,
        "export_stop_writing_uses_rust_only_attribution_job": accepted_scope.get("job_id")
        == attribution_layer.get("export_job_id"),
        "rollback_discoverability_remains_distinct_job_layer": _is_nonempty_str(
            rollback_layer.get("export_job_id")
        )
        and rollback_layer.get("export_job_id") != accepted_scope.get("job_id"),
        "full_phase_e_gates_remain_explicitly_missing": acceptance_gaps
        == {
            "final_phase_e_wide_python_stop_writing_acceptance": "missing",
            "cleanup_coupled_backup_handoff_acceptance": "missing",
            "external_storage_sign_off": "missing",
            "restore_upload_media_ownership_handoff": "missing",
            "cleanup_handoff_proof": "missing",
            "phase_e_completion": "missing",
        },
    }


def audit_docs_acceptance(
    *,
    completion_plan: str,
    export_proof_checklist: str,
    export_proof_harness: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    command = "audit_backend_rust_phase_e_export_stop_writing_acceptance.py"
    acceptance_phrase = "export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact"
    not_handoff_phrase = "not full Phase E storage/artifact handoff"
    completion_plan_text = " ".join(completion_plan.split())
    export_proof_checklist_text = " ".join(export_proof_checklist.split())
    export_proof_harness_text = " ".join(export_proof_harness.split())
    backend_rust_readme_text = " ".join(backend_rust_readme.split())
    verification_evidence_text = " ".join(verification_evidence.split())

    return {
        "completion_plan_records_export_stop_writing_acceptance_closed_narrowly": (
            command in completion_plan_text
            and acceptance_phrase in completion_plan_text
            and not_handoff_phrase in completion_plan_text
        ),
        "export_checklist_promotes_stop_writing_acceptance_without_external_signoff": (
            command in export_proof_checklist_text
            and acceptance_phrase in export_proof_checklist_text
            and "external storage sign-off remains pending" in export_proof_checklist_text
        ),
        "export_harness_moves_next_slice_beyond_acceptance_gap": (
            command in export_proof_harness_text
            and acceptance_phrase in export_proof_harness_text
            and "backup cleanup-coupled handoff acceptance" in export_proof_harness_text
        ),
        "readme_indexes_export_stop_writing_acceptance_audit": (
            command in backend_rust_readme_text
            and acceptance_phrase in backend_rust_readme_text
            and not_handoff_phrase in backend_rust_readme_text
        ),
        "verification_evidence_indexes_export_stop_writing_acceptance_audit": (
            command in verification_evidence_text
            and acceptance_phrase in verification_evidence_text
            and not_handoff_phrase in verification_evidence_text
        ),
    }


def audit_route_owner_manifest_boundary(*, route_owner_manifest: str) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    return {
        "route_owner_manifest_keeps_export_storage_owner_python_below_handoff": _has_all(
            manifest,
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | Rust-owned route-family "
            "(exact POST /export and download GET -> Rust; no mounted Python "
            "export public ingress rollback target) | production | Rust "
            "AsyncJob/export closeout for narrow runtime lane; Python export "
            "route is compatibility/reference only and not mounted; Python "
            "storage/archive residuals remain below ingress | Rust for export "
            "job emission | Rust worker lane only; no broad scheduler handoff | "
            "Python | No mounted Python POST /api/v1/data/export or export "
            "download rollback target; restore reviewed Python route mount or "
            "approved export service before rollback |",
            "Status: POST export trigger and download GET are Rust-owned public ingress; archive discoverability and storage owner chain remain Python-owned until later handoff.",
            "Nonclaim: Do not widen Rust-owned exact POST/download ingress into storage/artifact owner handoff, restore/import runtime closeout, broad `/api` cutover, or Python retirement.",
        )
    }


def build_summary(
    *,
    acceptance_gap_summary: dict[str, Any],
    runtime: dict[str, Any],
    export_trigger: dict[str, Any],
    export_polls: list[dict[str, Any]],
    export_download: dict[str, Any],
    backup_router: str,
    backup_router_test: str,
    completion_plan: str,
    export_proof_checklist: str,
    export_proof_harness: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_owner_manifest: str,
) -> dict[str, Any]:
    export_acceptance, accepted_scope = audit_rust_only_export_stop_writing(
        runtime=runtime,
        export_trigger=export_trigger,
        export_polls=export_polls,
        export_download=export_download,
    )
    router_boundary = audit_router_non_python_boundary(
        backup_router=backup_router,
        backup_router_test=backup_router_test,
    )
    acceptance_layering = audit_acceptance_layering(
        acceptance_gap_summary=acceptance_gap_summary,
        accepted_scope=accepted_scope,
    )
    docs_acceptance = audit_docs_acceptance(
        completion_plan=completion_plan,
        export_proof_checklist=export_proof_checklist,
        export_proof_harness=export_proof_harness,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    manifest_boundary = audit_route_owner_manifest_boundary(
        route_owner_manifest=route_owner_manifest,
    )

    stop_line = {
        "published_rust_only_export_stop_writing_acceptance_ready": all(
            export_acceptance.values()
        ),
        "router_non_python_writer_boundary_ready": all(router_boundary.values()),
        "acceptance_layering_ready": all(acceptance_layering.values()),
        "docs_acceptance_ready": all(docs_acceptance.values()),
        "route_owner_manifest_boundary_ready": all(manifest_boundary.values()),
    }
    stop_line["phase_e_export_stop_writing_acceptance_ready"] = all(stop_line.values())

    return {
        "files": {
            "acceptance_gap_audit": display_path(ACCEPTANCE_GAP_AUDIT),
            "rust_only_runtime": display_path(RUST_ONLY_RUNTIME),
            "rust_only_export_trigger": display_path(RUST_ONLY_EXPORT_TRIGGER),
            "rust_only_export_polls": display_path(RUST_ONLY_EXPORT_POLLS),
            "rust_only_export_download": display_path(RUST_ONLY_EXPORT_DOWNLOAD),
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_router_test": display_path(BACKUP_ROUTER_TEST),
            "completion_plan": display_path(COMPLETION_PLAN),
            "export_proof_checklist": display_path(EXPORT_PROOF_CHECKLIST),
            "export_proof_harness": display_path(EXPORT_PROOF_HARNESS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
        },
        "accepted_scope": accepted_scope,
        "checks": {
            "published_rust_only_export_stop_writing_acceptance": export_acceptance,
            "router_non_python_writer_boundary": router_boundary,
            "acceptance_layering": acceptance_layering,
            "docs_acceptance": docs_acceptance,
            "route_owner_manifest_boundary": manifest_boundary,
        },
        "stop_line": stop_line,
        "phase_e_complete": False,
        "still_missing": [
            "backup cleanup-coupled handoff acceptance",
            "completion-grade rollback/discoverability acceptance after real handoff",
            "restore runtime ownership handoff",
            "upload/media ownership handoff",
            "cleanup single-owner proof and old-cleaner disablement",
            "external storage sign-off",
            "route-owner manifest storage/artifact owner flip",
        ],
        "non_claims": [
            "not full Phase E storage/artifact handoff",
            "not backup cleanup-coupled handoff acceptance",
            "not completion-grade rollback/discoverability acceptance after real handoff",
            "not restore/upload/media ownership handoff",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "not Python retirement",
        ],
        "conclusion": (
            "Phase E export stop-writing acceptance is now explicit and executable "
            "for the published rust-only exact-match export artifact only: published "
            "v0.2.13 Rust gateway/API/export-worker services accepted export job "
            f"{accepted_scope.get('job_id')}, the same job reached completed with "
            f"{accepted_scope.get('filename')} / {accepted_scope.get('size_bytes')} bytes, "
            "history and download observed the same artifact, the runtime snapshot excludes "
            "Python API/worker services, and repo tests/source keep the Python router's "
            "candidate-write branch from creating a local AsyncJob or enqueueing "
            "`export_user_task`. This closes the export-only Python stop-writing "
            "acceptance boundary, while preserving the 2026-04-29 evidence-layer separation "
            "and leaving rollback handoff acceptance, backup cleanup coupling, external "
            "sign-off, restore/upload/media, cleanup, Phase E completion, and Python "
            "retirement open."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Phase E export stop-writing acceptance can be closed "
            "narrowly from the published rust-only exact-match export evidence."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        acceptance_gap_summary=_read_json(ACCEPTANCE_GAP_AUDIT),
        runtime=_read_json(RUST_ONLY_RUNTIME),
        export_trigger=_read_json(RUST_ONLY_EXPORT_TRIGGER),
        export_polls=_read_json(RUST_ONLY_EXPORT_POLLS),
        export_download=_read_json(RUST_ONLY_EXPORT_DOWNLOAD),
        backup_router=BACKUP_ROUTER.read_text(),
        backup_router_test=BACKUP_ROUTER_TEST.read_text(),
        completion_plan=COMPLETION_PLAN.read_text(),
        export_proof_checklist=EXPORT_PROOF_CHECKLIST.read_text(),
        export_proof_harness=EXPORT_PROOF_HARNESS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase-e-export-stop-writing-acceptance] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_e_export_stop_writing_acceptance_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
