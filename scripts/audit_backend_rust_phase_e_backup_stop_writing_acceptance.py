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
RUST_ONLY_BACKUP_TRIGGER = RUST_ONLY_DIR / "05-backup-trigger.json"
RUST_ONLY_BACKUP_POLLS = RUST_ONLY_DIR / "06-backup-polls.json"

BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_SERVICE_TEST = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)
BACKUP_PLAN = REPO_ROOT / ".omx/plans/phase-e-backup-post-producer-transfer-plan-20260419.md"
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
        / f"phase-e-backup-stop-writing-acceptance-audit-{now_utc_compact()}"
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


def _final_backup_poll(backup_polls: list[dict[str, Any]]) -> dict[str, Any]:
    if not backup_polls:
        return {}
    return backup_polls[-1]


def _final_backup_job_body(backup_polls: list[dict[str, Any]]) -> dict[str, Any]:
    return _final_backup_poll(backup_polls).get("job_status", {}).get("body", {})


def _final_backup_list_items(backup_polls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _final_backup_poll(backup_polls).get("backups", {}).get("body", {}).get(
        "backups", []
    )


def _section(content: str, start: str, end: str) -> str:
    start_pos = content.find(start)
    if start_pos == -1:
        return ""
    end_pos = content.find(end, start_pos + len(start))
    if end_pos == -1:
        return content[start_pos:]
    return content[start_pos:end_pos]


def audit_rust_only_backup_stop_writing(
    *,
    runtime: dict[str, Any],
    backup_trigger: dict[str, Any],
    backup_polls: list[dict[str, Any]],
) -> tuple[dict[str, bool], dict[str, Any]]:
    snapshot = runtime.get("snapshot", {})
    expected_services = {
        "blackbox-gateway": "chouann/blackbox-gateway:0.2.13",
        "blackbox-rust-api": "chouann/blackbox-rust-api:0.2.13",
        "blackbox-rust-backup-worker": "chouann/blackbox-rust-backup-worker:0.2.13",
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

    trigger_body = backup_trigger.get("body", {})
    trigger_job_id = trigger_body.get("job_id")
    target_date = trigger_body.get("target_date")
    expected_filename = f"{target_date}.tar.gz" if _is_nonempty_str(target_date) else None
    job_body = _final_backup_job_body(backup_polls)
    job_result, job_result_shape_valid = _dict_payload(job_body, "result")
    backup_items = _final_backup_list_items(backup_polls)
    matching_backup = next(
        (item for item in backup_items if item.get("filename") == expected_filename),
        None,
    )
    observed_size = job_result.get("size_bytes")

    checks = {
        "published_rust_only_runtime_uses_expected_backup_images": expected_images_match
        and expected_services_healthy,
        "published_rust_only_runtime_excludes_python_api_and_worker": "blackbox-api"
        not in snapshot
        and "blackbox-worker" not in snapshot,
        "published_rust_only_trigger_accepted_backup_request": backup_trigger.get("status")
        == 200
        and trigger_body.get("status") == "pending"
        and _is_nonempty_str(trigger_job_id)
        and _is_nonempty_str(target_date),
        "same_backup_job_result_is_object": job_result_shape_valid,
        "same_backup_job_completed_with_target_date_filename_and_size": job_body.get("id")
        == trigger_job_id
        and _is_nonempty_str(trigger_job_id)
        and _is_nonempty_str(target_date)
        and job_body.get("job_type") == "backup"
        and job_body.get("status") == "completed"
        and job_result_shape_valid
        and job_result.get("target_date") == target_date
        and job_result.get("filename") == expected_filename
        and _is_strict_positive_int(observed_size),
        "same_backup_archive_visible_in_backup_list": bool(matching_backup)
        and matching_backup.get("date") == target_date
        and matching_backup.get("size_bytes") == observed_size,
    }
    accepted_scope = {
        "artifact_class": "backups",
        "accepted_boundary": "published rust-only exact-match backup stop-writing acceptance",
        "job_id": trigger_job_id,
        "target_date": target_date,
        "filename": expected_filename,
        "size_bytes": observed_size,
        "absent_python_services": ["blackbox-api", "blackbox-worker"],
        "runtime_services": sorted(expected_services),
        "release_tag": "v0.2.13",
    }
    return checks, accepted_scope


def audit_manual_and_cron_non_python_boundaries(
    *,
    backup_router: str,
    backup_router_test: str,
    backup_service: str,
    backup_service_test: str,
) -> dict[str, bool]:
    backup_route = _section(
        backup_router,
        '@router.post("/backup", response_model=BackupCreateResponse)',
        '@router.post("/restore"',
    )
    candidate_branch_pos = backup_route.find("if rust_candidate_write_enabled():")
    python_job_pos = backup_route.find("job = AsyncJob(")
    python_enqueue_pos = backup_route.find("await backup_user_task.kiq")

    cron_task = _section(backup_service, "async def backup_cron_task()", "async def ")
    cron_candidate_pos = cron_task.find("if candidate_write_active:")
    cron_rust_start_pos = cron_task.find("rust_job = await create_candidate_backup_start")
    cron_python_create_pos = cron_task.find("path = await create_backup")
    cron_python_cleanup_pos = cron_task.find("cleaned = cleanup_old_backups_if_enabled")

    return {
        "manual_candidate_branch_precedes_python_async_job_creation": candidate_branch_pos
        != -1
        and python_job_pos != -1
        and candidate_branch_pos < python_job_pos,
        "manual_candidate_branch_precedes_python_backup_task_enqueue": candidate_branch_pos
        != -1
        and python_enqueue_pos != -1
        and candidate_branch_pos < python_enqueue_pos,
        "manual_router_test_asserts_no_python_async_job_or_taskiq_enqueue": (
            "test_trigger_backup_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue"
            in backup_router_test
            and "mock_backup_task.kiq.assert_not_awaited()" in backup_router_test
            and "mock_db.add.assert_not_called()" in backup_router_test
            and "mock_db.commit.assert_not_awaited()" in backup_router_test
            and "mock_db.refresh.assert_not_awaited()" in backup_router_test
        ),
        "cron_candidate_branch_precedes_python_archive_and_cleanup": cron_candidate_pos
        != -1
        and cron_rust_start_pos != -1
        and cron_python_create_pos != -1
        and cron_python_cleanup_pos != -1
        and cron_candidate_pos < cron_rust_start_pos < cron_python_create_pos
        and cron_rust_start_pos < cron_python_cleanup_pos,
        "cron_test_asserts_no_python_archive_create_or_cleanup": (
            "test_candidate_write_cron_delegates_to_rust_backup_start"
            in backup_service_test
            and "mock_create_backup.assert_not_awaited()" in backup_service_test
            and "mock_cleanup.assert_not_called()" in backup_service_test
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
        "backup_stop_writing_uses_rust_only_attribution_job": accepted_scope.get("job_id")
        == attribution_layer.get("backup_job_id"),
        "rollback_discoverability_remains_distinct_job_layer": _is_nonempty_str(
            rollback_layer.get("backup_job_id")
        )
        and rollback_layer.get("backup_job_id") != accepted_scope.get("job_id"),
        "same_backup_filename_remains_below_cleanup_coupled_handoff": (
            _is_nonempty_str(rollback_layer.get("backup_job_id"))
            and rollback_layer.get("backup_filename") == accepted_scope.get("filename")
            and rollback_layer.get("backup_job_id") != accepted_scope.get("job_id")
        ),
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
    backup_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    command = "audit_backend_rust_phase_e_backup_stop_writing_acceptance.py"
    acceptance_phrase = "backup stop-writing acceptance is now closed only for the published rust-only exact-match backup artifact"
    not_handoff_phrase = "not full Phase E storage/artifact handoff"
    cleanup_pending = "backup cleanup-coupled handoff acceptance remains pending"
    completion_plan_text = " ".join(completion_plan.split())
    backup_plan_text = " ".join(backup_plan.split())
    backend_rust_readme_text = " ".join(backend_rust_readme.split())
    verification_evidence_text = " ".join(verification_evidence.split())

    return {
        "completion_plan_records_backup_stop_writing_acceptance_closed_narrowly": (
            command in completion_plan_text
            and acceptance_phrase in completion_plan_text
            and cleanup_pending in completion_plan_text
            and not_handoff_phrase in completion_plan_text
        ),
        "backup_plan_records_backup_stop_writing_acceptance_without_cleanup_handoff": (
            command in backup_plan_text
            and acceptance_phrase in backup_plan_text
            and cleanup_pending in backup_plan_text
        ),
        "readme_indexes_backup_stop_writing_acceptance_audit": (
            command in backend_rust_readme_text
            and acceptance_phrase in backend_rust_readme_text
            and not_handoff_phrase in backend_rust_readme_text
        ),
        "verification_evidence_indexes_backup_stop_writing_acceptance_audit": (
            command in verification_evidence_text
            and acceptance_phrase in verification_evidence_text
            and not_handoff_phrase in verification_evidence_text
        ),
    }


def audit_route_owner_manifest_boundary(*, route_owner_manifest: str) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    return {
        "route_owner_manifest_keeps_backup_storage_owner_python_below_handoff": _has_all(
            manifest,
            "- storage/artifact owner = Python",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned "
            "route-family (exact backup trigger exception -> Rust; no mounted "
            "Python backup public ingress rollback target) | production | Rust "
            "AsyncJob/backup closeout for the narrow runtime lane; Python route "
            "is compatibility/reference only and not mounted | Rust for manual "
            "and cron backup producer entrypoints when enabled | Python scheduler "
            "remains authoritative; Rust has no full scheduler handoff | Python | "
            "No mounted Python POST /api/v1/data/backup rollback target; restore "
            "reviewed Python route mount or approved backup ingress service before "
            "rollback; backup_user_task and backup_cron_task remain residual runtime "
            "services |",
            "Status: Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary.",
            "Nonclaim: Do not widen Rust-owned exact backup trigger ingress into backup storage/artifact ownership, cleanup ownership, scheduler transfer, broad `/api` cutover, or Python retirement.",
            "live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned until a later handoff",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        )
    }


def build_summary(
    *,
    acceptance_gap_summary: dict[str, Any],
    runtime: dict[str, Any],
    backup_trigger: dict[str, Any],
    backup_polls: list[dict[str, Any]],
    backup_router: str,
    backup_router_test: str,
    backup_service: str,
    backup_service_test: str,
    completion_plan: str,
    backup_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_owner_manifest: str,
) -> dict[str, Any]:
    backup_acceptance, accepted_scope = audit_rust_only_backup_stop_writing(
        runtime=runtime,
        backup_trigger=backup_trigger,
        backup_polls=backup_polls,
    )
    non_python_boundaries = audit_manual_and_cron_non_python_boundaries(
        backup_router=backup_router,
        backup_router_test=backup_router_test,
        backup_service=backup_service,
        backup_service_test=backup_service_test,
    )
    acceptance_layering = audit_acceptance_layering(
        acceptance_gap_summary=acceptance_gap_summary,
        accepted_scope=accepted_scope,
    )
    docs_acceptance = audit_docs_acceptance(
        completion_plan=completion_plan,
        backup_plan=backup_plan,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    manifest_boundary = audit_route_owner_manifest_boundary(
        route_owner_manifest=route_owner_manifest,
    )

    stop_line = {
        "published_rust_only_backup_stop_writing_acceptance_ready": all(
            backup_acceptance.values()
        ),
        "manual_and_cron_non_python_writer_boundaries_ready": all(
            non_python_boundaries.values()
        ),
        "acceptance_layering_ready": all(acceptance_layering.values()),
        "docs_acceptance_ready": all(docs_acceptance.values()),
        "route_owner_manifest_boundary_ready": all(manifest_boundary.values()),
    }
    stop_line["phase_e_backup_stop_writing_acceptance_ready"] = all(stop_line.values())

    return {
        "files": {
            "acceptance_gap_audit": display_path(ACCEPTANCE_GAP_AUDIT),
            "rust_only_runtime": display_path(RUST_ONLY_RUNTIME),
            "rust_only_backup_trigger": display_path(RUST_ONLY_BACKUP_TRIGGER),
            "rust_only_backup_polls": display_path(RUST_ONLY_BACKUP_POLLS),
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_router_test": display_path(BACKUP_ROUTER_TEST),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_service_test": display_path(BACKUP_SERVICE_TEST),
            "completion_plan": display_path(COMPLETION_PLAN),
            "backup_plan": display_path(BACKUP_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
        },
        "accepted_scope": accepted_scope,
        "checks": {
            "published_rust_only_backup_stop_writing_acceptance": backup_acceptance,
            "manual_and_cron_non_python_writer_boundaries": non_python_boundaries,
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
            "Phase E backup stop-writing acceptance is now explicit and executable "
            "for the published rust-only exact-match backup artifact only: published "
            "v0.2.13 Rust gateway/API/backup-worker services accepted backup job "
            f"{accepted_scope.get('job_id')} for {accepted_scope.get('target_date')}, "
            f"the same job reached completed with {accepted_scope.get('filename')} / "
            f"{accepted_scope.get('size_bytes')} bytes, the backup list observed the "
            "same archive, the runtime snapshot excludes Python API/worker services, "
            "and repo tests/source keep manual plus cron candidate-write backup paths "
            "from creating Python AsyncJob/TaskIQ/archive/cleanup work. This closes "
            "the backup-only Python stop-writing acceptance boundary, while preserving "
            "the same-filename evidence-layer separation and leaving backup cleanup "
            "coupling, rollback handoff acceptance, external sign-off, restore/upload/media, "
            "cleanup, Phase E completion, and Python retirement open."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Phase E backup stop-writing acceptance can be closed "
            "narrowly from the published rust-only exact-match backup evidence."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        acceptance_gap_summary=_read_json(ACCEPTANCE_GAP_AUDIT),
        runtime=_read_json(RUST_ONLY_RUNTIME),
        backup_trigger=_read_json(RUST_ONLY_BACKUP_TRIGGER),
        backup_polls=_read_json(RUST_ONLY_BACKUP_POLLS),
        backup_router=BACKUP_ROUTER.read_text(),
        backup_router_test=BACKUP_ROUTER_TEST.read_text(),
        backup_service=BACKUP_SERVICE.read_text(),
        backup_service_test=BACKUP_SERVICE_TEST.read_text(),
        completion_plan=COMPLETION_PLAN.read_text(),
        backup_plan=BACKUP_PLAN.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase-e-backup-stop-writing-acceptance] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_e_backup_stop_writing_acceptance_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
