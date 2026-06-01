#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
RESTORE_WORKER_REPO_TARGET_RUNNER = (
    REPO_ROOT / "scripts/run_backend_rust_restore_worker_repo_target_probe.py"
)
RESTORE_ROLLBACK_POLICY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
)
RESTORE_STAGE_SWAP_PARITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
)
RESTORE_CLOSEOUT_PARITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-restore-after-effects-rollback-acceptance-{now_utc_compact()}"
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


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_restore_handoff_evaluator(restore_handoff_evidence_rs: str) -> dict[str, bool]:
    source = _normalize(restore_handoff_evidence_rs)
    return {
        "restore_handoff_evaluator_requires_after_effects_and_upload_owner_evidence": _has_all(
            source,
            "uploads_extraction_owner_transfer_evidence",
            "rollback_after_rust_restore_effects_evidence",
            "external_storage_signoff_evidence",
            "route_owner_manifest_storage_flip_evidence",
            "uploads extraction owner transfer evidence is missing",
            "rollback after Rust restore effects evidence is missing",
            "external storage sign-off verdict is missing",
            "route-owner manifest storage flip evidence is missing",
        ),
        "restore_handoff_stop_line_keeps_restore_artifact_below_owner_transfer": _has_all(
            source,
            "Restore handoff evidence is Phase 3 decision evidence only",
            "does not stop Python workers",
            "does not stop Python workers, drain queues, run restore/import, mutate uploads",
            "complete storage/artifact handoff, broaden /api, or retire Python",
        ),
    }


def audit_prerequisite_proof_surfaces(
    *,
    restore_worker_repo_target_runner: str,
    restore_rollback_policy_audit: str,
    restore_stage_swap_parity_audit: str,
    restore_closeout_parity_audit: str,
) -> dict[str, bool]:
    runner = _normalize(restore_worker_repo_target_runner)
    rollback = _normalize(restore_rollback_policy_audit)
    stage_swap = _normalize(restore_stage_swap_parity_audit)
    closeout = _normalize(restore_closeout_parity_audit)
    return {
        "repo_target_runner_can_close_official_restore_worker_image_proof_only": _has_all(
            runner,
            "official_restore_worker_image_proof_ready",
            "repo_target_build_ready",
            "repo_target_live_probe_ready",
            "restore_runtime_handoff_ready",
            '"It does not execute restore/import work."',
            '"It does not prove rollback after Rust restore effects."',
        ),
        "rollback_policy_audit_preserves_effect_inputs_for_future_drill": _has_all(
            rollback,
            "restore_after_effects_input_evidence_ready",
            "rollback_after_rust_restore_effects_ready",
            "restore_execute_response_carries_upload_effect_inputs_for_later_rollback",
            "the restore execute response and closeout path preserve upload-stage effect",
            "live rollback-after-Rust-effects evidence",
        ),
        "stage_swap_audit_keeps_upload_transfer_false_until_live_handoff": _has_all(
            stage_swap,
            "stage_and_swap_parity_plan_ready",
            "stage_and_swap_parity_ready",
            "uploads_extraction_owner_transfer_ready",
            "live uploads extraction owner transfer",
        ),
        "closeout_audit_keeps_status_closeout_false_until_live_handoff": _has_all(
            closeout,
            "restore_status_closeout_parity_plan_ready",
            "restore_status_closeout_parity_ready",
            "not live restore/import status closeout handoff",
        ),
    }


def required_proof_shape() -> list[dict[str, str]]:
    return [
        {
            "id": "official_restore_worker_image_proof",
            "status": "missing",
            "evidence": "run_backend_rust_restore_worker_repo_target_probe.py must pass build, stack selection, compose start, and live restore-worker probe with official_restore_worker_image_proof_ready=true",
        },
        {
            "id": "rust_restore_execution_effects_packet",
            "status": "missing",
            "evidence": "same live Rust restore execution must record user_id, job_id, archive filename, staged_upload_files, replaced_existing_uploads, queued rebuild jobs, and closeout result/error payload",
        },
        {
            "id": "same_effects_python_rollback_visibility",
            "status": "missing",
            "evidence": "after route-specific rollback to Python, the same Rust-affected restore artifacts/uploads must remain visible without fallback re-extraction or orphaned upload paths",
        },
        {
            "id": "no_dual_consumer_or_duplicate_closeout_after_rollback",
            "status": "missing",
            "evidence": "queue drain/no-dual-consumer observation must stay true through rollback, and AsyncJob closeout must not be duplicated by Python and Rust",
        },
        {
            "id": "external_storage_signoff_for_restore_transfer",
            "status": "missing",
            "evidence": "storage approver must sign off restore/upload extraction transfer scope after the live rollback-after-effects drill",
        },
        {
            "id": "route_owner_manifest_restore_storage_flip",
            "status": "missing",
            "evidence": "route-owner manifest must flip restore storage/artifact owner from Python to Rust only after the evidence above is accepted",
        },
    ]


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore after-effects rollback acceptance proof shape")
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py "
        "--artifacts-dir .omx/artifacts/restore-after-effects-rollback-acceptance-shape"
    )
    return {
        "readme_indexes_restore_after_effects_acceptance_shape_without_claim": _has_all(
            readme_section,
            "audit_backend_rust_restore_after_effects_rollback_acceptance.py",
            "restore after-effects rollback acceptance proof shape",
            "official_restore_worker_image_proof",
            "rust_restore_execution_effects_packet",
            "same_effects_python_rollback_visibility",
            "rollback_after_rust_restore_effects_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "not restore runtime handoff",
            "not storage/artifact ownership handoff",
        ),
        "verification_indexes_restore_after_effects_command_and_missing_items": _has_all(
            evidence_section,
            command,
            "restore_after_effects_rollback_acceptance_shape_ready=true",
            "rollback_after_rust_restore_effects_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "official_restore_worker_image_proof",
            "same_effects_python_rollback_visibility",
            "external_storage_signoff_for_restore_transfer",
            "does **not** prove rollback after Rust restore effects",
            "does **not** prove uploads extraction owner transfer",
            "does **not** prove storage/artifact ownership handoff",
        ),
    }


