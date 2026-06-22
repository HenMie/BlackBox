#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
USER_PROFILES_ROUTER = REPO_ROOT / "backend/app/routers/user_profiles.py"
USER_PROFILE_SCHEMA = REPO_ROOT / "backend/app/schemas/user_profile.py"
USER_PROFILE_SERVICE = REPO_ROOT / "backend/app/services/user_profile.py"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
USER_PROFILE_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/user_profile_contracts.json"
USER_PROFILE_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/user_profile_contracts.rs"
RUST_PUBLIC_USER_PROFILES = REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
USER_PROFILE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/user-profile-retirement-current/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public /api cutover.",
    "It does not prove non-user-profile Python router retirement.",
    "It does not prove conversations/profile-binding semantics outside this route family.",
    "It does not prove storage/artifact handoff.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Python retirement.",
]


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-user-profile-contract-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _route_row(public_route_family_fixture: dict[str, Any]) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == "/api/v1/user-profiles"
    )


def audit_python_user_profile_reference(
    *, router: str, schema: str, service: str, python_main: str
) -> dict[str, bool]:
    normalized_router = _normalize(router)
    normalized_schema = _normalize(schema)
    normalized_service = _normalize(service)
    normalized_main = _normalize(python_main)
    return {
        "python_router_kept_as_compatibility_reference": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/user-profiles", tags=["user-profiles"])',
            "async def create_profile(",
            "async def list_profiles(",
            "async def get_profile(",
            "async def update_profile(",
            "async def delete_profile(",
            "async def set_default(",
        ),
        "python_schema_keeps_constraints": _has_all(
            normalized_schema,
            "username: str = Field(..., min_length=1, max_length=100)",
            "username: str | None = Field(None, min_length=1, max_length=100)",
            "signature: str | None = Field(None, max_length=500)",
            "is_default: bool",
        ),
        "python_service_keeps_delete_guards_and_context_fallback": _has_all(
            normalized_service,
            "Cannot delete the default profile",
            "Cannot delete the last profile",
            "Cannot delete a profile bound to conversations",
            "Priority: explicit profile_id > user's default profile > fallback from User.username",
            '"username": uname',
        ),
        "python_main_unmounts_user_profile_router": (
            "app.include_router(user_profiles.router)" not in normalized_main
            and "user_profiles," not in python_main
        ),
    }


