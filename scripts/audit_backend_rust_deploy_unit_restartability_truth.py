#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPLOY_UNIT_RESTART_DRILL = (
    REPO_ROOT / "docs/backend-rust/deploy-unit-restart-drill-20260331.md"
)
DEPLOY_UNIT_INVENTORY = REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
DEPLOY_SPLIT_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
DEPLOY_UNIT_RESTARTABILITY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/deploy-unit-restartability-current/summary.json"
)
EXPECTED_RUNTIME_SERVICES = [
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
    "blackbox-frontend",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-rust-export-worker",
    "blackbox-rust-backup-worker",
    "blackbox-rust-restore-worker",
    "blackbox-gateway",
]
RECORDED_PRE_ARTIFACT_DRILL_RUNTIME_SERVICES = [
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
    "blackbox-frontend",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-gateway",
]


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
        / f"backend-rust-deploy-unit-restartability-truth-{now_utc_compact()}"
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def audit_restart_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    result_rows = _table_rows(content, "## Result summary")
    row_map = {row["Target service"].strip("`"): row for row in result_rows}
    return {
        "keeps_restartability_scope_narrow": _has_all(
            normalized,
            "Status: recorded live deploy-split restart drill",
            "Scope: deploy-unit restartability evidence only; **not** a broad route-owner, storage/artifact, or Phase 5 approval",
            "This drill does **not** prove:",
            "broad public `/api` cutover",
            "storage/artifact ownership transfer",
            "Python retirement",
            "rollback across two different published image tags",
            "Gate B.5 now has repo-backed live evidence for **service-scoped runtime-unit restartability** across the current split topology.",
            "image-tag rollback across two distinct published versions is still unproven",
        ),
        "records_recorded_pre_artifact_runtime_units_as_independent_restarts": all(
            row_map.get(service, {}).get("Changed runtime container ids")
            == f"`{service}` only"
            and row_map.get(service, {}).get("Dependency container ids changed?")
            == "no"
            for service in RECORDED_PRE_ARTIFACT_DRILL_RUNTIME_SERVICES
        ),
        "keeps_local_distinct_image_boundary_truthful": _has_all(
            normalized,
            "recorded local distinct-image rollback proof",
            "this is **real local distinct-image rollback evidence**",
            "it is **not yet** proof across two already-published release tags",
            "this audit is **not** a published-tag rollback drill",
            "it does **not** upgrade the repo to broad public `/api` cutover, storage ownership transfer, or Python retirement",
        ),
    }


def audit_inventory(content: str) -> dict[str, bool]:
    backend_surface = _normalize(_section(content, "### Backend ownership surface"))
    restart_section = _section(content, "## Live restart drill evidence")
    normalized_restart_section = _normalize(restart_section)
    return {
        "indexes_restartability_as_service_scoped_only": _has_all(
            normalized_restart_section,
            "service-scoped runtime-unit restartability",
            "`blackbox-rust-memory-rebuild-worker` can be restarted independently",
            "stop line: this specific drill predates `blackbox-rust-export-worker` and",
            "`blackbox-rust-backup-worker`; a newer published-tag restart drill now covers those artifact-worker services via `v0.2.12` / `v0.2.13`",
            "dependency services `postgres` and `redis` kept the same container ids across every runtime-only restart step",
        ),
        "retains_broker_lifecycle_retirement_line": _has_all(
            backend_surface,
            "the API runtime no longer owns broker startup and shutdown lifecycle",
        ),
        "keeps_inventory_nonclaims_explicit": _has_all(
            normalized_restart_section,
            "What it does **not** prove:",
            "broad public `/api` route-owner cutover",
            "storage/artifact ownership transfer",
            "Python retirement",
            "image-tag rollback from one published version to another published version",
        ),
    }


