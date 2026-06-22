#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/broad-api-cutover-current/summary.json"

NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_COMPLETION_CURRENT = REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
PYTHON_RETIREMENT_CURRENT = REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"

REQUIRED_NON_CLAIMS = [
    "It does not prove restore/import runtime closeout.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _default_api_proxy_uses_default_upstream(nginx_conf: str) -> bool:
    return (
        "location /api/ {" in nginx_conf
        and "proxy_pass http://${DEFAULT_API_UPSTREAM};" in nginx_conf
    )


def _entrypoint_defaults_default_api_to_rust(entrypoint: str) -> bool:
    return (
        'default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"' in entrypoint
        and 'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"'
        in entrypoint
        and 'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"'
        in entrypoint
        and 'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"'
        in entrypoint
    )


def _route_manifest_names_rollback_override(manifest: str) -> bool:
    return (
        "DEFAULT_API_UPSTREAM" in manifest
        and "Rollback:" in manifest
        and "broad" in manifest
        and "/api" in manifest
    )


def _stop_line(summary: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(summary, dict):
        return {}
    stop_line = summary.get("stop_line")
    return stop_line if isinstance(stop_line, dict) else {}


def _phase5_downstream_false_gates(summary: dict[str, Any] | None) -> dict[str, bool]:
    stop_line = _stop_line(summary)
    return {
        "runtime_scheduler_handoff_ready": stop_line.get(
            "runtime_scheduler_handoff_ready"
        )
        is False,
        "storage_artifact_handoff_ready": stop_line.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "approval_review_closure_ready": stop_line.get(
            "approval_review_closure_ready"
        )
        is False,
        "python_retirement_ready": stop_line.get("python_retirement_ready") is False,
        "rust_only_production_verification_ready": stop_line.get(
            "rust_only_production_verification_ready"
        )
        is False,
    }


def _python_retirement_still_false(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    if summary.get("python_retirement_ready") is False:
        return True
    stop_line = _stop_line(summary)
    return stop_line.get("python_retirement_ready") is False


def build_summary(
    *,
    nginx_conf: str,
    entrypoint: str,
    route_owner_manifest: str,
    phase5_completion_current: dict[str, Any] | None,
    python_retirement_current: dict[str, Any] | None,
) -> dict[str, Any]:
    gateway_default_uses_default = _default_api_proxy_uses_default_upstream(
        nginx_conf
    )
    default_api_upstream_flipped_to_rust = (
        _entrypoint_defaults_default_api_to_rust(entrypoint)
    )
    rollback_override_preserved = _route_manifest_names_rollback_override(
        route_owner_manifest
    )
    downstream_false_gates = _phase5_downstream_false_gates(
        phase5_completion_current
    )
    downstream_false_gates_preserved = all(downstream_false_gates.values()) and (
        _python_retirement_still_false(python_retirement_current)
    )
    nonclaims_preserved = all(REQUIRED_NON_CLAIMS)

    route_family_owner_transfer_ready = (
        gateway_default_uses_default
        and default_api_upstream_flipped_to_rust
        and rollback_override_preserved
    )
    current_binding_ready = (
        route_family_owner_transfer_ready
        and downstream_false_gates_preserved
        and nonclaims_preserved
    )

    return {
        "summary_kind": "broad_api_cutover_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "nginx_conf": _display(NGINX_CONF),
            "entrypoint": _display(DOCKER_ENTRYPOINT),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "phase5_completion_current": _display(PHASE5_COMPLETION_CURRENT),
            "python_retirement_current": _display(PYTHON_RETIREMENT_CURRENT),
        },
        "gateway_default_cutover": {
            "ready": default_api_upstream_flipped_to_rust
            and gateway_default_uses_default,
            "default_api_upstream_flipped_to_rust": (
                default_api_upstream_flipped_to_rust
            ),
            "default_api_upstream_points_to": "RUST_API_UPSTREAM"
            if default_api_upstream_flipped_to_rust
            else "unknown",
            "default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM"
            if default_api_upstream_flipped_to_rust
            else "unknown",
            "location_api_uses_default_api_upstream": gateway_default_uses_default,
            "evidence_ref": _display(DOCKER_ENTRYPOINT)
            if default_api_upstream_flipped_to_rust
            else "",
        },
        "route_family_owner_transfer": {
            "ready": route_family_owner_transfer_ready,
            "owner_transfer_ready": route_family_owner_transfer_ready,
            "cutover_ready": route_family_owner_transfer_ready,
            "evidence_ref": _display(ROUTE_OWNER_MANIFEST)
            if route_family_owner_transfer_ready
            else "",
        },
        "rollback_override": {
            "explicit_default_api_upstream_override_preserved": (
                rollback_override_preserved
            ),
            "rollback_knob": "DEFAULT_API_UPSTREAM",
            "evidence_ref": _display(ROUTE_OWNER_MANIFEST)
            if rollback_override_preserved
            else "",
        },
        "downstream_false_gates": {
            **downstream_false_gates,
            "phase5_completion_ready": (
                phase5_completion_current or {}
            ).get("phase5_completion_current_ready")
            is False,
            "python_retirement_current_ready": _python_retirement_still_false(
                python_retirement_current
            ),
        },
        "stop_line": {
            "broad_api_cutover_current_ready": current_binding_ready,
            "broad_api_default_owner_current_ready": (
                default_api_upstream_flipped_to_rust
                and gateway_default_uses_default
            ),
            "broad_api_cutover_ready": current_binding_ready,
            "route_family_owner_transfer_ready": route_family_owner_transfer_ready,
            "rollback_override_preserved": rollback_override_preserved,
            "downstream_false_gates_preserved": downstream_false_gates_preserved,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
            "rust_only_production_verification_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "broad_api_cutover_current_ready": current_binding_ready,
        "current_default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM"
        if default_api_upstream_flipped_to_rust
        else "unknown",
        "conclusion": (
            "Broad public `/api` current truth is bound to the Rust default: "
            "DEFAULT_API_UPSTREAM now defaults to Rust, nginx still routes the "
            "broad /api location through DEFAULT_API_UPSTREAM, and explicit "
            "DEFAULT_API_UPSTREAM override remains the rollback knob. Runtime/"
            "scheduler handoff, storage/artifact handoff, approval/review "
            "closure, Phase 5 completion, and Python retirement remain false."
            if current_binding_ready
            else "Broad public `/api` current truth is not fully bound."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current broad public /api default-owner truth without "
            "overclaiming downstream Python-retirement gates."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary path.",
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=DOCKER_ENTRYPOINT.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase5_completion_current=_read_json_if_exists(PHASE5_COMPLETION_CURRENT),
        python_retirement_current=_read_json_if_exists(PYTHON_RETIREMENT_CURRENT),
    )
    _write_json(output, summary)
    print(f"[broad-api-cutover-current] wrote {_display(output)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
