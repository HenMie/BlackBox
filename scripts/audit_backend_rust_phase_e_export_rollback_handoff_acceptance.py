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
EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
)
PUBLISHED_FULL_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json"
)
EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json"
)
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)
EXPORT_PROOF_CHECKLIST = (
    REPO_ROOT / ".omx/plans/phase-e-export-shipped-proof-checklist-20260421.md"
)
EXPORT_PROOF_HARNESS = REPO_ROOT / ".omx/plans/phase-e-export-proof-harness-slice-20260421.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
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
        / f"phase-e-export-rollback-handoff-acceptance-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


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


def audit_existing_export_baseline(
    *,
    acceptance_gap_summary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
    published_full_rollback_summary: dict[str, Any],
    export_same_artifact_python_rollback_summary: dict[str, Any],
) -> tuple[dict[str, bool], dict[str, Any]]:
    accepted_scope, accepted_scope_shape_valid = _dict_payload(
        export_stop_writing_summary,
        "accepted_scope",
    )
    layers, layers_shape_valid = _dict_payload(
        acceptance_gap_summary,
        "evidence_layers",
    )
    attribution, attribution_shape_valid = _dict_payload(
        layers,
        "rust_only_writer_attribution",
    )
    rollback_layer, rollback_layer_shape_valid = _dict_payload(
        layers,
        "published_rollback_discoverability",
    )
    gaps, gaps_shape_valid = _dict_payload(layers, "acceptance_gaps")

    rollback_green = all(
        published_full_rollback_summary.get(key) == 200
        for key in (
            "rollback_export_job_status",
            "rollback_exports_status",
            "rollback_export_download_status",
            "restored_export_job_status",
            "restored_exports_status",
            "restored_export_download_status",
        )
    )
    rollback_job_id = published_full_rollback_summary.get("export_job_id")
    accepted_job_id = accepted_scope.get("job_id")
    same_artifact = export_same_artifact_python_rollback_summary.get(
        "accepted_export_artifact", {}
    )
    same_artifact_stop_line = export_same_artifact_python_rollback_summary.get(
        "stop_line", {}
    )
    accepted_size = accepted_scope.get("size_bytes")

    checks = {
        "export_stop_writing_acceptance_is_ready": export_stop_writing_summary.get(
            "stop_line", {}
        ).get("phase_e_export_stop_writing_acceptance_ready")
        is True,
        "export_stop_writing_accepted_scope_is_object": accepted_scope_shape_valid,
        "acceptance_gap_evidence_layers_are_objects": layers_shape_valid
        and attribution_shape_valid
        and rollback_layer_shape_valid
        and gaps_shape_valid,
        "accepted_export_scope_matches_rust_only_attribution_job": accepted_job_id
        == attribution.get("export_job_id"),
        "published_rollback_bundle_is_green_for_export_read_surfaces": rollback_green,
        "published_rollback_job_stays_distinct_from_stop_writing_artifact": _is_nonempty_str(
            rollback_job_id
        )
        and _is_nonempty_str(accepted_job_id)
        and rollback_job_id != accepted_job_id,
        "same_accepted_export_artifact_python_rollback_is_green": same_artifact_stop_line.get(
            "same_accepted_export_artifact_python_rollback_discoverable"
        )
        is True
        and _is_strict_positive_int(accepted_size)
        and same_artifact.get("job_id") == accepted_job_id
        and same_artifact.get("filename") == accepted_scope.get("filename")
        and same_artifact.get("expected_size_bytes") == accepted_size
        and same_artifact_stop_line.get("external_storage_signoff_for_export_transfer")
        is False
        and same_artifact_stop_line.get("route_owner_manifest_export_storage_flip")
        is False
        and same_artifact_stop_line.get("phase_e_complete") is False,
        "completion_grade_rollback_and_signoff_gaps_stay_missing": gaps.get(
            "external_storage_sign_off"
        )
        == "missing"
        and gaps.get("phase_e_completion") == "missing"
        and acceptance_gap_summary.get("phase_e_complete") is False,
    }
    baseline = {
        "accepted_boundary": accepted_scope.get("accepted_boundary"),
        "stop_writing_job_id": accepted_job_id,
        "stop_writing_filename": accepted_scope.get("filename"),
        "stop_writing_size_bytes": accepted_scope.get("size_bytes"),
        "published_rollback_job_id": rollback_layer.get("export_job_id"),
        "published_full_rollback_job_id": rollback_job_id,
        "same_artifact_python_rollback_job_id": same_artifact.get("job_id"),
        "same_artifact_python_rollback_summary": display_path(
            EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        "release_tag": accepted_scope.get("release_tag"),
    }
    return checks, baseline


def audit_external_signoff_boundary(*, route_owner_approval_packet: str) -> dict[str, bool]:
    packet = _normalize(route_owner_approval_packet)
    return {
        "route_owner_packet_keeps_storage_signoff_pending": _has_all(
            packet,
            "Storage migration ADR",
            "cleaner-handoff proof and final external verdict still pending",
            "approver name, verdict, date, approved artifact classes",
            "keeps the ADR pending until cleaner-handoff proof exists",
        )
    }


def audit_route_owner_manifest_boundary(*, route_owner_manifest: str) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    return {
        "route_owner_manifest_keeps_export_storage_owner_python_until_signoff": _has_all(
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


def audit_docs_index(
    *,
    completion_plan: str,
    export_proof_checklist: str,
    export_proof_harness: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    command = "audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py"
    pending_phrase = (
        "export rollback/discoverability handoff acceptance remains blocked by "
        "external sign-off and route-owner manifest flip"
    )
    same_artifact_phrase = (
        "same accepted export artifact is now Python-rollback discoverable via "
        "`.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`"
    )
    signoff_phrase = "external storage sign-off for export transfer remains pending"
    separation_phrase = "published rollback job stays prerequisite-only and distinct from the stop-writing artifact"
    non_claim_phrase = "not export rollback/discoverability handoff acceptance"
    verification_non_claim_phrase = (
        "does **not** prove export rollback/discoverability handoff acceptance"
    )

    completion = _normalize(completion_plan)
    checklist = _normalize(export_proof_checklist)
    harness = _normalize(export_proof_harness)
    readme = _normalize(backend_rust_readme)
    verification = _normalize(verification_evidence)

    return {
        "completion_plan_names_export_rollback_handoff_acceptance_as_missing_gate": _has_all(
            completion,
            command,
            pending_phrase,
            same_artifact_phrase,
            signoff_phrase,
        ),
        "export_checklist_defines_rollback_handoff_proof_shape": _has_all(
            checklist,
            command,
            pending_phrase,
            same_artifact_phrase,
            signoff_phrase,
        ),
        "export_harness_keeps_published_rollback_prerequisite_only": _has_all(
            harness,
            command,
            pending_phrase,
            separation_phrase,
        ),
        "readme_indexes_export_rollback_handoff_acceptance_audit_as_nonclaim": _has_all(
            readme,
            command,
            pending_phrase,
            non_claim_phrase,
        ),
        "verification_evidence_indexes_export_rollback_handoff_acceptance_audit_as_nonclaim": _has_all(
            verification,
            command,
            pending_phrase,
            verification_non_claim_phrase,
        ),
    }


def build_required_proof_shape() -> list[dict[str, str]]:
    return [
        {
            "id": "same_accepted_export_artifact_rollback_after_real_handoff",
            "status": "ready",
            "evidence": ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json proves the Python API can read/list/download the same accepted rust-only export artifact",
        },
        {
            "id": "external_storage_signoff_for_export_transfer",
            "status": "missing",
            "required_evidence": "external storage sign-off naming the export transfer boundary and any rollback preconditions",
        },
        {
            "id": "route_owner_manifest_export_storage_flip",
            "status": "missing",
            "required_evidence": "route-owner manifest can truthfully set export storage/artifact ownership to Rust after write, stop-writing, rollback, and sign-off evidence align",
        },
    ]


def build_summary(
    *,
    acceptance_gap_summary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
    published_full_rollback_summary: dict[str, Any],
    export_same_artifact_python_rollback_summary: dict[str, Any],
    completion_plan: str,
    export_proof_checklist: str,
    export_proof_harness: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
) -> dict[str, Any]:
    baseline_checks, export_baseline = audit_existing_export_baseline(
        acceptance_gap_summary=acceptance_gap_summary,
        export_stop_writing_summary=export_stop_writing_summary,
        published_full_rollback_summary=published_full_rollback_summary,
        export_same_artifact_python_rollback_summary=export_same_artifact_python_rollback_summary,
    )
    docs_index = audit_docs_index(
        completion_plan=completion_plan,
        export_proof_checklist=export_proof_checklist,
        export_proof_harness=export_proof_harness,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    external_signoff = audit_external_signoff_boundary(
        route_owner_approval_packet=route_owner_approval_packet,
    )
    manifest_boundary = audit_route_owner_manifest_boundary(
        route_owner_manifest=route_owner_manifest,
    )

    required_proof_shape = build_required_proof_shape()
    same_artifact_rollback_ready = (
        required_proof_shape[0]["id"]
        == "same_accepted_export_artifact_rollback_after_real_handoff"
        and required_proof_shape[0]["status"] == "ready"
    )
    remaining_proof_shape_truth_ready = same_artifact_rollback_ready and all(
        item["status"] == "missing" for item in required_proof_shape[1:]
    )
    export_rollback_handoff_acceptance_ready = False
    acceptance_shape_truth_ready = (
        all(baseline_checks.values())
        and all(docs_index.values())
        and all(external_signoff.values())
        and all(manifest_boundary.values())
        and remaining_proof_shape_truth_ready
        and not export_rollback_handoff_acceptance_ready
    )

    stop_line = {
        "existing_export_stop_writing_and_rollback_baseline_ready": all(
            baseline_checks.values()
        ),
        "same_accepted_export_artifact_rollback_ready": same_artifact_rollback_ready,
        "docs_index_ready": all(docs_index.values()),
        "external_signoff_boundary_ready": all(external_signoff.values()),
        "route_owner_manifest_boundary_ready": all(manifest_boundary.values()),
        "remaining_proof_shape_truth_ready": remaining_proof_shape_truth_ready,
        "phase_e_export_rollback_handoff_acceptance_ready": export_rollback_handoff_acceptance_ready,
        "export_rollback_handoff_acceptance_shape_ready": acceptance_shape_truth_ready,
    }

    return {
        "files": {
            "acceptance_gap_audit": display_path(ACCEPTANCE_GAP_AUDIT),
            "export_stop_writing_acceptance_audit": display_path(
                EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            "published_full_rollback_audit": display_path(PUBLISHED_FULL_ROLLBACK_AUDIT),
            "export_same_artifact_python_rollback_audit": display_path(
                EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
            ),
            "completion_plan": display_path(COMPLETION_PLAN),
            "export_proof_checklist": display_path(EXPORT_PROOF_CHECKLIST),
            "export_proof_harness": display_path(EXPORT_PROOF_HARNESS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
        },
        "export_baseline": export_baseline,
        "checks": {
            "existing_export_stop_writing_and_rollback_baseline": baseline_checks,
            "docs_index": docs_index,
            "external_signoff_boundary": external_signoff,
            "route_owner_manifest_boundary": manifest_boundary,
        },
        "required_proof_shape": required_proof_shape,
        "stop_line": stop_line,
        "phase_e_complete": False,
        "still_missing": [
            item["id"] for item in required_proof_shape if item["status"] == "missing"
        ]
        + [
            "Phase E-wide stop-writing acceptance beyond narrow export/backup artifact acceptances",
            "backup cleanup-coupled handoff acceptance",
            "restore/upload/media ownership handoff",
            "cleanup-handoff proof",
            "Phase E completion",
            "Python retirement",
        ],
        "non_claims": [
            "not export rollback/discoverability handoff acceptance",
            "not full Phase E storage/artifact handoff",
            "not backup cleanup-coupled handoff acceptance",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "not Python retirement",
        ],
        "conclusion": (
            "Phase E export rollback/discoverability handoff acceptance is still not "
            "closed. The same accepted rust-only export artifact is now directly "
            "discoverable through the Python API rollback target, while the older "
            "published rollback job remains prerequisite-only and distinct. The remaining "
            "gates are external storage sign-off for export transfer and a truthful "
            "route-owner manifest export storage flip."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Define and audit the still-missing Phase E export rollback/discoverability "
            "handoff acceptance proof shape without claiming it complete."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        acceptance_gap_summary=_read_json(ACCEPTANCE_GAP_AUDIT),
        export_stop_writing_summary=_read_json(EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT),
        published_full_rollback_summary=_read_json(PUBLISHED_FULL_ROLLBACK_AUDIT),
        export_same_artifact_python_rollback_summary=_read_json(
            EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        completion_plan=_read(COMPLETION_PLAN),
        export_proof_checklist=_read(EXPORT_PROOF_CHECKLIST),
        export_proof_harness=_read(EXPORT_PROOF_HARNESS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(
        "[phase-e-export-rollback-handoff-acceptance] wrote "
        f"{display_path(summary_path)}"
    )
    print(json.dumps(summary["stop_line"], indent=2))
    print(json.dumps(summary["required_proof_shape"], indent=2))
    print(summary["conclusion"])
    return (
        0
        if summary["stop_line"]["export_rollback_handoff_acceptance_shape_ready"]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
