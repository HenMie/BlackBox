#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current-materialized"
)
DEFAULT_CURRENT_SUMMARY_PATH = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current/summary.json"
)
DEFAULT_RUST_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current/rust-cleanup-retention-safety-summary.json"
)
RUNNER_SCRIPT = (
    REPO_ROOT / "scripts" / "run_backend_rust_cleanup_retention_safety_field_evidence.py"
)


def _load_runner_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_cleanup_retention_safety_field_evidence",
        RUNNER_SCRIPT,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {RUNNER_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _nonclaims_preserved(non_claims: list[str]) -> bool:
    joined = " ".join(non_claims)
    return (
        "This records Rust candidate cleanup-retention safety evidence only." in joined
        and "It does not disable Python cleanup." in joined
        and "It does not prove old-cleaner disablement." in joined
        and "It does not prove cleanup/storage/artifact handoff." in joined
        and "It does not prove broad /api cutover." in joined
        and (
            "It does not prove Phase 5 decommission." in joined
            or "It does not prove Phase 5 decommission or Python retirement." in joined
        )
        and (
            "It does not prove Python retirement." in joined
            or "It does not prove Phase 5 decommission or Python retirement." in joined
        )
    )


def build_summary(
    *,
    rust_summary: dict[str, Any],
    rust_summary_path: Path,
    artifact_dir: Path,
    current_summary_path: Path | None = None,
) -> dict[str, Any]:
    runner = _load_runner_module()
    if current_summary_path is None:
        current_summary_path = DEFAULT_CURRENT_SUMMARY_PATH
    log_path = artifact_dir / "commands.log"
    summary = runner.build_summary(
        rust_summary=rust_summary,
        rust_summary_path=rust_summary_path,
        current_summary_path=current_summary_path,
        artifact_dir=artifact_dir,
        log_path=log_path,
    )
    rust_non_claims = rust_summary.get("non_claims")
    if isinstance(rust_non_claims, list):
        summary["non_claims"] = list(rust_non_claims)
    checks = dict(summary.get("checks", {})) if isinstance(summary.get("checks"), dict) else {}
    stop_line = summary.get("stop_line")
    nonclaims_preserved = _nonclaims_preserved(list(summary.get("non_claims", [])))
    checks["nonclaims_preserved"] = nonclaims_preserved
    summary["checks"] = checks
    current_binding_ready = (
        isinstance(checks, dict)
        and isinstance(stop_line, dict)
        and stop_line.get("cleanup_retention_safety_field_evidence_ready") is True
        and bool(checks)
        and all(value is True for value in checks.values())
    )
    summary["current_binding_ready"] = current_binding_ready
    if current_binding_ready:
        summary["conclusion"] = (
            "Cleanup authority current evidence is source-bound as blocked current truth: "
            "the Rust cleanup-retention safety summary confirms removed-path confinement, "
            "same-user owner scope, and outside-scope skip-count evidence only, while old "
            "Python cleaner disablement, cleanup handoff, storage/artifact handoff, broad "
            "/api cutover, Phase 5 decommission, and Python retirement remain unproven."
        )
    else:
        summary["conclusion"] = (
            "Cleanup authority current evidence is still blocked current truth: "
            "the Rust cleanup-retention safety summary records executable filesystem-side "
            "safety observations only, and the current packet remains missing old Python "
            "cleaner disablement, cleanup handoff, storage/artifact handoff, broad /api "
            "cutover, Phase 5 decommission, or Python retirement proof."
        )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the cleanup-authority current packet from the existing Rust "
            "cleanup-retention safety summary without widening any handoff claims."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=DEFAULT_ARTIFACT_DIR,
        help=(
            "Artifact directory containing rust-cleanup-retention-safety-summary.json "
            "and the current summary output."
        ),
    )
    parser.add_argument(
        "--rust-summary-path",
        type=Path,
        default=DEFAULT_RUST_SUMMARY,
        help=(
            "Path to the existing Rust cleanup-retention safety summary that "
            "will be wrapped into cleanup-authority-current."
        ),
    )
    parser.add_argument(
        "--current-summary-path",
        type=Path,
        default=DEFAULT_CURRENT_SUMMARY_PATH,
        help=(
            "Path to write the source-bound cleanup-authority-current summary "
            "used by downstream audits."
        ),
    )
    args = parser.parse_args()

    artifact_dir = args.artifacts_dir if args.artifacts_dir.is_absolute() else (
        REPO_ROOT / args.artifacts_dir
    )
    artifact_dir = artifact_dir.resolve()
    rust_summary_path = args.rust_summary_path if args.rust_summary_path.is_absolute() else (
        REPO_ROOT / args.rust_summary_path
    )
    rust_summary_path = rust_summary_path.resolve()
    if not rust_summary_path.exists():
        raise FileNotFoundError(
            f"missing Rust cleanup-retention safety summary at {_display(rust_summary_path)}"
        )

    rust_summary = _read_json(rust_summary_path)
    summary = build_summary(
        rust_summary=rust_summary,
        rust_summary_path=rust_summary_path,
        artifact_dir=artifact_dir,
        current_summary_path=(
            args.current_summary_path
            if args.current_summary_path.is_absolute()
            else (REPO_ROOT / args.current_summary_path)
        ).resolve(),
    )
    summary_path = artifact_dir / "summary.json"
    _write_json(summary_path, summary)
    current_summary_path = (
        args.current_summary_path
        if args.current_summary_path.is_absolute()
        else (REPO_ROOT / args.current_summary_path)
    ).resolve()
    _write_json(current_summary_path, summary)

    print(f"[cleanup-authority-current] wrote {_display(summary_path)}")
    print(f"[cleanup-authority-current] refreshed {_display(current_summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