def audit_deploy_split_review(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_restartability_and_local_image_followup": _has_all(
            normalized,
            "service-scoped `docker compose ... up -d --no-deps --force-recreate <service>` works for every pre-artifact-worker runtime unit",
            "executed local distinct-image",
            "image_tag_rollback_proof",
            "published-release-image-audit-20260401.md",
        ),
        "keeps_review_stop_line_truthful": _has_all(
            normalized,
            "still falls short of a published-tag rollback rehearsal across two distinct released versions",
            "still not broad public route families",
            "It is still not ready for broad Rust production-write ownership.",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    broader_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Broader expansion beyond the reviewed narrow lanes is still unapproved"
    )
    return {
        "keeps_restartability_below_phase5_blockers": _has_all(
            broader_row["Current ownership truth"],
            "Recorded drills now cover both service-scoped runtime-unit restarts",
            "broad public `/api` ingress is Rust-default current truth",
            "truthful published baseline / rollback pair via `v0.2.12` / `v0.2.13`",
            "recorded published-tag restart drill for `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`",
            "still does not prove shipped-path write ownership, Python stop-writing, or real-handoff rollback discoverability",
        )
        and _has_all(
            broader_row["Why Phase 5 is still blocked"],
            "still not route-owner approval, storage/artifact handoff, or Python shutdown proof",
            "storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open",
        ),
        "keeps_restartability_below_storage_artifact_blocker_truth": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_restartability_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_deploy_unit_restartability_truth.py`",
            "`deploy-unit-restart-drill-20260331.md`",
            "`deploy-unit-inventory.md`",
            "`deploy-split-review.md`",
            "service-scoped restartability beneath the executable storage/artifact blocker decomposition",
            "`blackbox-rust-backup-worker` runtime target/service/release path",
        ),
        "keeps_restartability_nonclaims_explicit": _has_all(
            normalized,
            "The deploy-unit restartability truth audit is **not** a published-tag rollback rehearsal",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Deploy-unit restartability truth audit")
    normalized = _normalize(section)
    return {
        "indexes_restartability_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_deploy_unit_restartability_truth.py --artifacts-dir .omx/artifacts/deploy-unit-restartability-truth-audit",
            "deploy-unit-restart-drill-20260331.md",
            "deploy-unit-inventory.md",
            "deploy-split-review.md",
            "service-scoped runtime-unit restartability",
            "blackbox-rust-backup-worker",
            "local distinct-image",
            "executable storage/artifact blocker decomposition",
        ),
        "keeps_restartability_stop_line_truthful": _has_all(
            section,
            "does **not** prove a published-tag rollback rehearsal",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership transfer",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def deploy_unit_restartability_current_gates(
    restartability_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restartability_summary:
        return {
            "deploy_unit_restartability_current_ready": False,
            "service_restart_evidence_ready": False,
            "artifact_worker_restart_evidence_ready": False,
            "local_distinct_image_evidence_ready": False,
            "restartability_dependency_chain_ready": False,
            "restartability_nonclaims_preserved": False,
        }

    service_restart_ready = _evidence_ref_ready(
        restartability_summary.get("service_restart_evidence")
    )
    artifact_worker_ready = _evidence_ref_ready(
        restartability_summary.get("artifact_worker_restart_evidence")
    )
    local_image_ready = _evidence_ref_ready(
        restartability_summary.get("local_distinct_image_evidence")
    )

    stop_line = restartability_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("deploy_unit_restartability_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_public_api_cutover_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(restartability_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not published-tag rollback rehearsal" in non_claims
        and "not broad public `/api` cutover" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        service_restart_ready
        and artifact_worker_ready
        and local_image_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "deploy_unit_restartability_current_ready": current_ready,
        "service_restart_evidence_ready": service_restart_ready,
        "artifact_worker_restart_evidence_ready": artifact_worker_ready,
        "local_distinct_image_evidence_ready": local_image_ready,
        "restartability_dependency_chain_ready": dependency_ready,
        "restartability_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    deploy_unit_restart_drill: str,
    deploy_unit_inventory: str,
    deploy_split_review: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restartability_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    restart_drill = audit_restart_drill(deploy_unit_restart_drill)
    inventory = audit_inventory(deploy_unit_inventory)
    review = audit_deploy_split_review(deploy_split_review)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    restartability_current = deploy_unit_restartability_current_gates(
        restartability_summary
    )

    stop_line = {
        "deploy_unit_restart_drill_ready": all(restart_drill.values()),
        "deploy_unit_inventory_ready": all(inventory.values()),
        "deploy_split_review_ready": all(review.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["deploy_unit_restartability_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "deploy_unit_restartability_truth_ready" and not ok
    ]
    if stop_line["deploy_unit_restartability_truth_ready"]:
        conclusion = (
            "Deploy-unit restartability truth is now explicit and executable across the recorded drill, "
            "deploy-unit inventory, deploy review, Phase 5 blocker matrix, README index, and verification map. "
            "The repo keeps this evidence scoped to service-scoped restartability and local distinct-image auth-lane "
            "follow-up only while the Phase 5 blocker matrix still points back to executable storage/artifact blocker "
            "decomposition rather than implied handoff readiness; published-tag rollback rehearsal, broad public "
            "cutover, storage/artifact handoff, Phase 5 decommission, and Python retirement remain outside the "
            "current scope."
        )
    else:
        conclusion = (
            "Deploy-unit restartability truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "deploy_unit_restart_drill": display_path(DEPLOY_UNIT_RESTART_DRILL),
            "deploy_unit_inventory": display_path(DEPLOY_UNIT_INVENTORY),
            "deploy_split_review": display_path(DEPLOY_SPLIT_REVIEW),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "deploy_unit_restartability_current_summary": display_path(
                DEPLOY_UNIT_RESTARTABILITY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "deploy_unit_restart_drill": restart_drill,
            "deploy_unit_inventory": inventory,
            "deploy_split_review": review,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "deploy_unit_restartability_current": restartability_current,
        },
        "deploy_unit_restartability_current": restartability_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether deploy-unit restartability evidence stays explicit and non-overclaiming "
            "across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        deploy_unit_restart_drill=_read(DEPLOY_UNIT_RESTART_DRILL),
        deploy_unit_inventory=_read(DEPLOY_UNIT_INVENTORY),
        deploy_split_review=_read(DEPLOY_SPLIT_REVIEW),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restartability_summary=_read_json_if_exists(
            DEPLOY_UNIT_RESTARTABILITY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[deploy-unit-restartability-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["deploy_unit_restartability_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
