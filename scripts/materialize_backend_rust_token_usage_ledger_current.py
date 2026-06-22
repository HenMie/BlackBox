#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/token-usage-ledger-current/summary.json"
TOKEN_USAGE_DRILL = REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
ROUTE_OWNER_SWITCH_LIVE_EXERCISE = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
)
CHAT_MESSAGE_STREAM_DRILL = (
    REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
)
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
HYBRID_OWNER_CHAIN_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/hybrid_candidate_domain_owner_chain_contracts.json"
)
HYBRID_OWNER_CHAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/hybrid_candidate_domain_owner_chain.rs"
CONVERSATIONS_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public `/api` cutover.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
]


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


def _build_truth_summary() -> dict[str, Any]:
    return {
        "summary_kind": "token_usage_ledger_current",
        "token_usage_drill": TOKEN_USAGE_DRILL.read_text(),
        "route_owner_manifest": ROUTE_OWNER_MANIFEST.read_text(),
        "route_owner_switch_live_exercise": ROUTE_OWNER_SWITCH_LIVE_EXERCISE.read_text(),
        "chat_message_stream_drill": CHAT_MESSAGE_STREAM_DRILL.read_text(),
        "phase5_blockers": PHASE5_BLOCKERS.read_text(),
        "verification_evidence": VERIFICATION_EVIDENCE.read_text(),
        "hybrid_candidate_domain_owner_chain": json.loads(
            HYBRID_OWNER_CHAIN_FIXTURE.read_text()
        ),
        "conversations_rs": CONVERSATIONS_RS.read_text(),
        "candidate_write_rs": CANDIDATE_WRITE_RS.read_text(),
    }


def _domain_row(chain: dict[str, Any], domain: str) -> dict[str, Any]:
    domains = chain.get("candidate_domains")
    if not isinstance(domains, list):
        raise KeyError("candidate_domains missing")
    for row in domains:
        if isinstance(row, dict) and row.get("domain") == domain:
            return row
    raise KeyError(domain)


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    chain = truth_summary.get("hybrid_candidate_domain_owner_chain")
    if not isinstance(chain, dict):
        chain = {}

    token_row = _domain_row(chain, "token_usage_ledger")
    chat_row = _domain_row(chain, "chat_message_stream")
    route_owner_manifest = truth_summary.get("route_owner_manifest")
    if not isinstance(route_owner_manifest, str):
        route_owner_manifest = ""
    conversations_rs = truth_summary.get("conversations_rs")
    if not isinstance(conversations_rs, str):
        conversations_rs = ""
    candidate_write_rs = truth_summary.get("candidate_write_rs")
    if not isinstance(candidate_write_rs, str):
        candidate_write_rs = ""

    current_binding_ready = (
        token_row.get("traffic_owner") == "rust public conversation/chat-import route-family"
        and token_row.get("db_write_owner") == "rust"
        and token_row.get("rollback_target") == "n/a"
        and "writes token_usage_ledger directly through candidate_write.generate_text" in token_row.get("notes", "")
        and "materialize_chat_sse_response" in conversations_rs
        and "insert_token_usage_write(&execution.token_usage)" in candidate_write_rs
        and "public `/api/v1/usage/tokens` read/manual aggregate remains a separate Rust-owned route-family" in route_owner_manifest
    )

    return {
        "summary_kind": "token_usage_ledger_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "token_usage_drill": _display(TOKEN_USAGE_DRILL),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "route_owner_switch_live_exercise": _display(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
            "chat_message_stream_drill": _display(CHAT_MESSAGE_STREAM_DRILL),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
            "hybrid_candidate_domain_owner_chain_fixture": _display(HYBRID_OWNER_CHAIN_FIXTURE),
            "hybrid_candidate_domain_owner_chain": _display(HYBRID_OWNER_CHAIN_RS),
            "conversations_rs": _display(CONVERSATIONS_RS),
            "candidate_write_rs": _display(CANDIDATE_WRITE_RS),
        },
        "checks": {
            "token_usage_route_family_current": token_row.get("traffic_owner")
            == "rust public conversation/chat-import route-family",
            "token_usage_chat_linked_write_current": (
                token_row.get("db_write_owner") == "rust"
                and "writes token_usage_ledger directly through candidate_write.generate_text" in token_row.get("notes", "")
            ),
            "token_usage_route_owner_manifest_current": "token usage ledger write path" in route_owner_manifest,
            "token_usage_public_read_manual_aggregate_separate": (
                "public `/api/v1/usage/tokens` read/manual aggregate remains a separate Rust-owned route-family"
                in route_owner_manifest
            ),
            "token_usage_rust_generation_path_present": (
                "materialize_chat_sse_response" in conversations_rs
                and "insert_token_usage_write(&execution.token_usage)" in candidate_write_rs
            ),
        },
        "token_usage_route_family": {
            "ready": bool(current_binding_ready),
            "traffic_owner": token_row.get("traffic_owner", ""),
            "db_write_owner": token_row.get("db_write_owner", ""),
            "rollback_target": token_row.get("rollback_target", ""),
            "evidence_ref": _display(ROUTE_OWNER_MANIFEST) if current_binding_ready else "",
        },
        "chat_linked_write": {
            "ready": bool(current_binding_ready),
            "evidence_ref": _display(CONVERSATIONS_RS) if current_binding_ready else "",
            "scope": "Rust public conversation/chat-import route-family chat generation directly writes token_usage_ledger rows via candidate_write.generate_text",
        },
        "stop_line": {
            "broad_public_api_cutover_ready": False,
            "storage_artifact_handoff_ready": False,
            "runtime_scheduler_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_decommission_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": bool(current_binding_ready),
        "conclusion": (
            "Token usage current evidence is now bound to the Rust public conversation/chat-import route-family and its direct token_usage_ledger write path. "
            "It confirms the chat-linked write lane and separate public read/manual aggregate route-family, but does not prove broad public `/api` cutover, storage/artifact handoff, runtime/scheduler handoff, approval/review closure, Phase 5 decommission, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current token_usage_ledger evidence without overclaiming broad cutover or Python retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output summary.json path. Defaults to "
            ".omx/artifacts/token-usage-ledger-current/summary.json."
        ),
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[token-usage-ledger-current] wrote {_display(output)}")
    print(
        json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False)
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
