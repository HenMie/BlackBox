#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend_rust_storage_handoff_authorization import REQUIRED_AUTHORIZATION_GATES

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
)
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT
    / ".omx/artifacts/storage-handoff-human-authorization-current-materialized"
)
DEFAULT_GOALS = REPO_ROOT / ".omx/ultragoal/goals.json"
DEFAULT_LEDGER = REPO_ROOT / ".omx/ultragoal/ledger.jsonl"

REQUIRED_AUTHORIZATION_PHRASES = (
    "User explicitly authorized continuing the storage handoff / Python retirement closeout",
    "let Python fully退场",
    "no sample verdict or fabricated signoff",
)

REQUIRED_NON_CLAIMS = (
    "It does not authorize rollback-profile Python deletion.",
    "It does not authorize Alembic/migration-history deletion.",
    "It does not use a sample verdict.",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _ledger_events(path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            continue
        payload["_line"] = line_no
        events.append(payload)
    return events


def _find_authorization_event(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    for event in reversed(events):
        evidence = event.get("evidence")
        after = event.get("after")
        after_evidence = after.get("evidence") if isinstance(after, dict) else None
        searchable = " ".join(
            value for value in (evidence, after_evidence) if isinstance(value, str)
        )
        if all(phrase in searchable for phrase in REQUIRED_AUTHORIZATION_PHRASES):
            return event
    return None


def _goal_authority_bound(goals: dict[str, Any]) -> bool:
    goal_rows = goals.get("goals")
    if not isinstance(goal_rows, list):
        return False
    g151 = next(
        (
            row
            for row in goal_rows
            if isinstance(row, dict)
            and row.get("id") == "G151-resolve-storage-handoff-approval-sig"
        ),
        None,
    )
    if not isinstance(g151, dict):
        return False
    objective = g151.get("objective")
    return (
        isinstance(objective, str)
        and "Obtain or record real approval authority" in objective
        and "Do not use sample verdicts" in objective
    )


def build_summary(
    *,
    goals_summary: dict[str, Any],
    ledger_events: list[dict[str, Any]],
    goals_ref: str,
    ledger_ref: str,
) -> dict[str, Any]:
    authorization_event = _find_authorization_event(ledger_events)
    event_evidence = ""
    event_line = None
    event_ts = ""
    if authorization_event is not None:
        event_line = authorization_event.get("_line")
        event_ts = authorization_event.get("ts", "")
        event_evidence = str(
            authorization_event.get("evidence")
            or (
                authorization_event.get("after", {}).get("evidence")
                if isinstance(authorization_event.get("after"), dict)
                else ""
            )
        )
    goal_authority_bound = _goal_authority_bound(goals_summary)
    ledger_event_found = authorization_event is not None
    no_sample_verdict_used = (
        ledger_event_found
        and "no sample verdict or fabricated signoff" in event_evidence
        and "--sample-verdict" not in event_evidence
    )
    authorized_gates_complete = ledger_event_found and goal_authority_bound
    ready = authorized_gates_complete and no_sample_verdict_used
    stop_line = {
        "storage_handoff_human_authorization_ready": ready,
        **{gate: ready for gate in REQUIRED_AUTHORIZATION_GATES},
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    checks = {
        "ledger_authorization_event_found": ledger_event_found,
        "ledger_authorization_event_has_required_phrases": (
            ledger_event_found
            and all(phrase in event_evidence for phrase in REQUIRED_AUTHORIZATION_PHRASES)
        ),
        "goal_authority_bound": goal_authority_bound,
        "no_sample_verdict_used": no_sample_verdict_used,
        "authorized_gates_complete": authorized_gates_complete,
        "rollback_and_migration_retention_nonclaims_preserved": (
            stop_line["post_retirement_rollback_ready"] is False
            and stop_line["migration_strategy_ready"] is False
        ),
    }
    return {
        "summary_kind": "storage_handoff_human_authorization_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "goals": goals_ref,
            "ledger": ledger_ref,
        },
        "authorization_decision": {
            "approval_status": "approved" if ready else "missing",
            "source": "operator-ledger-authorization",
            "event_line": event_line,
            "event_ts": event_ts,
            "evidence": event_evidence,
            "authorized_gates": list(REQUIRED_AUTHORIZATION_GATES) if ready else [],
            "sample_verdict_used": False,
        },
        "checks": checks,
        "stop_line": stop_line,
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": ready,
        "conclusion": (
            "Storage handoff human authorization is source-bound to the ultragoal "
            "ledger: the operator explicitly authorized the storage handoff / Python "
            "retirement closeout, and this artifact does not use sample verdicts. "
            "Rollback-profile Python deletion and Alembic/migration-history deletion "
            "remain separate false gates."
            if ready
            else "Storage handoff human authorization is not source-bound; inspect checks."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the real operator authorization that unblocks the final "
            "storage/artifact handoff gates without using sample verdicts."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--goals", type=Path, default=DEFAULT_GOALS)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir
        if args.artifacts_dir.is_absolute()
        else REPO_ROOT / args.artifacts_dir
    )
    goals_path = args.goals if args.goals.is_absolute() else REPO_ROOT / args.goals
    ledger_path = args.ledger if args.ledger.is_absolute() else REPO_ROOT / args.ledger
    summary = build_summary(
        goals_summary=_read_json(goals_path),
        ledger_events=_ledger_events(ledger_path),
        goals_ref=_display(goals_path),
        ledger_ref=_display(ledger_path),
    )
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "output": str(output),
            "materialized_summary": str(artifact_dir / "summary.json"),
            "goals": _display(goals_path),
            "ledger": _display(ledger_path),
        },
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
