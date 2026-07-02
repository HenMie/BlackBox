#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/media-current/summary.json"
MEDIA_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_media_owner_truth.py"
STORAGE_HANDOFF_CURRENT = REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"

CHAT_SERVICE = REPO_ROOT / "backend/app/services/chat.py"
IMAGE_GEN_SERVICE = REPO_ROOT / "backend/app/services/image_gen.py"
MEDIA_ROUTER = REPO_ROOT / "backend/app/routers/media.py"
MEDIA_SERVICE = REPO_ROOT / "backend/app/services/media.py"
MEDIA_MODEL = REPO_ROOT / "backend/app/models/media.py"
MEDIA_ROUTER_TESTS = REPO_ROOT / "backend/tests/api/test_media_router.py"
MEDIA_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_media_service.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_MEDIA_STORAGE_PATH = REPO_ROOT / "rust/crates/api-shell/src/media_storage_path.rs"
RUST_MEDIA_ASSET = REPO_ROOT / "rust/crates/api-shell/src/media_asset.rs"
RUST_MEDIA_UPLOAD = REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
RUST_MESSAGE_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/message_media.rs"
PUBLIC_ROUTE_FAMILY_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove image job runtime ownership handoff.",
    "It does not prove generated-image MediaAsset / MessageMedia ownership handoff.",
    "It does not prove media auto-tag/Vision side-effect ownership.",
    "It does not prove broad storage/artifact ownership handoff.",
    "It does not prove route-family-complete public media cutover for generated-image/runtime paths.",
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


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_media_owner_truth", MEDIA_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {MEDIA_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        chat_service=CHAT_SERVICE.read_text(),
        image_gen_service=IMAGE_GEN_SERVICE.read_text(),
        media_router=MEDIA_ROUTER.read_text(),
        media_router_tests=MEDIA_ROUTER_TESTS.read_text(),
        media_service_tests=MEDIA_SERVICE_TESTS.read_text(),
        media_service=MEDIA_SERVICE.read_text(),
        media_model=MEDIA_MODEL.read_text(),
        rust_candidate_write=RUST_CANDIDATE_WRITE.read_text(),
        rust_api_app=RUST_API_APP.read_text(),
        rust_media_storage_path=RUST_MEDIA_STORAGE_PATH.read_text(),
        rust_media_asset=RUST_MEDIA_ASSET.read_text(),
        rust_media_upload=RUST_MEDIA_UPLOAD.read_text(),
        rust_message_media=RUST_MESSAGE_MEDIA.read_text(),
        public_route_family_fixture=PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        media_summary=None,
    )