def build_summary(
    *,
    restore_handoff_evidence_rs: str,
    restore_worker_repo_target_runner: str,
    restore_rollback_policy_audit: str,
    restore_stage_swap_parity_audit: str,
    restore_closeout_parity_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    evaluator = audit_restore_handoff_evaluator(restore_handoff_evidence_rs)
    prerequisites = audit_prerequisite_proof_surfaces(
        restore_worker_repo_target_runner=restore_worker_repo_target_runner,
        restore_rollback_policy_audit=restore_rollback_policy_audit,
        restore_stage_swap_parity_audit=restore_stage_swap_parity_audit,
        restore_closeout_parity_audit=restore_closeout_parity_audit,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    proof_shape = required_proof_shape()
    all_items_missing = all(item["status"] == "missing" for item in proof_shape)

    stop_line = {
        "restore_handoff_evaluator_requires_after_effects_acceptance": all(
            evaluator.values()
        ),
        "restore_prerequisite_proof_surfaces_ready": all(prerequisites.values()),
        "restore_after_effects_required_proof_shape_ready": all_items_missing,
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_after_effects_rollback_acceptance_shape_ready"] = all(
        stop_line.values()
    )

    return {
        "files": {
            "restore_handoff_evidence": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "restore_worker_repo_target_runner": display_path(
                RESTORE_WORKER_REPO_TARGET_RUNNER
            ),
            "restore_rollback_policy_audit": display_path(RESTORE_ROLLBACK_POLICY_AUDIT),
            "restore_stage_swap_parity_audit": display_path(
                RESTORE_STAGE_SWAP_PARITY_AUDIT
            ),
            "restore_closeout_parity_audit": display_path(RESTORE_CLOSEOUT_PARITY_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "restore_handoff_evaluator": evaluator,
            "prerequisite_proof_surfaces": prerequisites,
            "docs": docs,
        },
        "required_proof_shape": proof_shape,
        "stop_line": stop_line,
        "restore_after_effects_gates": {
            "restore_after_effects_rollback_acceptance_shape_ready": stop_line[
                "restore_after_effects_rollback_acceptance_shape_ready"
            ],
            "rollback_after_rust_restore_effects_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "This audit defines the accepted restore after-effects proof shape only.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "Restore after-effects rollback acceptance shape is explicit: future owner "
            "transfer must combine official restore-worker image proof, same live Rust "
            "restore effects, Python rollback visibility for those same effects, no "
            "dual-consumer/duplicate-closeout observation, external storage sign-off, "
            "and route-owner manifest storage flip. Current repo truth defines this "
            "proof shape only; rollback-after-effects, uploads extraction owner transfer, "
            "storage/artifact handoff, and Python retirement remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the restore after-effects rollback acceptance proof shape without "
            "claiming live rollback, upload extraction owner transfer, or storage handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        restore_worker_repo_target_runner=_read(RESTORE_WORKER_REPO_TARGET_RUNNER),
        restore_rollback_policy_audit=_read(RESTORE_ROLLBACK_POLICY_AUDIT),
        restore_stage_swap_parity_audit=_read(RESTORE_STAGE_SWAP_PARITY_AUDIT),
        restore_closeout_parity_audit=_read(RESTORE_CLOSEOUT_PARITY_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-after-effects-rollback-acceptance] wrote {display_path(summary_path)}")
    print(json.dumps(summary["restore_after_effects_gates"], indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["restore_after_effects_rollback_acceptance_shape_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
