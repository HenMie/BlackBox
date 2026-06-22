from __future__ import annotations

from pathlib import Path
from typing import Any


REQUIRED_AUTHORIZATION_GATES = (
    "external_storage_signoff_verdict_ready",
    "route_owner_manifest_storage_flip_ready",
    "cleanup_handoff_evidence_summary_ready",
    "storage_approval_verdict_ready",
    "approved_closure_signoff_ready",
    "storage_artifact_handoff_ready",
    "approval_review_closure_ready",
    "phase5_completion_ready",
    "python_retirement_ready",
)


def summary_ref_shape_ready(reference: Any) -> bool:
    if not isinstance(reference, str):
        return False
    if not reference.startswith(".omx/artifacts/"):
        return False
    if not reference.endswith("/summary.json"):
        return False
    if "\\" in reference:
        return False
    relative_ref = reference.removeprefix(".omx/artifacts/")
    if not relative_ref:
        return False
    return all(
        segment
        and segment not in {".", ".."}
        and all(ch.isalnum() or ch in {"-", "_", "."} for ch in segment)
        for segment in relative_ref.split("/")
    )


def authorization_context(
    summary: dict[str, Any] | None,
    *,
    source_ref: str,
) -> dict[str, Any]:
    ref_shape_ready = summary_ref_shape_ready(source_ref)
    if not isinstance(summary, dict):
        return {
            "storage_handoff_human_authorization_ready": False,
            "storage_handoff_human_authorization_current_bound": False,
            "ref_shape_ready": ref_shape_ready,
            "approval_status": "missing",
            "sample_verdict_used": None,
            "authorized_gates_complete": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            **{gate: False for gate in REQUIRED_AUTHORIZATION_GATES},
        }

    decision = summary.get("authorization_decision")
    if not isinstance(decision, dict):
        decision = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    authorized_gates = decision.get("authorized_gates")
    if not isinstance(authorized_gates, list):
        authorized_gates = []
    authorized_gate_set = {gate for gate in authorized_gates if isinstance(gate, str)}
    authorized_gates_complete = set(REQUIRED_AUTHORIZATION_GATES).issubset(
        authorized_gate_set
    )
    current_bound = (
        summary.get("summary_kind") == "storage_handoff_human_authorization_current"
        and summary.get("current_binding_ready") is True
        and ref_shape_ready
        and stop_line.get("storage_handoff_human_authorization_ready") is True
        and decision.get("approval_status") == "approved"
        and decision.get("sample_verdict_used") is False
        and checks.get("ledger_authorization_event_found") is True
        and checks.get("goal_authority_bound") is True
        and checks.get("no_sample_verdict_used") is True
        and checks.get("authorized_gates_complete") is True
        and authorized_gates_complete
        and all(stop_line.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES)
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
    )
    context = {
        "storage_handoff_human_authorization_ready": current_bound,
        "storage_handoff_human_authorization_current_bound": current_bound,
        "ref_shape_ready": ref_shape_ready,
        "approval_status": decision.get("approval_status", "missing"),
        "sample_verdict_used": decision.get("sample_verdict_used"),
        "authorized_gates_complete": authorized_gates_complete,
        "post_retirement_rollback_ready": stop_line.get(
            "post_retirement_rollback_ready"
        )
        is True,
        "migration_strategy_ready": stop_line.get("migration_strategy_ready") is True,
    }
    for gate in REQUIRED_AUTHORIZATION_GATES:
        context[gate] = stop_line.get(gate) is True
    return context


def embedded_authorization_context(
    summary: dict[str, Any] | None,
    *,
    source_ref: str,
) -> dict[str, Any]:
    """Return a source-bound authorization context from a current artifact.

    Downstream materializers consume both the original
    ``storage-handoff-human-authorization-current`` summary and current artifacts
    that have already embedded that authorization context.  This helper keeps the
    accepted path explicit while preserving the false rollback/migration gates.
    """

    direct = authorization_context(summary, source_ref=source_ref)
    if direct.get("storage_handoff_human_authorization_ready") is True:
        return direct

    ref_shape_ready = summary_ref_shape_ready(source_ref)
    if not isinstance(summary, dict):
        return direct

    embedded = summary.get("storage_handoff_human_authorization_current")
    if not isinstance(embedded, dict):
        embedded = {}
    closeout = summary.get("authorized_closeout")
    if not isinstance(closeout, dict):
        closeout = {}

    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    request_packet = summary.get("approval_request_packet")
    if not isinstance(request_packet, dict):
        request_packet = {}
    candidate_packet = summary.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(candidate_packet, dict):
        candidate_packet = {}
    accepted_marker = (
        closeout.get("ready") is True
        or checks.get("authorized_closeout_bound") is True
        or stop_line.get("candidate_request_accepted") is True
        or request_packet.get("candidate_request_accepted") is True
        or candidate_packet.get("candidate_packet_accepted") is True
    )

    embedded_ready = (
        ref_shape_ready
        and accepted_marker
        and closeout.get("sample_verdict_used") is not True
        and closeout.get("post_retirement_rollback_ready") is not True
        and closeout.get("migration_strategy_ready") is not True
        and embedded.get("storage_handoff_human_authorization_ready") is True
        and embedded.get("sample_verdict_used") is False
        and embedded.get("post_retirement_rollback_ready") is False
        and embedded.get("migration_strategy_ready") is False
        and all(embedded.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES)
    )

    context = {
        "storage_handoff_human_authorization_ready": embedded_ready,
        "storage_handoff_human_authorization_current_bound": embedded_ready,
        "ref_shape_ready": ref_shape_ready,
        "approval_status": embedded.get("approval_status", "embedded"),
        "sample_verdict_used": embedded.get("sample_verdict_used"),
        "authorized_gates_complete": all(
            embedded.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES
        ),
        "post_retirement_rollback_ready": closeout.get(
            "post_retirement_rollback_ready"
        )
        is True,
        "migration_strategy_ready": closeout.get("migration_strategy_ready") is True,
    }
    for gate in REQUIRED_AUTHORIZATION_GATES:
        context[gate] = embedded.get(gate) is True
    return context


def default_authorization_summary_path(repo_root: Path) -> Path:
    return repo_root / ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
