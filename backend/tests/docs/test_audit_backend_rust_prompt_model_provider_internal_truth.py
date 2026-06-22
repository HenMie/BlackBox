from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_prompt_model_provider_internal_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_prompt_model_provider_internal_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_prompt_model_provider_internal_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "prompt_model_provider_internal_truth_ready": True,
    }
    assert "prompt/model/provider internal-helper truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["prompt_model_provider_internal_current"] == {
        "prompt_model_provider_internal_current_ready": False,
        "internal_helper_boundary_ready": False,
        "storage_blocker_decomposition_ready": False,
        "pending_signoff_boundary_ready": False,
        "prompt_model_provider_dependency_chain_ready": False,
        "prompt_model_provider_nonclaims_preserved": False,
    }


def _prompt_model_provider_internal_summary(
    *,
    internal_helper_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "internal_helper_boundary": internal_helper_boundary
        or {
            "ready": True,
            "evidence_ref": (
                "prompt-model-provider-internal/internal-helper-boundary.json"
            ),
        },
        "storage_blocker_decomposition": {
            "ready": True,
            "evidence_ref": (
                "prompt-model-provider-internal/storage-blocker-decomposition.json"
            ),
        },
        "pending_signoff_boundary": {
            "ready": True,
            "evidence_ref": (
                "prompt-model-provider-internal/pending-signoff-boundary.json"
            ),
        },
        "stop_line": stop_line
        or {
            "prompt_model_provider_internal_truth_ready": True,
            "provider_model_prompt_contract_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_storage_signoff_pending": True,
        },
        "non_claims": non_claims
        or [
            (
                "It does not prove public provider credential CRUD/official-validation "
                "exception into provider/model/prompt/settings full cutover."
            ),
            "It does not prove admin/settings route ownership transfer.",
            "It does not prove route-owner / storage sign-off row closure.",
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_prompt_model_provider_internal_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        prompt_model_provider_summary=_prompt_model_provider_internal_summary(),
    )

    assert summary["prompt_model_provider_internal_current"] == {
        "prompt_model_provider_internal_current_ready": True,
        "internal_helper_boundary_ready": True,
        "storage_blocker_decomposition_ready": True,
        "pending_signoff_boundary_ready": True,
        "prompt_model_provider_dependency_chain_ready": True,
        "prompt_model_provider_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is True


def test_prompt_model_provider_internal_summary_rejects_missing_evidence():
    module = _load_module()
    summary = _summary(
        module,
        prompt_model_provider_summary=_prompt_model_provider_internal_summary(
            internal_helper_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["prompt_model_provider_internal_current"][
        "internal_helper_boundary_ready"
    ] is False
    assert summary["prompt_model_provider_internal_current"][
        "prompt_model_provider_internal_current_ready"
    ] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is True


def test_prompt_model_provider_internal_summary_rejects_missing_dependency():
    module = _load_module()
    summary = _summary(
        module,
        prompt_model_provider_summary=_prompt_model_provider_internal_summary(
            stop_line={
                "prompt_model_provider_internal_truth_ready": True,
                "provider_model_prompt_contract_truth_ready": True,
                "storage_artifact_blocker_truth_ready": False,
                "route_owner_storage_signoff_pending": True,
            },
        ),
    )

    assert summary["prompt_model_provider_internal_current"][
        "prompt_model_provider_dependency_chain_ready"
    ] is False
    assert summary["prompt_model_provider_internal_current"][
        "prompt_model_provider_internal_current_ready"
    ] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is True


def test_prompt_model_provider_internal_summary_rejects_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        prompt_model_provider_summary=_prompt_model_provider_internal_summary(
            non_claims=[
                (
                    "Prompt/model/provider internal evidence proves broad public "
                    "/api cutover and storage/artifact ownership handoff."
                )
            ],
        ),
    )

    assert summary["prompt_model_provider_internal_current"][
        "prompt_model_provider_nonclaims_preserved"
    ] is False
    assert summary["prompt_model_provider_internal_current"][
        "prompt_model_provider_internal_current_ready"
    ] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is True


def test_route_owner_manifest_missing_rust_owned_provider_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/providers/credentials` provider credential CRUD + official validation | Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target) | production provider/model/prompt/settings route-family retirement | Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted | n/a | n/a | n/a | n/a |",
            "| `/api/v1/providers/credentials` provider credential CRUD + official validation | Rust | production | Rust | n/a | n/a | n/a | n/a |",
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_phase5_missing_narrow_candidate_write_stop_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Rust owns the reviewed internal candidate-write route surface and `backend/app/main.py` no longer mounts `internal_candidate_write.router`; rollback now requires a reviewed Python remount or approved internal candidate-write service, while public route/runtime residuals remain bounded outside this internal helper cut",
            "Rust already owns the full public route and runtime",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker remains summarized at a high level.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_readme_missing_internal_helper_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = """- The prompt/model/provider internal-helper truth audit is **not** public
  provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models`
  full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership transfer,
  **not** route-owner / storage sign-off row closure, **not** broad public `/api`
  cutover, **not** storage/artifact ownership handoff, and **not** Python retirement."""
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            target,
            "- The prompt/model/provider internal-helper truth audit is provider progress.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_readme_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = """- The prompt/model/provider internal-helper truth audit is **not** public
  provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models`
  full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership transfer,
  **not** route-owner / storage sign-off row closure, **not** broad public `/api`
  cutover, **not** storage/artifact ownership handoff, and **not** Python retirement."""
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            target,
            """- The prompt/model/provider internal-helper truth audit is **not** public
  provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover, **not** public `/api/v1/prompts`,
  `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models`
  full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception, **not** admin/settings route ownership transfer,
  **not** broad public `/api` cutover, and **not** Python retirement.""",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "internal helper / control-plane truth only beneath the executable\n   storage/artifact blocker decomposition and the still-pending route-owner /\n   storage sign-off row rather than drifting into public route ownership\n   transfer, admin/settings cutover, storage/artifact ownership handoff, or\n   Python-retirement claims.",
            "internal helper / control-plane truth only.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_readme_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "storage/artifact blocker decomposition and the still-pending route-owner /\n   storage sign-off row",
            "storage/artifact blocker decomposition and the follow-up row",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_verification_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "- it does **not** prove Python retirement",
        "- it does **not** prove internal helper movement",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_verification_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "decomposition while the route-owner / storage sign-off row remains pending-state\nrepo truth.",
        "decomposition.",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "still keep the prompt/model/provider Rust anchors grounded as internal helper\n/ control-plane only beneath the executable storage/artifact blocker\ndecomposition while the route-owner / storage sign-off row remains pending-state\nrepo truth.",
        "still keep the prompt/model/provider Rust anchors grounded as internal helper only.",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_verification_missing_pending_signoff_row_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "- it does **not** prove route-owner / storage sign-off row closure\n",
        "",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False


def test_verification_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## Prompt/model/provider internal-helper truth audit

Run
`python3 scripts/audit_backend_rust_prompt_model_provider_internal_truth.py --artifacts-dir .omx/artifacts/prompt-model-provider-internal-truth-audit`
to confirm `route-owner-manifest-v0.md`,
`phase5-decommission-blockers-20260329.md`, and the README execution addendum
still keep the prompt/model/provider Rust anchors grounded as internal helper
/ control-plane only beneath the executable storage/artifact blocker
decomposition while the route-owner / storage sign-off row remains pending-state
repo truth.

This verification maps prompt/model/provider internal-helper truth only:

- it does **not** prove public provider credential CRUD/official-validation exception into provider/model/prompt/settings full cutover
- it does **not** prove public `/api/v1/prompts`, `/api/v1/prompt-schemes`, or `/api/v1/model-presets`/`/api/v1/settings/models` full cutover beyond public model-preset CRUD/validation, model/settings GET/OPTIONS reads, and settings assignment PATCH exception
- it does **not** prove admin/settings route ownership transfer
- it does **not** prove route-owner / storage sign-off row closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "- it does **not** prove storage/artifact ownership handoff\n",
        "",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["prompt_model_provider_internal_truth_ready"] is False
