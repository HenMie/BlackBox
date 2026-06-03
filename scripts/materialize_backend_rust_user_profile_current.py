#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/user-profile-current/summary.json"
USER_PROFILE_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_user_profile_contract_truth.py"

USER_PROFILE_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/user_profile_contracts.json"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
USER_PROFILES_ROUTER = REPO_ROOT / "backend/app/routers/user_profiles.py"
USER_PROFILE_SERVICE = REPO_ROOT / "backend/app/services/user_profile.py"
RUST_PUBLIC_USER_PROFILES = REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    (
        "It does not prove calendar/stickers/character CRUD beyond "
        "memory toggles/prompt/model route-family cutover."
    ),
    "It does not prove conversations/chat ownership transfer.",
    "It does not prove broad public /api cutover.",
    "It does not prove storage/artifact handoff.",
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


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_user_profile_contract_truth", USER_PROFILE_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {USER_PROFILE_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        router=(REPO_ROOT / "backend/app/routers/user_profiles.py").read_text(),
        schema=(REPO_ROOT / "backend/app/schemas/user_profile.py").read_text(),
        service=(REPO_ROOT / "backend/app/services/user_profile.py").read_text(),
        fixture=json.loads(USER_PROFILE_FIXTURE.read_text()),
        contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/user_profile_contracts.rs"
        ).read_text(),
        public_user_profiles_rs=RUST_PUBLIC_USER_PROFILES.read_text(),
        app_rs=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        lib_rs=(REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        public_route_family_fixture=json.loads(PUBLIC_ROUTE_FAMILY_FIXTURE.read_text()),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        user_profile_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    contract_truth_ready = stop_line.get("user_profile_contract_truth_ready") is True
    python_ready = stop_line.get("python_user_profile_truth_ready") is True
    rust_ready = stop_line.get("rust_user_profile_contract_ready") is True
    route_boundary_ready = stop_line.get("route_family_boundary_ready") is True
    docs_ready = stop_line.get("docs_index_ready") is True

    broad_api_default_unchanged = route_boundary_ready
    route_owner_shadow_review_pending = route_boundary_ready
    crud_default_exception_ready = python_ready and rust_ready and route_boundary_ready
    approval_boundary_ready = route_boundary_ready and docs_ready
    dependency_ready = (
        contract_truth_ready
        and broad_api_default_unchanged
        and route_owner_shadow_review_pending
    )
    nonclaims_ready = contract_truth_ready
    current_ready = (
        crud_default_exception_ready
        and route_boundary_ready
        and approval_boundary_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "user_profile_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "user_profile_contract_audit": _display(USER_PROFILE_AUDIT),
            "user_profile_fixture": _display(USER_PROFILE_FIXTURE),
            "public_route_family_fixture": _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "user_profiles_router": _display(USER_PROFILES_ROUTER),
            "user_profile_service": _display(USER_PROFILE_SERVICE),
            "rust_public_user_profiles": _display(RUST_PUBLIC_USER_PROFILES),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "user_profile_contract_truth_ready": contract_truth_ready,
            "python_user_profile_truth_ready": python_ready,
            "rust_user_profile_contract_ready": rust_ready,
            "route_family_boundary_ready": route_boundary_ready,
            "docs_index_ready": docs_ready,
            "crud_default_exception_current_ready": crud_default_exception_ready,
            "route_family_boundary_current_ready": route_boundary_ready,
            "approval_boundary_current_ready": approval_boundary_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "route_owner_shadow_review_pending": route_owner_shadow_review_pending,
            "user_profile_dependency_chain_ready": dependency_ready,
            "user_profile_nonclaims_preserved": nonclaims_ready,
        },
        "crud_default_exception": _ready_ref(
            crud_default_exception_ready,
            _display(USER_PROFILE_FIXTURE),
            (
                "Existing narrow hybrid CRUD/default exception only; Python remains "
                "mounted as rollback/direct owner and Rust prefix handler remains "
                "below public route-family cutover."
            ),
        ),
        "route_family_boundary": _ready_ref(
            route_boundary_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            (
                "/api/v1/user-profiles stays readiness_mode=candidate_write and "
                "cutover_ready=false; broad /api remains DEFAULT_API_UPSTREAM."
            ),
        ),
        "approval_boundary": _ready_ref(
            approval_boundary_ready,
            _display(ROUTE_OWNER_MANIFEST),
            (
                "Route-owner and shadow-review approvals remain pending; this "
                "artifact records the pending boundary rather than closing approval."
            ),
        ),
        "stop_line": {
            "user_profile_contract_truth_ready": contract_truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "route_owner_shadow_review_pending": route_owner_shadow_review_pending,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "User-profile current evidence is source-bound to the existing narrow "
            "hybrid /api/v1/user-profiles CRUD/default exception. The route family "
            "remains candidate_write with cutover_ready=false and pending route-owner/"
            "shadow-review approvals. This does not prove other route-family cutover, "
            "conversations/chat ownership transfer, broad /api cutover, storage/"
            "artifact handoff, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize user-profile current route-family evidence without claiming "
            "broader public API ownership or cutover."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/user-profile-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[user-profile-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
