#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PROMPT_MODEL_PROVIDER_INTERNAL_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/prompt-model-provider-internal-current/summary.json"
)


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
        / f"backend-rust-prompt-model-provider-internal-truth-{now_utc_compact()}"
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
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)

    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1

    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    rows = _table_rows(content, "## Domain manifest v0")
    providers_row = next(
        (
            row
            for row in rows
            if "/api/v1/providers/credentials" in row["Route prefix / domain"]
            and "provider credential CRUD + official validation"
            in row["Route prefix / domain"]
        ),
        None,
    )
    prompts_row = next(
        (
            row
            for row in rows
            if "/api/v1/prompts/variables" in row["Route prefix / domain"]
            and "/api/v1/prompt-schemes" in row["Route prefix / domain"]
        ),
        None,
    )
    model_settings_row = next(
        (
            row
            for row in rows
            if "/api/v1/model-presets" in row["Route prefix / domain"]
            and "/api/v1/settings/models" in row["Route prefix / domain"]
        ),
        None,
    )
    return {
        "keeps_provider_route_family_retired_to_rust": bool(providers_row)
        and _has_all(
            providers_row["Traffic owner"],
            "Rust-owned route-family",
            "no mounted Python provider/model/prompt/settings rollback target",
        )
        and _has_all(
            providers_row["Traffic mode"],
            "production provider/model/prompt/settings route-family retirement",
        )
        and _has_all(
            providers_row["DB write owner"],
            "Rust public provider credential create/delete/is_valid status writes",
            "Python providers router not mounted",
        )
        and providers_row["Rollback target"] == "n/a"
        and _has_all(
            providers_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "rust/crates/api-shell/src/public_api/providers.rs::list_credentials",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "Python FastAPI has no mounted Python provider/model/prompt/settings rollback target",
            "no longer imports or includes `backend/app/routers/providers.py`",
            "Rollback: No Python provider/model/prompt/settings rollback target",
        ),
        "keeps_prompt_catalog_route_family_retired_to_rust": bool(prompts_row)
        and _has_all(
            prompts_row["Traffic owner"],
            "Rust-owned route-family",
            "no mounted Python provider/model/prompt/settings rollback target",
        )
        and _has_all(
            prompts_row["Traffic mode"],
            "production provider/model/prompt/settings route-family retirement",
        )
        and _has_all(
            prompts_row["DB write owner"],
            "Rust public prompt template/block/scheme handlers",
            "Python prompts and prompt_schemes routers not mounted",
        )
        and prompts_row["Rollback target"] == "n/a"
        and _has_all(
            prompts_row["Evidence"],
            "GET/OPTIONS /api/v1/prompts/variables",
            "POST/OPTIONS /api/v1/prompts/render-preview",
            "GET/POST/OPTIONS /api/v1/prompts/templates",
            "GET/POST/OPTIONS /api/v1/prompt-schemes",
            "rust/crates/api-shell/src/public_api/prompts.rs::list_variables",
            "rust/crates/api-shell/src/prompt_variable_catalog.rs",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "no longer imports or includes `backend/app/routers/prompts.py` or `backend/app/routers/prompt_schemes.py`",
            "Rollback: No Python provider/model/prompt/settings rollback target",
        ),
        "keeps_model_settings_route_family_retired_to_rust": bool(model_settings_row)
        and _has_all(
            model_settings_row["Traffic owner"],
            "Rust-owned route-family",
            "no mounted Python provider/model/prompt/settings rollback target",
        )
        and _has_all(
            model_settings_row["Traffic mode"],
            "production provider/model/prompt/settings route-family retirement",
        )
        and _has_all(
            model_settings_row["DB write owner"],
            "Rust public model-preset create/update/delete",
            "Python model_presets and model_config routers not mounted",
            "admin model-preset/task-default ownership remains separate",
        )
        and model_settings_row["Rollback target"] == "n/a"
        and _has_all(
            model_settings_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/model-presets",
            "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate",
            "GET/OPTIONS /api/v1/settings/models",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "rust/crates/api-shell/src/public_api/prompts.rs::list_model_presets",
            "admin model-preset CRUD/validate/decrypt and admin task-default ownership remain tracked on the admin surface",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "no longer imports or includes `backend/app/routers/model_presets.py` or `backend/app/routers/model_config.py`",
            "Rollback: No Python provider/model/prompt/settings rollback target",
        ),
        "keeps_provider_model_prompt_retirement_bounded": _has_all(
            normalized,
            "`/api/v1/providers/credentials` provider credential CRUD + official validation | Rust-owned route-family",
            "`/api/v1/prompts/variables`, `/api/v1/prompts/templates`, `/api/v1/prompts/render-preview`, and `/api/v1/prompt-schemes` prompt catalogs/writes | Rust-owned route-family",
            "`/api/v1/model-presets` and `/api/v1/settings/models` read/write/validation/assignment model-settings catalog | Rust-owned route-family",
            "No Python provider/model/prompt/settings rollback target",
            "do not use broad `/api` fallback",
            "admin model-preset/admin task-default widening",
            "scheduler/runtime handoff",
            "approval/review closure",
            "Python retirement",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    rows = _table_rows(content, "## Current blocker matrix")
    candidate_row = next(
        row
        for row in rows
        if row["Blocker"] == "Candidate-write routing is still narrow and hybrid"
    )
    return {
        "keeps_candidate_write_narrow": _has_all(
            candidate_row["Current ownership truth"],
            "Rust owns the reviewed internal candidate-write route surface",
            "`backend/app/main.py` no longer mounts `internal_candidate_write.router`",
            "rollback now requires a reviewed Python remount or approved internal candidate-write service",
            "public route/runtime residuals remain bounded outside this internal helper cut",
        ) and _has_all(
            candidate_row["Exact repo evidence"],
            "`backend/app/main.py`",
            "`backend/app/routers/internal_candidate_write.py`",
            "`backend/app/services/rust_candidate_write.py`",
            "`rust/crates/api-shell/src/app.rs`",
            "`rust/crates/api-shell/src/runtime_domain_ownership.rs`",
            "`docs/backend-rust/route-owner-manifest-v0.md`",
        ),
        "keeps_prompt_model_provider_helpers_out_of_retirement_claims": _has_all(
            normalized,
            "The current code proves a narrow internal helper cut, not full-route or full-runtime replacement",
            "Broad public `/api` ingress and source-bound runtime/scheduler ownership no longer block Phase 5 readiness",
            "storage/artifact ownership, approval/review closure, Rust-only production verification, and Python retirement remain blocked by current repo truth.",
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
        ),
        "keeps_internal_helper_lane_below_storage_artifact_blocker_truth": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    latest_phase3 = _normalize(_section(content, "## Latest Phase 3 candidate-write status"))
    return {
        "indexes_internal_helper_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_prompt_model_provider_internal_truth.py`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "internal helper / control-plane truth only beneath the executable storage/artifact blocker decomposition and the still-pending route-owner / storage sign-off row rather than drifting into public route ownership transfer, admin/settings cutover, storage/artifact ownership handoff, or Python-retirement claims.",
        ),
        "keeps_phase3_status_narrow": _has_all(
            latest_phase3,
            "Current ownership is still hybrid:",
            "Python follow-up task now owns only `auto_filling` + final result shaping",
        ),
        "keeps_nonclaims_explicit": _has_all(
            normalized,
            "The prompt/model/provider internal-helper truth audit is **not** public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership transfer, **not** route-owner / storage sign-off row closure, **not** broad public `/api` cutover, **not** storage/artifact ownership handoff, and **not** Python retirement.",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Prompt/model/provider internal-helper truth audit")
    normalized = _normalize(section)
    return {
        "indexes_truth_audit_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "README execution addendum",
            "still keep the prompt/model/provider Rust anchors grounded as internal helper / control-plane only beneath the executable storage/artifact blocker decomposition while the route-owner / storage sign-off row remains pending-state repo truth.",
        ),
        "keeps_stop_line_truthful": _has_all(
            section,
            "does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover",
            "does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception",
            "does **not** prove admin/settings route ownership transfer",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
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


def prompt_model_provider_internal_current_summary_gates(
    prompt_model_provider_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not prompt_model_provider_summary:
        return {
            "prompt_model_provider_internal_current_ready": False,
            "internal_helper_boundary_ready": False,
            "storage_blocker_decomposition_ready": False,
            "pending_signoff_boundary_ready": False,
            "prompt_model_provider_dependency_chain_ready": False,
            "prompt_model_provider_nonclaims_preserved": False,
        }

    internal_helper_ready = _evidence_ref_ready(
        prompt_model_provider_summary.get("internal_helper_boundary")
    )
    storage_decomposition_ready = _evidence_ref_ready(
        prompt_model_provider_summary.get("storage_blocker_decomposition")
    )
    pending_signoff_ready = _evidence_ref_ready(
        prompt_model_provider_summary.get("pending_signoff_boundary")
    )

    stop_line = prompt_model_provider_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("prompt_model_provider_internal_truth_ready") is True
        and stop_line.get("provider_model_prompt_contract_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_storage_signoff_pending") is True
    )

    non_claims = " ".join(prompt_model_provider_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover."
        in non_claims
        and "It does not prove admin/settings route ownership transfer." in non_claims
        and "It does not prove route-owner / storage sign-off row closure."
        in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        internal_helper_ready
        and storage_decomposition_ready
        and pending_signoff_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "prompt_model_provider_internal_current_ready": current_ready,
        "internal_helper_boundary_ready": internal_helper_ready,
        "storage_blocker_decomposition_ready": storage_decomposition_ready,
        "pending_signoff_boundary_ready": pending_signoff_ready,
        "prompt_model_provider_dependency_chain_ready": dependency_ready,
        "prompt_model_provider_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    prompt_model_provider_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    prompt_model_provider_current = (
        prompt_model_provider_internal_current_summary_gates(
            prompt_model_provider_summary
        )
    )

    stop_line = {
        "route_owner_manifest_ready": all(manifest.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["prompt_model_provider_internal_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "prompt_model_provider_internal_truth_ready" and not ok
    ]
    if stop_line["prompt_model_provider_internal_truth_ready"]:
        conclusion = (
            "Prompt/model/provider internal-helper truth is now explicit and executable "
            "across the route-owner manifest, Phase 5 blocker matrix, README index, "
            "and verification map. The repo keeps this lane narrow: Rust owns reviewed "
            "internal helper/control-plane contracts plus the retired provider/model/prompt/settings route-family rows while the Phase 5 blocker matrix "
            "still points back to executable storage/artifact blocker decomposition "
            "while the route-owner / storage sign-off row stays pending-state repo truth "
            "rather than implied handoff readiness. Admin/settings ownership transfer, route-owner / storage sign-off "
            "closure, broad public `/api` cutover, storage/artifact ownership handoff, "
            "and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Prompt/model/provider internal-helper truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "prompt_model_provider_internal_current_summary": display_path(
                PROMPT_MODEL_PROVIDER_INTERNAL_CURRENT_SUMMARY
            ),
        },
        "route_owner_manifest": manifest,
        "phase5_blockers": phase5,
        "readme": readme,
        "verification_evidence": verification,
        "prompt_model_provider_internal_current": prompt_model_provider_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether prompt/model/provider internal helper truth remains explicit "
            "and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        prompt_model_provider_summary=_read_json_if_exists(
            PROMPT_MODEL_PROVIDER_INTERNAL_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[prompt-model-provider-internal-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["prompt_model_provider_internal_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
