#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/character-conversation-current/summary.json"

CHARACTER_CONVERSATION_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_character_conversation_contract_truth.py"
)
LONG_TAIL_MATERIALIZER = REPO_ROOT / "scripts/materialize_backend_rust_long_tail_crud_current.py"

REQUIRED_NON_CLAIMS = [
    "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
    "not table_fill/all runtime ownership",
    "not model-preset CRUD ownership",
    "not generated-image/media Vision side-effect ownership",
    "not schedulers/workers ownership",
    "not full public /api/v1/conversations cutover",
    "not broad public /api cutover",
    "not storage/artifact handoff",
    "not Python retirement",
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


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_character_conversation_truth_summary() -> dict[str, Any]:
    audit = _load_module(
        CHARACTER_CONVERSATION_AUDIT,
        "audit_backend_rust_character_conversation_contract_truth",
    )
    return audit.build_summary(
        fixture=audit._read_json(audit.CONTRACT_FIXTURE),
        contracts_rs=audit.CONTRACTS_RS.read_text(),
        character_delete_preflight_rs=audit.CHARACTER_DELETE_PREFLIGHT_RS.read_text(),
        conversation_create_preflight_rs=audit.CONVERSATION_CREATE_PREFLIGHT_RS.read_text(),
        conversation_delete_preflight_rs=audit.CONVERSATION_DELETE_PREFLIGHT_RS.read_text(),
        conversation_update_preflight_rs=audit.CONVERSATION_UPDATE_PREFLIGHT_RS.read_text(),
        conversation_branch_switch_preflight_rs=audit.CONVERSATION_BRANCH_SWITCH_PREFLIGHT_RS.read_text(),
        conversation_message_delete_preflight_rs=audit.CONVERSATION_MESSAGE_DELETE_PREFLIGHT_RS.read_text(),
        conversation_message_batch_delete_preflight_rs=audit.CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_RS.read_text(),
        conversation_message_edit_preflight_rs=audit.CONVERSATION_MESSAGE_EDIT_PREFLIGHT_RS.read_text(),
        conversation_message_send_preflight_rs=audit.CONVERSATION_MESSAGE_SEND_PREFLIGHT_RS.read_text(),
        conversation_chat_import_preflight_rs=audit.CONVERSATION_CHAT_IMPORT_PREFLIGHT_RS.read_text(),
        conversation_message_regenerate_preflight_rs=audit.CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_RS.read_text(),
        app_rs=audit.APP_RS.read_text(),
        lib_rs=audit.LIB_RS.read_text(),
        rust_public_api_mod=audit.RUST_PUBLIC_API_MOD.read_text(),
        characters_public_api_rs=audit.CHARACTERS_PUBLIC_API_RS.read_text(),
        conversations_public_api_rs=audit.CONVERSATIONS_PUBLIC_API_RS.read_text(),
        python_main=audit.PYTHON_MAIN.read_text(),
        characters_router=audit.CHARACTERS_ROUTER.read_text(),
        conversations_router=audit.CONVERSATIONS_ROUTER.read_text(),
        chat_import_router=audit.CHAT_IMPORT_ROUTER.read_text(),
        nginx_conf=audit.NGINX_CONF.read_text(),
        entrypoint=audit.DOCKER_ENTRYPOINT.read_text(),
        rust_candidate_write=audit.RUST_CANDIDATE_WRITE.read_text(),
        public_route_family_fixture=audit._read_json(audit.PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=audit.ROUTE_OWNER_MANIFEST.read_text(),
        phase_c_record=audit.PHASE_C_RECORD.read_text(),
        backend_rust_readme=audit.BACKEND_RUST_README.read_text(),
        verification_evidence=audit.VERIFICATION_EVIDENCE.read_text(),
        app_models={
            str(path.relative_to(REPO_ROOT)): path.read_text()
            for path in sorted((REPO_ROOT / "backend/app/models").glob("*.py"))
        },
        alembic_versions={
            str(path.relative_to(REPO_ROOT)): path.read_text()
            for path in sorted((REPO_ROOT / "backend/alembic/versions").glob("*.py"))
        },
        character_conversation_summary=None,
    )


def _build_public_route_family_matrix_summary() -> dict[str, Any]:
    helper = _load_module(
        LONG_TAIL_MATERIALIZER, "materialize_backend_rust_long_tail_crud_current"
    )
    return helper._build_public_route_family_matrix_summary()


def _build_route_owner_manifest_schema_summary() -> dict[str, Any]:
    helper = _load_module(
        LONG_TAIL_MATERIALIZER, "materialize_backend_rust_long_tail_crud_current"
    )
    return helper._build_route_owner_manifest_schema_summary()


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(
    *,
    character_conversation_truth_summary: dict[str, Any],
    public_route_family_matrix_summary: dict[str, Any],
    route_owner_manifest_schema_summary: dict[str, Any],
    non_claims: list[str] | None = None,
) -> dict[str, Any]:
    conversation_stop = character_conversation_truth_summary.get("stop_line")
    if not isinstance(conversation_stop, dict):
        conversation_stop = {}
    route_stop = public_route_family_matrix_summary.get("stop_line")
    if not isinstance(route_stop, dict):
        route_stop = {}
    schema_stop = route_owner_manifest_schema_summary.get("stop_line")
    if not isinstance(schema_stop, dict):
        schema_stop = {}

    contract_ready = (
        conversation_stop.get("character_conversation_contract_truth_ready") is True
    )
    route_matrix_ready = route_stop.get("public_route_family_matrix_truth_ready") is True
    schema_ready = (
        schema_stop.get("g004_schema_gate_ready") is True
        if "g004_schema_gate_ready" in schema_stop
        else schema_stop.get("route_owner_manifest_schema_truth_ready") is True
    )
    broad_default_unchanged = route_stop.get("python_gateway_truth_ready") is True

    character_gateway_ready = (
        conversation_stop.get("python_gateway_boundary_ready") is True
        and conversation_stop.get("character_public_handler_prep_ready") is True
        and conversation_stop.get("character_delete_boundary_ready") is True
    )
    conversation_read_ready = (
        conversation_stop.get("python_gateway_boundary_ready") is True
        and conversation_stop.get("character_public_handler_prep_ready") is True
    )
    conversation_write_sse_ready = (
        conversation_stop.get("conversation_create_boundary_ready") is True
        and conversation_stop.get("conversation_delete_boundary_ready") is True
        and conversation_stop.get("conversation_update_boundary_ready") is True
        and conversation_stop.get("conversation_branch_switch_boundary_ready") is True
        and conversation_stop.get("conversation_message_delete_boundary_ready") is True
        and conversation_stop.get("conversation_message_batch_delete_boundary_ready") is True
        and conversation_stop.get("conversation_message_edit_boundary_ready") is True
        and conversation_stop.get("conversation_message_send_boundary_ready") is True
        and conversation_stop.get("conversation_message_regenerate_boundary_ready") is True
        and conversation_stop.get("helper_truth_ready") is True
        and conversation_stop.get("python_gateway_boundary_ready") is True
    )
    dependency_ready = (
        contract_ready and route_matrix_ready and schema_ready and broad_default_unchanged
    )

    summary_non_claims = list(non_claims if non_claims is not None else REQUIRED_NON_CLAIMS)
    non_claim_blob = " ".join(summary_non_claims)
    nonclaims_ready = all(claim in non_claim_blob for claim in REQUIRED_NON_CLAIMS)
    current_ready = (
        character_gateway_ready
        and conversation_read_ready
        and conversation_write_sse_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "character_conversation_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "character_conversation_audit": _display(CHARACTER_CONVERSATION_AUDIT),
            "public_route_family_matrix_source": _display(LONG_TAIL_MATERIALIZER),
        },
        "checks": {
            "character_conversation_contract_truth_ready": contract_ready,
            "public_route_family_matrix_truth_ready": route_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "broad_api_default_unchanged": broad_default_unchanged,
            "character_gateway_boundary_ready": character_gateway_ready,
            "conversation_read_boundary_ready": conversation_read_ready,
            "conversation_write_sse_boundary_ready": conversation_write_sse_ready,
            "character_conversation_dependency_chain_ready": dependency_ready,
            "character_conversation_nonclaims_preserved": nonclaims_ready,
        },
        "character_gateway_boundary": _ready_ref(
            character_gateway_ready,
            "nginx.conf + rust/crates/api-shell/src/public_api/characters.rs",
            "Character GET/POST/OPTIONS list/create, GET/PATCH/DELETE/OPTIONS detail, exact DELETE, and memory-toggle exceptions; no mounted Python characters rollback target remains.",
        ),
        "conversation_read_boundary": _ready_ref(
            conversation_read_ready,
            "nginx.conf + rust/crates/api-shell/src/public_api/conversations.rs",
            "Conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages/branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions route to Rust; non-allowed methods fall back to DEFAULT_API_UPSTREAM.",
        ),
        "conversation_write_sse_boundary": _ready_ref(
            conversation_write_sse_ready,
            "nginx.conf + rust/crates/api-shell/src/public_api/conversations.rs + backend/app/routers/conversations.py (compatibility/reference only) + backend/app/routers/chat_import.py (compatibility/reference only)",
            "Rust now owns conversation create/update/delete, branch-switch, message edit/delete, delete-from cleanup parity, chat-import parser/merge parity, and streaming message send/regenerate SSE through the gateway exceptions; Python conversations/chat_import routers are not mounted rollback targets.",
        ),
        "stop_line": {
            "character_conversation_contract_truth_ready": contract_ready,
            "public_route_family_matrix_truth_ready": route_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "broad_api_default_unchanged": broad_default_unchanged,
        },
        "non_claims": summary_non_claims,
        "current_binding_ready": current_ready,
        "truth_summary_stop_line": conversation_stop,
        "conclusion": (
            "Character/conversation current evidence binds the existing hybrid character gateway exceptions, conversation read exceptions, and G012 Rust-owned non-streaming conversation mutation and chat-import boundary. "
            "It proves character list/detail/create/update/exact DELETE plus conversation create/update/delete Rust public ownership, branch-switch, message edit/delete, delete-from, and chat-import Rust public ownership, and gateway-routed streaming message send/regenerate SSE Rust public ownership, but does not prove full conversation cutover, broad public /api cutover, storage/artifact handoff, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize character/conversation current evidence without claiming full route-family, broad /api, storage/artifact, or Python retirement."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        character_conversation_truth_summary=_build_character_conversation_truth_summary(),
        public_route_family_matrix_summary=_build_public_route_family_matrix_summary(),
        route_owner_manifest_schema_summary=_build_route_owner_manifest_schema_summary(),
    )
    _write_json(output, summary)
    print(f"[character-conversation-current] wrote {_display(output)}")
    print(
        json.dumps(
            {"checks": summary["checks"], "stop_line": summary["stop_line"]},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
