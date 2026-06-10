#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NO_DUAL_CLOSEOUT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
)
DEFAULT_AFTER_EFFECTS_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-current-bound-proof-rows/summary.json"
)
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/restore-rollback-policy-current/summary.json"
)

REQUIRED_INPUT_NONCLAIMS = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore executor live handoff.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
]

CURRENT_NONCLAIMS = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore/import status closeout handoff.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _resolve_json_path(path: Path) -> Path:
    if path.is_dir():
        summary = path / "summary.json"
        if summary.exists():
            return summary
        candidates = sorted(path.glob("*.json"))
        if len(candidates) == 1:
            return candidates[0]
        raise FileNotFoundError(
            f"expected summary.json or exactly one JSON file in {path}; found {len(candidates)}"
        )
    return path


def _read_json(path: Path) -> dict[str, Any]:
    path = _resolve_json_path(path)
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = summary.get("stop_line")
    return stop_line if isinstance(stop_line, dict) else {}


def _gates(summary: dict[str, Any], key: str) -> dict[str, Any]:
    gates = summary.get(key)
    return gates if isinstance(gates, dict) else {}


def _has_material_evidence(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isalnum() for character in value
    )


def _nonclaims_preserved(summary: dict[str, Any], required: list[str]) -> bool:
    non_claims = summary.get("non_claims")
    if not isinstance(non_claims, list):
        return False
    joined = " ".join(value for value in non_claims if isinstance(value, str))
    return all(claim in joined for claim in required)


def _ready_ref(ready: bool, evidence_ref: str) -> dict[str, Any]:
    material_ready = bool(ready) and _has_material_evidence(evidence_ref)
    return {"ready": material_ready, "evidence_ref": evidence_ref if material_ready else ""}