def _media_fixture_row() -> dict[str, Any]:
    payload = json.loads(PUBLIC_ROUTE_FAMILY_FIXTURE.read_text())
    return next(
        row for row in payload["contracts"] if row["route_family"] == "/api/v1/media"
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(
    *,
    truth_summary: dict[str, Any],
    media_fixture_row: dict[str, Any],
    storage_artifact_handoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    route_sources = checks.get("media_route_sources")
    if not isinstance(route_sources, dict):
        route_sources = {}
    storage_stop = (
        storage_artifact_handoff_summary.get("stop_line")
        if isinstance(storage_artifact_handoff_summary, dict)
        else {}
    )
    if not isinstance(storage_stop, dict):
        storage_stop = {}

    media_owner_truth_ready = stop_line.get("media_owner_truth_ready") is True
    runtime_sources_ready = stop_line.get("runtime_sources_ready") is True
    media_route_sources_ready = stop_line.get("media_route_sources_ready") is True
    route_family_contract_ready = stop_line.get("public_route_family_contract_ready") is True
    phase5_blockers_ready = stop_line.get("phase5_blockers_ready") is True
    media_route_family_ready = (
        route_family_contract_ready
        and media_fixture_row.get("traffic_owner", "").startswith(
            "Rust-owned route-family"
        )
        and "media list/upload/file-serving/delete"
        in str(media_fixture_row.get("traffic_owner", ""))
        and "GET/OPTIONS /api/v1/media"
        in str(media_fixture_row.get("gateway_surface", ""))
        and "POST/OPTIONS /api/v1/media/upload"
        in str(media_fixture_row.get("gateway_surface", ""))
        and "GET/DELETE/OPTIONS /api/v1/media/{media_id}"
        in str(media_fixture_row.get("gateway_surface", ""))
        and "No Python media rollback target"
        in str(media_fixture_row.get("rollback_target", ""))
        and media_fixture_row.get("cutover_ready") is False
    )
    helper_boundary_ready = (
        media_route_sources_ready
        and route_sources.get("candidate_write_media_route_uses_rust_list_upload_delete_below_handoff") is True
    )
    cutover_blocked = route_family_contract_ready and media_fixture_row.get("cutover_ready") is False
    explicit_storage_handoff_ready = (
        storage_stop.get("storage_artifact_handoff_ready") is True
    )
    storage_blocked = (
        phase5_blockers_ready
        and "broad storage/artifact ownership handoff remains Python/pending"
        in str(media_fixture_row.get("storage_artifact_owner", ""))
        and "Python generated-image/runtime"
        in str(media_fixture_row.get("storage_owner", ""))
        and not explicit_storage_handoff_ready
    )
    broad_api_default_unchanged = "DEFAULT_API_UPSTREAM" in str(
        media_fixture_row.get("gateway_surface", "")
    )
    dependency_ready = (
        media_owner_truth_ready
        and broad_api_default_unchanged
        and cutover_blocked
        and storage_blocked
    )
    nonclaims_ready = dependency_ready
    current_ready = (
        media_route_family_ready
        and helper_boundary_ready
        and storage_blocked
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "media_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "media_owner_audit": _display(MEDIA_AUDIT),
            "public_route_family_fixture": _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "media_router_tests": _display(MEDIA_ROUTER_TESTS),
            "media_service_tests": _display(MEDIA_SERVICE_TESTS),
            "storage_artifact_handoff_current": _display(STORAGE_HANDOFF_CURRENT),
        },
        "checks": {
            "media_owner_truth_ready": media_owner_truth_ready,
            "runtime_sources_ready": runtime_sources_ready,
            "media_route_sources_ready": media_route_sources_ready,
            "public_route_family_contract_ready": route_family_contract_ready,
            "media_route_family_ready": media_route_family_ready,
            "metadata_list_exception_ready": media_route_family_ready,
            "candidate_write_helper_boundary_ready": helper_boundary_ready,
            "route_family_cutover_blocked": cutover_blocked,
            "storage_artifact_handoff_blocked": storage_blocked,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "media_dependency_chain_ready": dependency_ready,
            "media_nonclaims_preserved": nonclaims_ready,
        },
        "metadata_list_exception": _ready_ref(
            media_route_family_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "GET/OPTIONS /api/v1/media, POST/OPTIONS /api/v1/media/upload, and GET/DELETE/OPTIONS /api/v1/media/{media_id} are Rust-owned route-family exceptions; generated-image runtime and broad storage/artifact ownership remain Python/pending.",
        ),
        "candidate_write_helper_boundary": _ready_ref(
            helper_boundary_ready,
            _display(MEDIA_ROUTER_TESTS),
            "Candidate helpers and tests cover Rust list/lookup/upload/delete prep below route-family storage handoff.",
        ),
        "route_family_storage_boundary": _ready_ref(
            storage_blocked,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "Route-scoped user media upload/delete file effects are Rust-owned while generated-image/runtime and broad storage/artifact ownership remain Python/pending.",
        ),
        "stop_line": {
            "media_owner_truth_ready": media_owner_truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "route_family_cutover_blocked": cutover_blocked,
            "storage_artifact_handoff_blocked": storage_blocked,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Media current evidence is source-bound to the media metadata-list/upload/file-serving/delete Rust route-family and candidate helper boundary only. "
            "Image job runtime, generated-image MediaAsset/MessageMedia ownership, media auto-tag/Vision side effects, broad storage/artifact ownership, route-family-complete generated-image/runtime cutover, Phase 5 decommission, and Python retirement remain non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize media current evidence without claiming upload/delete/file-serving ownership handoff or route-family-complete cutover."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_summary(
        truth_summary=_build_truth_summary(),
        media_fixture_row=_media_fixture_row(),
        storage_artifact_handoff_summary=None,
    )
    _write_json(output, summary)
    print(f"[media-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
