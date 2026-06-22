#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/user-profile-retirement-current/summary.json"
LEGACY_OUTPUT = REPO_ROOT / ".omx/artifacts/user-profile-current/summary.json"
USER_PROFILE_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_user_profile_contract_truth.py"

PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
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
    "It does not prove broad public /api cutover.",
    "It does not prove non-user-profile Python router retirement.",
    "It does not prove conversations/profile-binding semantics outside this route family.",
    "It does not prove storage/artifact handoff.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove approval/review closure.",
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
        router=USER_PROFILES_ROUTER.read_text(),
        schema=(REPO_ROOT / "backend/app/schemas/user_profile.py").read_text(),
        service=USER_PROFILE_SERVICE.read_text(),
        python_main=PYTHON_MAIN.read_text(),
        fixture=json.loads(USER_PROFILE_FIXTURE.read_text()),
        contracts_rs=(REPO_ROOT / "rust/crates/api-shell/src/user_profile_contracts.rs").read_text(),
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
    python_reference_ready = stop_line.get("python_user_profile_reference_ready") is True
    rust_ready = stop_line.get("rust_user_profile_contract_ready") is True
    route_boundary_ready = stop_line.get("route_family_boundary_ready") is True
    docs_ready = stop_line.get("docs_index_ready") is True

    route_family_ready = rust_ready and route_boundary_ready
    python_rollback_removed = python_reference_ready and route_boundary_ready
    review_docs_ready = docs_ready
    dependency_ready = contract_truth_ready and route_family_ready and python_rollback_removed
    truth_non_claims = truth_summary.get("non_claims")
    if not isinstance(truth_non_claims, list):
        truth_non_claims = REQUIRED_NON_CLAIMS
    nonclaims_ready = all(claim in truth_non_claims for claim in REQUIRED_NON_CLAIMS)
    current_ready = route_family_ready and python_rollback_removed and review_docs_ready and dependency_ready and nonclaims_ready

    return {
        "summary_kind": "user_profile_retirement_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "user_profile_contract_audit": _display(USER_PROFILE_AUDIT),
            "python_main": _display(PYTHON_MAIN),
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
            "python_user_profile_reference_ready": python_reference_ready,
            "rust_user_profile_contract_ready": rust_ready,
            "route_family_boundary_ready": route_boundary_ready,
            "docs_index_ready": docs_ready,
            "user_profile_route_family_owner_transfer_ready": route_family_ready,
            "user_profile_python_rollback_removed_ready": python_rollback_removed,
            "user_profile_review_packet_current_ready": review_docs_ready,
            "user_profile_dependency_chain_ready": dependency_ready,
            "user_profile_retirement_nonclaims_preserved": nonclaims_ready,
        },
        "user_profile_route_family": _ready_ref(
            route_family_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "/api/v1/user-profiles CRUD/default is represented as a Rust-owned route family; broad /api remains DEFAULT_API_UPSTREAM.",
        ),
        "python_rollback_removed": _ready_ref(
            python_rollback_removed,
            _display(PYTHON_MAIN),
            "Python FastAPI no longer imports or mounts user_profiles.router; backend/app/routers/user_profiles.py is compatibility/reference only.",
        ),
        "user_profile_review_signoff": _ready_ref(
            review_docs_ready,
            _display(VERIFICATION_EVIDENCE),
            "Repo-facing docs record user-profile route-family retirement current truth; external approval closure remains a non-claim.",
        ),
        "stop_line": {
            "user_profile_retirement_ready": current_ready,
            "user_profile_route_family_owner_transfer_ready": route_family_ready,
            "user_profile_python_rollback_removed_ready": python_rollback_removed,
            "user_profile_review_signoff_ready": review_docs_ready,
        },
        "non_claims": list(truth_non_claims),
        "current_binding_ready": current_ready,
        "user_profile_retirement_current_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "User-profile route-family retirement current evidence is source-bound: "
            "/api/v1/user-profiles CRUD/default remains gateway-routed to Rust, "
            "Rust public user-profile handlers are registered, and backend/app/main.py "
            "no longer mounts user_profiles.router. This removes the Python user-profile "
            "rollback target only; it does not prove broad public /api cutover, "
            "non-user-profile Python router retirement, conversations/profile-binding "
            "semantics outside this route family, storage/artifact handoff, runtime/"
            "scheduler handoff, approval/review closure, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current user-profile route-family retirement evidence: "
            "Rust-owned user profiles with no mounted Python rollback target."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/user-profile-retirement-current/summary.json.",
    )
    parser.add_argument(
        "--write-legacy-alias",
        action="store_true",
        help="Also write the same payload to the old user-profile-current path for compatibility.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    if args.write_legacy_alias:
        _write_json(LEGACY_OUTPUT, summary)
    print(f"[user-profile-retirement-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