def build_current_summary(
    *,
    restore_rollback_policy_truth_summary: dict[str, Any],
    restore_rollback_policy_truth_ref: str,
    no_dual_closeout_summary: dict[str, Any],
    no_dual_closeout_ref: str,
    restore_after_effects_summary: dict[str, Any] | None = None,
    restore_after_effects_ref: str = "",
) -> dict[str, Any]:
    policy_stop = _stop_line(restore_rollback_policy_truth_summary)
    policy_gates = _gates(
        restore_rollback_policy_truth_summary, "restore_rollback_policy_gates"
    )
    no_dual_stop = _stop_line(no_dual_closeout_summary)
    after_effects_gates = _gates(
        restore_after_effects_summary or {}, "restore_after_effects_gates"
    )

    policy_truth_ready = policy_stop.get("restore_rollback_policy_truth_ready") is True
    in_flight_plan_ready = (
        policy_truth_ready
        and policy_gates.get("restore_in_flight_rollback_policy_plan_ready") is True
    )
    after_effects_input_ready = (
        policy_stop.get("restore_after_effects_input_evidence_ready") is True
        and policy_gates.get("restore_after_effects_input_evidence_ready") is True
    )
    no_dual_ready = (
        no_dual_stop.get("queue_drain_no_dual_consumer_observation_ready") is True
        and no_dual_stop.get("restore_executor_live_handoff_ready") is True
        and no_dual_stop.get("same_effects_python_rollback_visibility_ready") is True
        and no_dual_stop.get(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        )
        is True
        and _nonclaims_preserved(no_dual_closeout_summary, REQUIRED_INPUT_NONCLAIMS)
        and _has_material_evidence(no_dual_closeout_ref)
    )
    refs_material = _has_material_evidence(
        restore_rollback_policy_truth_ref
    ) and _has_material_evidence(no_dual_closeout_ref)
    in_flight_policy_ready = in_flight_plan_ready and no_dual_ready and refs_material
    after_effects_ready = (
        no_dual_ready
        and _has_material_evidence(restore_after_effects_ref)
        and after_effects_gates.get("rollback_after_rust_restore_effects_ready") is True
    )
    dependency_ready = (
        policy_truth_ready
        and in_flight_plan_ready
        and after_effects_input_ready
        and no_dual_ready
    )
    nonclaims_preserved = all(claim in " ".join(CURRENT_NONCLAIMS) for claim in [
        "It does not prove restore/import status closeout handoff.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    ])
    current_ready = (
        in_flight_policy_ready
        and after_effects_ready
        and no_dual_ready
        and dependency_ready
        and nonclaims_preserved
    )

    current = {
        "restore_rollback_policy_current_ready": current_ready,
        "restore_in_flight_rollback_policy_ready": in_flight_policy_ready,
        "rollback_after_rust_restore_effects_ready": after_effects_ready,
        "restore_executor_live_handoff_ready": no_dual_ready,
        "queue_drain_no_dual_consumer_observation_ready": no_dual_ready,
        "restore_rollback_policy_dependency_chain_ready": dependency_ready,
        "restore_rollback_policy_nonclaims_preserved": nonclaims_preserved,
    }

    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_rollback_policy_current_summary",
        "restore_in_flight_rollback_policy": _ready_ref(
            in_flight_policy_ready,
            (
                f"{restore_rollback_policy_truth_ref}"
                "#restore_rollback_policy_gates.restore_in_flight_rollback_policy_plan_ready;"
                f"{no_dual_closeout_ref}"
                "#stop_line.no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
            ),
        ),
        "rollback_after_rust_restore_effects": _ready_ref(
            after_effects_ready,
            f"{restore_after_effects_ref}#restore_after_effects_gates.rollback_after_rust_restore_effects_ready",
        ),
        "restore_executor_live_handoff": _ready_ref(
            no_dual_ready,
            f"{no_dual_closeout_ref}#stop_line.restore_executor_live_handoff_ready",
        ),
        "queue_drain_no_dual_consumer_observation": _ready_ref(
            no_dual_ready,
            f"{no_dual_closeout_ref}#stop_line.queue_drain_no_dual_consumer_observation_ready",
        ),
        "stop_line": {
            "restore_rollback_policy_truth_ready": policy_truth_ready,
            "restore_in_flight_rollback_policy_plan_ready": in_flight_plan_ready,
            "restore_after_effects_input_evidence_ready": after_effects_input_ready,
            "restore_no_dual_consumer_current_ready": no_dual_ready,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": no_dual_ready,
            "rollback_after_rust_restore_effects_ready": after_effects_ready,
            "restore_rollback_policy_current_ready": current_ready,
        },
        "restore_rollback_policy_current": current,
        "non_claims": CURRENT_NONCLAIMS,
        "source_refs": {
            "restore_rollback_policy_truth": restore_rollback_policy_truth_ref,
            "no_dual_closeout_after_rollback": no_dual_closeout_ref,
            "restore_after_effects": restore_after_effects_ref,
        },
        "conclusion": (
            "Restore rollback policy current summary binds the current no-dual/"
            "duplicate-closeout observation to the in-flight rollback policy and "
            "restore executor/queue-drain refs. Rollback-after-Rust-effects and "
            "overall restore rollback policy current readiness remain false until "
            "the restore after-effects acceptance gate is current-ready."
            if not current_ready
            else (
                "Restore rollback policy current summary has current evidence for "
                "in-flight rollback policy, no-dual/duplicate-closeout observation, "
                "and rollback-after-Rust-effects; downstream runtime/storage/Python "
                "retirement claims still remain out of scope."
            )
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize .omx/artifacts/restore-rollback-policy-current/summary.json "
            "from a fresh rollback-policy truth audit and current no-dual/after-effects "
            "summaries without claiming restore runtime, storage, broad /api, or Python "
            "retirement handoff."
        )
    )
    parser.add_argument("--restore-rollback-policy-truth-summary", type=Path, required=True)
    parser.add_argument(
        "--no-dual-closeout-summary",
        type=Path,
        default=DEFAULT_NO_DUAL_CLOSEOUT_SUMMARY,
    )
    parser.add_argument(
        "--restore-after-effects-summary",
        type=Path,
        default=DEFAULT_AFTER_EFFECTS_SUMMARY,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    policy_path = _resolve_json_path(args.restore_rollback_policy_truth_summary)
    no_dual_path = _resolve_json_path(args.no_dual_closeout_summary)
    after_effects_path = _resolve_json_path(args.restore_after_effects_summary)
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_current_summary(
        restore_rollback_policy_truth_summary=_read_json(policy_path),
        restore_rollback_policy_truth_ref=_display(policy_path),
        no_dual_closeout_summary=_read_json(no_dual_path),
        no_dual_closeout_ref=_display(no_dual_path),
        restore_after_effects_summary=_read_json(after_effects_path),
        restore_after_effects_ref=_display(after_effects_path),
    )
    _write_json(output, summary)
    print(f"[restore-rollback-policy-current-summary] wrote {_display(output)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