def audit_rust_user_profile_contracts(
    *,
    fixture: dict[str, Any],
    contracts_rs: str,
    public_user_profiles_rs: str,
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    stop_line = fixture.get("stop_line", "")
    return {
        "fixture_locks_response_constraints_and_guard_shape": fixture.get("constraints")
        == {"username_min_length": 1, "username_max_length": 100, "signature_max_length": 500}
        and fixture.get("delete_guards")
        == {
            "default_profile": "Cannot delete the default profile",
            "last_profile": "Cannot delete the last profile",
            "bound_conversation": "Cannot delete a profile bound to conversations",
            "not_found": "User profile not found",
        }
        and fixture.get("update_clear_optional_fields_request")
        == {"avatar_url": None, "persona": None, "signature": None, "birthday": None},
        "rust_contracts_match_fixture_and_stop_line": _has_all(
            contracts_rs,
            "pub struct UserProfileContracts",
            "pub fn user_profile_contracts() -> UserProfileContracts",
            "user_profile_contracts_match_shared_truth_source",
            "user_profile_contracts_lock_constraints_and_delete_guards",
            "Rust-owned route-family",
            "no mounted Python user-profile rollback target",
        )
        and _has_all(
            stop_line,
            "Rust-owned route-family",
            "no mounted Python user-profile rollback target",
            "broad /api cutover",
            "non-user-profile Python router retirement",
            "conversations/profile-binding semantics outside this route family",
            "storage/artifact handoff",
            "runtime/scheduler handoff",
            "Python retirement",
        ),
        "rust_public_handler_owns_user_profile_prefix": _has_all(
            public_user_profiles_rs,
            "pub async fn create_profile(",
            "pub async fn list_profiles(",
            "pub async fn update_profile(",
            "pub async fn delete_profile(",
            "pub async fn set_default(",
            "Cannot delete the default profile",
            "Cannot delete the last profile",
            "Cannot delete a profile bound to conversations",
        ),
        "rust_internal_endpoint_exposes_contract_only": _has_all(
            app_rs,
            "pub user_profile_contracts: UserProfileContracts",
            "user_profile_contracts: user_profile_contracts()",
            '"/_internal/user-profiles/contracts"',
            "Json(user_profile_contracts())",
        )
        and _has_all(
            lib_rs,
            "pub mod user_profile_contracts;",
            "UserProfileContracts",
            "user_profile_contracts",
        ),
    }


def audit_route_family_boundary(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    row = _route_row(public_route_family_fixture)
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_records_user_profiles_as_rust_owned_without_python_rollback": (
            row is not None
            and row["phase_f_batch"]
            == "user-profile route-family Rust-owned; Python user-profile rollback target retired"
            and row["phase_gate"].startswith("G025 user-profile route-family retirement gate")
            and row["python_router"]
            == "backend/app/routers/user_profiles.py (compatibility/reference only; not mounted)"
            and row["rust_public_surface"]
            == "rust/crates/api-shell/src/public_api/user_profiles.rs"
            and "GET/POST/PATCH/DELETE /api/v1/user-profiles* -> RUST_API_UPSTREAM"
            in row["gateway_surface"]
            and "broad location /api/ remains DEFAULT_API_UPSTREAM" in row["gateway_surface"]
            and row["traffic_owner"]
            == "Rust-owned route-family (RUST_API_UPSTREAM exact-prefix exception; no mounted Python user-profile rollback target)"
            and row["db_write_owner"]
            == "Rust public user-profile CRUD/default handlers; Python user_profiles router not mounted"
            and row["job_emitter_owner"] == "n/a"
            and row["scheduler_owner"] == "n/a"
            and row["storage_artifact_owner"] == "n/a"
            and row["rollback_target"].startswith("No Python user-profile rollback target")
            and row["readiness_mode"] == "route_family_retired_python_rollback"
            and row["route_owner_approval"] == "pending_external_approval_no_owner_movement"
            and row["job_semantics_approval"] == "not_applicable_no_job_owner_change"
            and row["storage_migration_approval"] == "not_applicable_no_storage_surface"
            and row["shadow_review_approval"] == "pending_external_approval_no_owner_movement"
            and row["cutover_ready"] is False
            and "Rust-owned user-profile CRUD/default route-family" in row["parity_status"]
            and "no mounted Python user-profile rollback target" in row["parity_status"]
            and "not broad /api cutover" in row["stop_line"]
            and "not Python retirement" in row["stop_line"]
        ),
        "manifest_records_user_profile_retirement_below_broad_cutover": _has_all(
            manifest,
            "`/api/v1/user-profiles` user profile CRUD/default | Rust-owned route-family (gateway prefix → Rust; no Python user-profile rollback target)",
            "Python app no longer mounts `backend/app/routers/user_profiles.py`",
            "restore a reviewed Python user-profile route target or approved user-profile service before rollback",
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into non-user-profile Python router retirement, conversations/profile-binding semantics outside this route family, storage/artifact handoff, runtime/scheduler handoff, broad `/api` cutover, or Python retirement",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## User profile route-family retirement current evidence")
    )
    command = "audit_backend_rust_user_profile_contract_truth.py"
    return {
        "readme_indexes_user_profile_retirement_nonclaim": _has_all(
            readme_addendum,
            command,
            "user-profile route-family is Rust-owned with no Python user-profile rollback target",
            "`backend/app/main.py` no longer mounts `user_profiles.router`",
            "not broad public `/api` cutover",
            "not non-user-profile Python router retirement",
            "not Python retirement",
        ),
        "verification_evidence_indexes_user_profile_retirement_nonclaim": _has_all(
            verification_section,
            command,
            "user_profile_contracts.json",
            "rust/crates/api-shell/src/user_profile_contracts.rs",
            "Rust-owned `/api/v1/user-profiles` CRUD/default route family",
            "no mounted Python user-profile rollback target",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove non-user-profile Python router retirement",
            "does **not** prove conversations/profile-binding semantics outside this route family",
            "does **not** prove storage/artifact handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def user_profile_current_summary_gates(
    user_profile_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not user_profile_summary:
        return {
            "user_profile_retirement_current_ready": False,
            "user_profile_route_family_ready": False,
            "user_profile_python_rollback_removed_ready": False,
            "user_profile_review_packet_ready": False,
            "user_profile_dependency_chain_ready": False,
            "user_profile_nonclaims_preserved": False,
        }

    route_family_ready = _evidence_ref_ready(
        user_profile_summary.get("user_profile_route_family")
    )
    rollback_removed_ready = _evidence_ref_ready(
        user_profile_summary.get("python_rollback_removed")
    )
    review_ready = _evidence_ref_ready(
        user_profile_summary.get("user_profile_review_signoff")
    )

    stop_line = user_profile_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("user_profile_retirement_ready") is True
        and stop_line.get("user_profile_route_family_owner_transfer_ready") is True
        and stop_line.get("user_profile_python_rollback_removed_ready") is True
        and stop_line.get("user_profile_review_signoff_ready") is True
    )

    non_claims = " ".join(user_profile_summary.get("non_claims", []))
    nonclaims_preserved = all(claim in non_claims for claim in REQUIRED_NON_CLAIMS)
    current_ready = (
        route_family_ready
        and rollback_removed_ready
        and review_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "user_profile_retirement_current_ready": current_ready,
        "user_profile_route_family_ready": route_family_ready,
        "user_profile_python_rollback_removed_ready": rollback_removed_ready,
        "user_profile_review_packet_ready": review_ready,
        "user_profile_dependency_chain_ready": dependency_ready,
        "user_profile_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    router: str,
    schema: str,
    service: str,
    fixture: dict[str, Any],
    contracts_rs: str,
    public_user_profiles_rs: str,
    app_rs: str,
    lib_rs: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    python_main: str = "",
    user_profile_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not python_main:
        python_main = _read(PYTHON_MAIN)
    python_checks = audit_python_user_profile_reference(
        router=router, schema=schema, service=service, python_main=python_main
    )
    rust_checks = audit_rust_user_profile_contracts(
        fixture=fixture,
        contracts_rs=contracts_rs,
        public_user_profiles_rs=public_user_profiles_rs,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    boundary_checks = audit_route_family_boundary(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    user_profile_current = user_profile_current_summary_gates(user_profile_summary)
    stop_line = {
        "python_user_profile_reference_ready": all(python_checks.values()),
        "rust_user_profile_contract_ready": all(rust_checks.values()),
        "route_family_boundary_ready": all(boundary_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["user_profile_contract_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "python_main": display_path(PYTHON_MAIN),
            "user_profiles_router": display_path(USER_PROFILES_ROUTER),
            "user_profile_schema": display_path(USER_PROFILE_SCHEMA),
            "user_profile_service": display_path(USER_PROFILE_SERVICE),
            "user_profile_fixture": display_path(USER_PROFILE_FIXTURE),
            "user_profile_contracts_rs": display_path(USER_PROFILE_CONTRACTS_RS),
            "rust_public_user_profiles": display_path(RUST_PUBLIC_USER_PROFILES),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "user_profile_current_summary": display_path(USER_PROFILE_CURRENT_SUMMARY),
        },
        "checks": {
            "python_user_profile_reference": python_checks,
            "rust_user_profile_contracts": rust_checks,
            "route_family_boundary": boundary_checks,
            "docs_index": docs_checks,
            "user_profile_current": user_profile_current,
        },
        "user_profile_current": user_profile_current,
        "stop_line": stop_line,
        "non_claims": [
            "It does not prove broad public /api cutover.",
            "It does not prove non-user-profile Python router retirement.",
            "It does not prove conversations/profile-binding semantics outside this route family.",
            "It does not prove storage/artifact handoff.",
            "It does not prove runtime/scheduler handoff.",
            "It does not prove approval/review closure.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "User profile route-family contract truth is explicit and executable for "
            "Rust-owned /api/v1/user-profiles CRUD/default with no mounted Python "
            "user-profile rollback target. It does not authorize broad public /api "
            "cutover, non-user-profile Python router retirement, conversations/profile-"
            "binding semantics outside this route family, storage/artifact handoff, "
            "runtime/scheduler handoff, approval/review closure, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit user-profile route-family retirement truth without widening public route ownership."
    )
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = build_summary(
        router=_read(USER_PROFILES_ROUTER),
        schema=_read(USER_PROFILE_SCHEMA),
        service=_read(USER_PROFILE_SERVICE),
        python_main=_read(PYTHON_MAIN),
        fixture=_read_json(USER_PROFILE_FIXTURE),
        contracts_rs=_read(USER_PROFILE_CONTRACTS_RS),
        public_user_profiles_rs=_read(RUST_PUBLIC_USER_PROFILES),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        user_profile_summary=_read_json_if_exists(USER_PROFILE_CURRENT_SUMMARY),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["user_profile_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
