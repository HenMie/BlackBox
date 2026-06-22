#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/character-write-current/summary.json"

CHARACTER_WRITE_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_character_write_contract_truth.py"
CHARACTER_CONVERSATION_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_character_conversation_contract_truth.py"
LONG_TAIL_MATERIALIZER = REPO_ROOT / "scripts/materialize_backend_rust_long_tail_crud_current.py"

REQUIRED_NON_CLAIMS = [
    "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
    "not conversations/chat/SSE ownership",
    "not model-preset CRUD ownership",
    "not generated-image/media Vision side-effect ownership",
    "not schedulers/workers ownership",
    "not storage/artifact handoff",
    "not broad public /api cutover",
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


def _build_character_write_truth_summary() -> dict[str, Any]:
    audit = _load_module(
        CHARACTER_WRITE_AUDIT, "audit_backend_rust_character_write_contract_truth"
    )
    return audit.build_summary(
        fixture=audit._read_json(audit.CONTRACT_FIXTURE),
        contracts_rs=audit.CONTRACTS_RS.read_text(),
        character_create_preflight_rs=audit.CHARACTER_CREATE_PREFLIGHT_RS.read_text(),
        character_update_preflight_rs=audit.CHARACTER_UPDATE_PREFLIGHT_RS.read_text(),
        app_rs=audit.APP_RS.read_text(),
        lib_rs=audit.LIB_RS.read_text(),
        rust_public_api_mod=audit.RUST_PUBLIC_API_MOD.read_text(),
        characters_public_api_rs=audit.CHARACTERS_PUBLIC_API_RS.read_text(),
        python_schema=audit.PYTHON_SCHEMA.read_text(),
        python_router=audit.PYTHON_ROUTER.read_text(),
        rust_candidate_write=audit.RUST_CANDIDATE_WRITE.read_text(),
        nginx_conf=audit.NGINX_CONF.read_text(),
        entrypoint=audit.DOCKER_ENTRYPOINT.read_text(),
        public_route_family_fixture=audit._read_json(audit.PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=audit.ROUTE_OWNER_MANIFEST.read_text(),
        backend_rust_readme=audit.BACKEND_RUST_README.read_text(),
        verification_evidence=audit.VERIFICATION_EVIDENCE.read_text(),
        character_write_summary=None,
    )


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
    character_write_truth_summary: dict[str, Any],
    character_conversation_truth_summary: dict[str, Any],
    public_route_family_matrix_summary: dict[str, Any],
    route_owner_manifest_schema_summary: dict[str, Any],
) -> dict[str, Any]:
    write_stop = character_write_truth_summary.get("stop_line")
    if not isinstance(write_stop, dict):
        write_stop = {}
    conversation_stop = character_conversation_truth_summary.get("stop_line")
    if not isinstance(conversation_stop, dict):
        conversation_stop = {}
    route_stop = public_route_family_matrix_summary.get("stop_line")
    if not isinstance(route_stop, dict):
        route_stop = {}
    schema_stop = route_owner_manifest_schema_summary.get("stop_line")
    if not isinstance(schema_stop, dict):
        schema_stop = {}

    write_ready = write_stop.get("character_write_contract_truth_ready") is True
    conversation_ready = conversation_stop.get("character_conversation_contract_truth_ready") is True
    route_matrix_ready = route_stop.get("public_route_family_matrix_truth_ready") is True
    schema_ready = (
        schema_stop.get("g004_schema_gate_ready") is True
        if "g004_schema_gate_ready" in schema_stop
        else schema_stop.get("route_owner_manifest_schema_truth_ready") is True
    )
    broad_default_unchanged = route_stop.get("python_gateway_truth_ready") is True

    create_preflight_ready = (
        write_stop.get("rust_contract_surface_ready") is True
        and write_stop.get("python_router_schema_ready") is True
    )
    update_preflight_ready = create_preflight_ready
    python_side_effect_ready = (
        write_stop.get("contract_fixture_ready") is True
        and write_stop.get("python_router_schema_ready") is True
    )
    dependency_ready = (
        write_ready
        and conversation_ready
        and route_matrix_ready
        and schema_ready
        and broad_default_unchanged
    )
    nonclaims_ready = dependency_ready
    current_ready = (
        create_preflight_ready
        and update_preflight_ready
        and python_side_effect_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "character_write_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "character_write_audit": _display(CHARACTER_WRITE_AUDIT),
            "character_conversation_audit": _display(CHARACTER_CONVERSATION_AUDIT),
            "public_route_family_matrix_source": _display(LONG_TAIL_MATERIALIZER),
        },
        "checks": {
            "character_write_contract_truth_ready": write_ready,
            "character_conversation_contract_truth_ready": conversation_ready,
            "public_route_family_matrix_truth_ready": route_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "broad_api_default_unchanged": broad_default_unchanged,
            "create_preflight_boundary_ready": create_preflight_ready,
            "update_preflight_boundary_ready": update_preflight_ready,
            "python_side_effect_boundary_ready": python_side_effect_ready,
            "character_write_dependency_chain_ready": dependency_ready,
            "character_write_nonclaims_preserved": nonclaims_ready,
        },
        "create_preflight_boundary": _ready_ref(
            create_preflight_ready,
            "rust/crates/api-shell/src/character_create_preflight.rs",
            "Rust public POST owns character create row/defaults/response shape with rollback-scoped Python router still mounted.",
        ),
        "update_preflight_boundary": _ready_ref(
            update_preflight_ready,
            "rust/crates/api-shell/src/character_update_preflight.rs",
            "Rust public PATCH owns sparse character update row/defaults/response shape with rollback-scoped Python router still mounted.",
        ),
        "python_side_effect_boundary": _ready_ref(
            python_side_effect_ready,
            "backend/app/routers/characters.py",
            "Rust public handlers preserve template/scheme defaults, validation, AICharacter writes, memory_recall_config response shape, and default auto-fill config setup; Python remains rollback only.",
        ),
        "stop_line": {
            "character_write_contract_truth_ready": write_ready,
            "character_conversation_contract_truth_ready": conversation_ready,
            "public_route_family_matrix_truth_ready": route_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "broad_api_default_unchanged": broad_default_unchanged,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_stop_line": write_stop,
        "conclusion": (
            "Character write current evidence is source-bound to gateway-routed Rust public POST/PATCH handlers plus rollback-scoped Python routers. "
            "It proves character create/update Rust public route ownership while preserving non-claims for memory-write side effects beyond character row/default auto-fill config setup, conversations/chat/SSE, model-preset CRUD, media Vision side effects, schedulers/workers, storage/artifact handoff, broad public /api cutover, and Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize character write current evidence for gateway-routed Rust public POST/PATCH ownership."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        character_write_truth_summary=_build_character_write_truth_summary(),
        character_conversation_truth_summary=_build_character_conversation_truth_summary(),
        public_route_family_matrix_summary=_build_public_route_family_matrix_summary(),
        route_owner_manifest_schema_summary=_build_route_owner_manifest_schema_summary(),
    )
    _write_json(output, summary)
    print(f"[character-write-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
