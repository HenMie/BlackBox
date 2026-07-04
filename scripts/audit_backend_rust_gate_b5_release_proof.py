#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
DEPLOY_SPLIT_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
PUBLISHED_RELEASE_AUDIT = (
    REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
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
        / f"backend-rust-gate-b5-release-proof-audit-{now_utc_compact()}"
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


def _safe_section(markdown: str, heading: str) -> str:
    try:
        return _section(markdown, heading)
    except ValueError:
        return ""


def audit_readme(content: str) -> dict[str, bool]:
    gate_b5 = _normalize(_safe_section(content, "## Current Gate B.5 deploy split status"))
    return {
        "indexes_gate_b5_release_proof": _has_all(
            gate_b5,
            "`deploy-unit-restart-drill-20260331.md`",
            "`published-release-image-audit-20260401.md`",
            "executed local distinct-image rollback artifact",
            "`audit_backend_rust_gate_b5_release_proof.py`",
        ),
        "keeps_gate_b5_stop_line_truthful": _has_all(
            gate_b5,
            "published release rollback pair plus a recorded auth-lane published-image rollback artifact",
            "without upgrading broader route ownership claims",
            "This Gate B.5 release-proof audit is **not**",
            "published-tag rollback rehearsal",
            "broad public `/api` cutover",
            "Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    gate_b5 = _safe_section(content, "## Gate B.5 release-proof verification")
    normalized = _normalize(gate_b5)
    return {
        "tracks_gate_b5_commands": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_published_release_images.py",
            "--release-tag v0.2.9",
            "--release-tag v0.2.11",
            "python3 scripts/audit_backend_rust_gate_b5_release_proof.py --artifacts-dir .omx/artifacts/gate-b5-release-proof-audit",
            "docs/backend-rust/deploy-unit-restart-drill-20260331.md",
            "docs/backend-rust/published-release-image-audit-20260401.md",
        ),
        "keeps_gate_b5_stop_line_truthful": _has_all(
            normalized,
            "does **not** prove a published-tag rollback rehearsal",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
            "published release pair is ready and recorded for the auth-lane trio only",
        ),
    }


def audit_deploy_split_review(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "records_local_distinct_image_proof": _has_all(
            normalized,
            "executed local distinct-image",
            "auth-lane rollback artifact",
            "image_tag_rollback_proof",
        ),
        "keeps_published_tag_stop_line_truthful": _has_all(
            normalized,
            "published-release-image-audit-20260401.md",
            "split-runtime publication shape applies",
            "v0.2.9` → `v0.2.11`",
            "still falls short of a published-tag rollback rehearsal across two distinct released versions",
        ),
    }


def audit_published_release_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "records_release_shape_truth": _has_all(
            normalized,
            "published_release_evidence_present = true",
            "published_image_manifests_present = true",
            "requested_runtime_publication_compatible = true",
            "published_tag_rollback_ready = true",
        ),
        "keeps_release_audit_stop_line_truthful": _has_all(
            normalized,
            "does **not** prove: - a published-tag rollback drill across two distinct released versions",
            "truthful split-runtime published baseline/rollback pair:",
            "`v0.2.9` → `v0.2.11`",
            "Gate B.5 still does **not** have:",
            "broad public `/api` cutover proof",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_gate_b5_release_blocker": _has_all(
            normalized,
            "docs/backend-rust/deploy-split-review.md",
            "docs/backend-rust/deploy-unit-restart-drill-20260331.md",
            "docs/backend-rust/published-release-image-audit-20260401.md",
        ),
        "keeps_gate_b5_blocker_truthful": _has_all(
            normalized,
            "split-runtime restart confidence plus narrow internal-lane rollback confidence",
            "published auth-lane rollback proof is now closed for the reviewed trio",
            "still not route-owner approval, storage/artifact handoff, or Python shutdown proof",
            "broad public `/api` ingress is Rust-default current truth",
            "artifact-worker lanes now also have their own truthful published baseline / rollback pair via `v0.2.12` / `v0.2.13`",
            "still does not prove shipped-path write ownership, Python stop-writing, or real-handoff rollback discoverability",
            "broader expansion remains unapproved because storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open",
        )
        and not _has_all(
            normalized,
            "broader expansion remains unapproved because broad public route families, runtime/scheduler ownership, storage/artifact ownership",
        )
        and not _has_all(
            normalized,
            "published auth-lane rollback proof is now closed for the reviewed trio",
            "still not broad public cutover or Python shutdown proof",
        ),
    }


def build_summary(
    *,
    backend_rust_readme: str,
    verification_evidence: str,
    deploy_split_review: str,
    published_release_audit: str,
    phase5_blockers: str,
) -> dict[str, Any]:
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    deploy_review = audit_deploy_split_review(deploy_split_review)
    published_release = audit_published_release_doc(published_release_audit)
    blockers = audit_phase5_blockers(phase5_blockers)

    stop_line = {
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "deploy_split_review_ready": all(deploy_review.values()),
        "published_release_doc_ready": all(published_release.values()),
        "phase5_blockers_ready": all(blockers.values()),
    }
    stop_line["gate_b5_release_proof_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "gate_b5_release_proof_ready" and not ok
    ]
    if stop_line["gate_b5_release_proof_ready"]:
        conclusion = (
            "Gate B.5 repo-side release-proof evidence is now explicit and "
            "executable across the deploy review, README, verification map, "
            "published-release audit, and Phase 5 blocker matrix. Gate B.5 "
            "published auth-lane rollback proof is now closed via the truthful "
            "split-runtime pair `v0.2.9` → `v0.2.11` plus the recorded "
            "published-image trio rollback artifact, while broad public `/api` "
            "ingress is Rust-default current truth and route-owner approval, "
            "storage/artifact handoff, shipped-path write/stop-writing proof, "
            "real-handoff rollback proof, approval/review closure, Phase 5 "
            "decommission, and Python retirement remain outside scope."
        )
    else:
        conclusion = (
            "Gate B.5 release-proof docs still drift across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "deploy_split_review": display_path(DEPLOY_SPLIT_REVIEW),
            "published_release_audit": display_path(PUBLISHED_RELEASE_AUDIT),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
        },
        "checks": {
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "deploy_split_review": deploy_review,
            "published_release_audit": published_release,
            "phase5_blockers": blockers,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Gate B.5 release-proof docs stay executable and "
            "truthful across summary, review, and blocker artifacts."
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
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        deploy_split_review=_read(DEPLOY_SPLIT_REVIEW),
        published_release_audit=_read(PUBLISHED_RELEASE_AUDIT),
        phase5_blockers=_read(PHASE5_BLOCKERS),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[gate-b5-release-proof-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["gate_b5_release_proof_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
