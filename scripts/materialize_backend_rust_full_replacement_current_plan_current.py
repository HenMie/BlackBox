#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/full-replacement-current-plan-current/summary.json"
CURRENT_PLAN_TRUTH = (
    REPO_ROOT / ".omx/artifacts/full-replacement-current-plan-after-phase-d-current/summary.json"
)
PUBLIC_ROUTE_FAMILY_MATRIX = (
    REPO_ROOT
    / ".omx/artifacts/public-route-family-matrix-current/public-route-family-matrix-truth-summary.json"
)
ROUTE_OWNER_SCHEMA = (
    REPO_ROOT
    / ".omx/artifacts/route-owner-manifest-schema-current-binding/route-owner-manifest-schema-truth-summary.json"
)
STORAGE_ARTIFACT_BLOCKER = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-after-phase-d-current-rerun/summary.json"
)
BROAD_API_READINESS = (
    REPO_ROOT
    / ".omx/artifacts/broad-api-readiness-after-broad-public-blocker-fields-v4/broad-api-readiness-gate-truth-summary.json"
)
PHASE5_COMPLETION = (
    REPO_ROOT / ".omx/artifacts/phase5-readiness-after-phase-d-current-rerun/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "not broad public `/api` cutover",
    "not storage/artifact ownership handoff",
    "not runtime/scheduler handoff",
    "not route-family migration completion",
    "not Phase 5 decommission",
    "not Python retirement",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _ready_ref(ready: bool, evidence_ref: str) -> dict[str, Any]:
    return {"ready": bool(ready), "evidence_ref": evidence_ref if ready else ""}


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    return _dict(summary.get("stop_line"))


def _current_plan_truth_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    partial = _dict(summary.get("full_replacement_current_plan_partial_progress"))
    storage = _dict(summary.get("storage_artifact_partial_progress"))
    broad = _dict(summary.get("broad_api_readiness_current_partial_progress"))
    return {
        "full_replacement_current_plan_truth_ready": stop_line.get(
            "full_replacement_current_plan_truth_ready"
        )
        is True,
        "bounded_partial_progress_ready": partial.get(
            "full_replacement_current_plan_partial_progress_ready"
        )
        is True,
        "safe_lane_still_bounded_prep": partial.get(
            "safe_current_lane_still_bounded_prep"
        )
        is True,
        "remaining_flow_still_approval_first": partial.get(
            "remaining_flow_plan_still_approval_first_only"
        )
        is True,
        "storage_partial_progress_still_blocked": storage.get(
            "storage_artifact_handoff_still_blocked"
        )
        is True,
        "broad_api_partial_progress_still_blocked": broad.get(
            "broad_public_api_cutover_still_blocked"
        )
        is True
        and broad.get("phase_f_broad_cutover_still_blocked") is True
        and broad.get("leader_only_f3_cutover_still_blocked") is True,
    }


def _public_route_family_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    row_summary = _dict(summary.get("row_summary"))
    return {
        "public_route_family_matrix_truth_ready": stop_line.get(
            "public_route_family_matrix_truth_ready"
        )
        is True,
        "route_family_cutover_rows_still_empty_or_absent": row_summary.get(
            "cutover_ready_true_rows", []
        )
        == [],
    }


def _route_owner_schema_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    return {
        "route_owner_manifest_schema_truth_ready": stop_line.get(
            "route_owner_manifest_schema_truth_ready"
        )
        is True,
    }


def _storage_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    storage_current = _dict(summary.get("storage_artifact_handoff_current"))
    storage_partial = _dict(summary.get("restore_artifact_partial_prerequisites_current"))
    return {
        "storage_artifact_blocker_truth_ready": stop_line.get(
            "storage_artifact_blocker_truth_ready"
        )
        is True,
        "storage_artifact_handoff_still_blocked": storage_current.get(
            "storage_artifact_handoff_current_ready"
        )
        is False,
        "restore_artifact_partial_prerequisites_ready": storage_partial.get(
            "restore_artifact_partial_prerequisites_ready"
        )
        is True,
    }


def _broad_api_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    current = _dict(summary.get("broad_api_cutover_current"))
    progress = _dict(summary.get("broad_public_api_blocker_current_partial_progress"))
    return {
        "broad_api_readiness_gate_truth_ready": stop_line.get(
            "broad_api_readiness_gate_truth_ready"
        )
        is True,
        "broad_api_cutover_ready_false": stop_line.get("broad_api_cutover_ready")
        is False,
        "route_family_owner_transfer_ready_false": stop_line.get(
            "route_family_owner_transfer_ready"
        )
        is False,
        "python_retirement_ready_false": stop_line.get("python_retirement_ready")
        is False,
        "broad_api_cutover_current_not_ready": current.get(
            "broad_api_cutover_current_ready"
        )
        is False,
        "partial_progress_keeps_f3_blocked": progress.get(
            "phase_f_broad_cutover_still_blocked"
        )
        is True
        and progress.get("leader_only_f3_cutover_still_blocked") is True,
    }


def _phase5_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    readiness = _dict(summary.get("readiness"))
    storage_partial = _dict(summary.get("storage_artifact_partial_progress"))
    return {
        "phase5_completion_truth_ready": stop_line.get(
            "phase5_completion_truth_ready"
        )
        is True,
        "broad_public_api_cutover_still_false": readiness.get(
            "broad_public_api_cutover_ready"
        )
        is False,
        "runtime_scheduler_handoff_still_false": readiness.get(
            "runtime_scheduler_handoff_ready"
        )
        is False,
        "storage_artifact_handoff_still_false": readiness.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "python_retirement_still_false": readiness.get("python_retirement_ready")
        is False,
        "restore_storage_partial_progress_ready": storage_partial.get(
            "restore_artifact_partial_prerequisites_ready"
        )
        is True,
    }


def build_summary(
    *,
    current_plan_truth: dict[str, Any],
    public_route_family_matrix: dict[str, Any],
    route_owner_schema: dict[str, Any],
    storage_artifact_blocker: dict[str, Any],
    broad_api_readiness: dict[str, Any],
    phase5_completion: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    current_plan_checks = _current_plan_truth_checks(current_plan_truth)
    route_family_checks = _public_route_family_checks(public_route_family_matrix)
    route_owner_checks = _route_owner_schema_checks(route_owner_schema)
    storage_checks = _storage_checks(storage_artifact_blocker)
    broad_api_checks = _broad_api_checks(broad_api_readiness)
    phase5_checks = _phase5_checks(phase5_completion)

    phase0_ready = all(current_plan_checks.values()) and all(route_owner_checks.values())
    prep_ready = all(storage_checks.values()) and all(route_family_checks.values())
    broad_api_stop_ready = all(broad_api_checks.values())
    python_retirement_stop_ready = all(phase5_checks.values())

    stop_line = {
        "full_replacement_current_plan_truth_ready": all(current_plan_checks.values()),
        "public_route_family_matrix_truth_ready": route_family_checks[
            "public_route_family_matrix_truth_ready"
        ],
        "route_owner_manifest_schema_truth_ready": route_owner_checks[
            "route_owner_manifest_schema_truth_ready"
        ],
        "storage_artifact_blocker_truth_ready": storage_checks[
            "storage_artifact_blocker_truth_ready"
        ],
        "phase5_completion_truth_ready": phase5_checks[
            "phase5_completion_truth_ready"
        ],
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }

    return {
        "generated_at": _now_utc(),
        "summary_kind": "full_replacement_current_plan_current",
        "scope": "Full replacement current evidence summary; bounded prep only, no cutover authorization",
        "source_refs": source_refs,
        "phase0_truth_freeze_evidence": _ready_ref(
            phase0_ready,
            f"{source_refs['current_plan_truth']}#stop_line.full_replacement_current_plan_truth_ready;"
            f"{source_refs['route_owner_schema']}#stop_line.route_owner_manifest_schema_truth_ready",
        ),
        "runtime_storage_route_prep_evidence": _ready_ref(
            prep_ready,
            f"{source_refs['storage_artifact_blocker']}#restore_artifact_partial_prerequisites_current;"
            f"{source_refs['public_route_family_matrix']}#stop_line.public_route_family_matrix_truth_ready",
        ),
        "broad_api_stop_line_evidence": _ready_ref(
            broad_api_stop_ready,
            f"{source_refs['broad_api_readiness']}#stop_line.broad_api_cutover_ready=false",
        ),
        "python_retirement_stop_line_evidence": _ready_ref(
            python_retirement_stop_ready,
            f"{source_refs['phase5_completion']}#readiness.python_retirement_ready=false",
        ),
        "checks": {
            "current_plan_truth": current_plan_checks,
            "public_route_family_matrix": route_family_checks,
            "route_owner_schema": route_owner_checks,
            "storage_artifact_blocker": storage_checks,
            "broad_api_readiness": broad_api_checks,
            "phase5_completion": phase5_checks,
        },
        "stop_line": stop_line,
        "non_claims": REQUIRED_NON_CLAIMS,
        "conclusion": (
            "Full replacement current-plan evidence is bound for bounded prep only: "
            "Phase 0 truth freeze, runtime/storage/route-family prep context, broad API stop-line, "
            "and Python-retirement stop-line are ready as evidence, while broad /api cutover, "
            "storage/artifact handoff, runtime/scheduler handoff, route-family migration completion, "
            "Phase 5 decommission, and Python retirement remain non-claims."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the full replacement current-plan current summary from existing "
            "truth/partial-progress artifacts without authorizing broad /api cutover."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--current-plan-truth", type=Path, default=CURRENT_PLAN_TRUTH)
    parser.add_argument("--public-route-family-matrix", type=Path, default=PUBLIC_ROUTE_FAMILY_MATRIX)
    parser.add_argument("--route-owner-schema", type=Path, default=ROUTE_OWNER_SCHEMA)
    parser.add_argument("--storage-artifact-blocker", type=Path, default=STORAGE_ARTIFACT_BLOCKER)
    parser.add_argument("--broad-api-readiness", type=Path, default=BROAD_API_READINESS)
    parser.add_argument("--phase5-completion", type=Path, default=PHASE5_COMPLETION)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    paths = {
        "current_plan_truth": args.current_plan_truth,
        "public_route_family_matrix": args.public_route_family_matrix,
        "route_owner_schema": args.route_owner_schema,
        "storage_artifact_blocker": args.storage_artifact_blocker,
        "broad_api_readiness": args.broad_api_readiness,
        "phase5_completion": args.phase5_completion,
    }
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    payload = build_summary(
        current_plan_truth=_read_json(args.current_plan_truth),
        public_route_family_matrix=_read_json(args.public_route_family_matrix),
        route_owner_schema=_read_json(args.route_owner_schema),
        storage_artifact_blocker=_read_json(args.storage_artifact_blocker),
        broad_api_readiness=_read_json(args.broad_api_readiness),
        phase5_completion=_read_json(args.phase5_completion),
        source_refs={name: _display(path) for name, path in paths.items()},
    )
    _write_json(output, payload)
    phase0_ready = payload["phase0_truth_freeze_evidence"]["ready"]
    prep_ready = payload["runtime_storage_route_prep_evidence"]["ready"]
    broad_api_stop_ready = payload["broad_api_stop_line_evidence"]["ready"]
    python_stop_ready = payload["python_retirement_stop_line_evidence"]["ready"]
    current_ready = all(
        [phase0_ready, prep_ready, broad_api_stop_ready, python_stop_ready]
    )
    print(f"[full-replacement-current-plan-current] wrote {_display(output)}")
    print(
        json.dumps(
            {
                "phase0_truth_freeze_evidence_ready": phase0_ready,
                "runtime_storage_route_prep_evidence_ready": prep_ready,
                "broad_api_stop_line_evidence_ready": broad_api_stop_ready,
                "python_retirement_stop_line_evidence_ready": python_stop_ready,
                "full_replacement_plan_current_evidence_ready": current_ready,
            },
            indent=2,
        )
    )
    return 0 if current_ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
