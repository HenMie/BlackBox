#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RESTORE_WORKER_REPO_TARGET_LIVE_PROBE = (
    REPO_ROOT / ".omx/artifacts/restore-worker-repo-target-live-probe/summary.json"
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
        / f"backend-rust-restore-worker-repo-target-probe-truth-{now_utc_compact()}"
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
    return json.loads(path.read_text())


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _snippet(src: str, start: str, end: str) -> str:
    s = src.find(start)
    if s == -1:
        return ""
    e = src.find(end, s + len(start))
    return src[s : e if e != -1 else None]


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


def audit_repo_target_runtime_shape(
    *, dockerfile: str, docker_compose: str, docker_entrypoint: str
) -> dict[str, bool]:
    dockerfile_norm = _normalize(dockerfile)
    restore_service = _normalize(
        _snippet(
            docker_compose,
            "  blackbox-rust-restore-worker:",
            "  blackbox-rust-maintenance-worker:",
        )
    )
    entrypoint = _normalize(docker_entrypoint)
    return {
        "dockerfile_declares_restore_worker_runtime_target": _has_all(
            dockerfile_norm,
            "ARG RUST_BUILDER_IMAGE=rust:1.90-slim",
            "FROM ${RUST_BUILDER_IMAGE} AS rust-builder",
            "FROM runtime-base AS rust-restore-worker-runtime",
            'LABEL io.blackbox.runtime-unit="rust-restore-worker"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-restore-worker",
        ),
        "compose_uses_restore_worker_build_target_and_image_knob": _has_all(
            restore_service,
            "blackbox-rust-restore-worker:",
            "target: ${BLACKBOX_RUST_RESTORE_WORKER_BUILD_TARGET:-rust-restore-worker-runtime}",
            "image: ${BLACKBOX_RUST_RESTORE_WORKER_IMAGE:-chouann/blackbox-rust-restore-worker:${BLACKBOX_VERSION:-latest}}",
            "BLACKBOX_RUNTIME_ROLE: rust-restore-worker",
            "RUST_RUNTIME_MODE: ${RUST_RUNTIME_MODE:-candidate_write}",
            "BLACKBOX_RUST_ROLE=restore-worker",
        ),
        "entrypoint_maps_runtime_role_to_restore_worker_binary_role": _has_all(
            entrypoint,
            "run_rust_restore_worker()",
            'export BLACKBOX_RUST_ROLE="restore-worker"',
            'export STORAGE_PATH="${STORAGE_PATH:-/app/backend/storage}"',
            'export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"',
            "rust-restore-worker)",
            "run_rust_restore_worker",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore worker repo-target build probe")
    )
    expected_build_command = (
        "docker build --build-arg RUST_BUILDER_IMAGE=rust:1.90-slim "
        "--target rust-restore-worker-runtime -t "
        "local/blackbox-rust-restore-worker:repo-target-probe ."
    )
    expected_metadata_command = "docker manifest inspect rust:1.90-slim"
    expected_drill_command = (
        "blackbox-rust-restore-worker=local/blackbox-rust-restore-worker:repo-target-probe"
    )
    expected_runner_command = (
        "python3 scripts/run_backend_rust_restore_worker_repo_target_probe.py "
        "--artifacts-dir .omx/artifacts/restore-worker-repo-target-live-probe"
    )
    return {
        "readme_records_repo_target_build_probe_blocker_without_handoff_claim": _has_all(
            readme_section,
            "`audit_backend_rust_restore_worker_repo_target_probe_truth.py`",
            "`run_backend_rust_restore_worker_repo_target_probe.py`",
            expected_runner_command,
            expected_metadata_command,
            expected_build_command,
            expected_drill_command,
            "`rust:1.90-slim`",
            "`registry-1.docker.io`",
            "`Client.Timeout exceeded while awaiting headers`",
            "`rust_builder_registry_metadata_ready=false`",
            "`repo_target_build_ready=false`",
            "`official_restore_worker_image_proof_ready=false`",
            "not restore runtime handoff",
            "not storage/artifact handoff",
            "not Python retirement",
        ),
        "verification_records_repo_target_commands_failure_and_nonclaims": _has_all(
            evidence_section,
            expected_runner_command,
            expected_metadata_command,
            expected_build_command,
            expected_drill_command,
            "Docker build was skipped",
            "registry-1.docker.io",
            "Client.Timeout exceeded while awaiting headers",
            "repo_target_runtime_shape_ready",
            "repo_target_build_probe_recorded",
            "rust_builder_registry_metadata_ready",
            "repo_target_build_ready",
            "official_restore_worker_image_proof_ready",
            "restore_runtime_handoff_ready",
            "storage_artifact_handoff_ready",
            "python_retirement_ready",
            "does **not** prove the repo Dockerfile restore-worker image target",
            "does **not** prove restore runtime handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def repo_target_live_probe_gates(
    repo_target_live_probe_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not repo_target_live_probe_summary:
        return {
            "rust_builder_registry_metadata_ready": False,
            "repo_target_build_ready": False,
            "repo_target_live_handoff_ready": False,
            "official_restore_worker_image_proof_ready": False,
            "repo_target_live_probe_nonclaims_preserved": False,
        }

    stop_line = repo_target_live_probe_summary.get("stop_line", {})
    non_claims = " ".join(repo_target_live_probe_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not execute restore/import work." in non_claims
        and "It does not prove restore/import status closeout handoff." in non_claims
        and "It does not prove rollback after Rust restore effects." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    return {
        "rust_builder_registry_metadata_ready": bool(
            stop_line.get("rust_builder_registry_metadata_ready") is True
            and nonclaims_preserved
        ),
        "repo_target_build_ready": bool(
            stop_line.get("repo_target_build_ready") is True and nonclaims_preserved
        ),
        "repo_target_live_handoff_ready": bool(
            stop_line.get("repo_target_live_probe_ready") is True
            and nonclaims_preserved
        ),
        "official_restore_worker_image_proof_ready": bool(
            stop_line.get("official_restore_worker_image_proof_ready") is True
            and nonclaims_preserved
        ),
        "repo_target_live_probe_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    dockerfile: str,
    docker_compose: str,
    docker_entrypoint: str,
    backend_rust_readme: str,
    verification_evidence: str,
    repo_target_live_probe_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    runtime_shape = audit_repo_target_runtime_shape(
        dockerfile=dockerfile,
        docker_compose=docker_compose,
        docker_entrypoint=docker_entrypoint,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_probe = repo_target_live_probe_gates(repo_target_live_probe_summary)

    repo_target_runtime_shape_ready = all(runtime_shape.values())
    repo_target_build_probe_recorded = all(docs.values())
    stop_line = {
        "repo_target_runtime_shape_ready": repo_target_runtime_shape_ready,
        "repo_target_build_probe_recorded": repo_target_build_probe_recorded,
        "restore_worker_repo_target_probe_truth_ready": (
            repo_target_runtime_shape_ready and repo_target_build_probe_recorded
        ),
        "rust_builder_registry_metadata_ready": live_probe[
            "rust_builder_registry_metadata_ready"
        ],
        "repo_target_build_ready": live_probe["repo_target_build_ready"],
        "repo_target_live_handoff_ready": live_probe["repo_target_live_handoff_ready"],
        "official_restore_worker_image_proof_ready": live_probe[
            "official_restore_worker_image_proof_ready"
        ],
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }

    if stop_line["official_restore_worker_image_proof_ready"]:
        conclusion = (
            "Restore worker repo-target probe truth is explicit and the current "
            "repo-target live probe summary satisfies the official restore-worker "
            "image proof: Docker resolved the Rust builder metadata, built the "
            "rust-restore-worker-runtime target, selected that image in the tmp "
            "drill stack, and observed the restore handoff runtime probe. This "
            "closes only the official restore-worker image proof; restore runtime "
            "handoff, storage/artifact handoff, broad public /api cutover, and "
            "Python retirement remain false until restore execution, status "
            "closeout, rollback-after-effects, and storage sign-off evidence exist."
        )
    elif stop_line["restore_worker_repo_target_probe_truth_ready"]:
        conclusion = (
            "Restore worker repo-target probe truth is explicit: the repo declares "
            "a rust-restore-worker-runtime Docker target and compose/entrypoint "
            "runtime shape, and the repo-target build/live probe now has an "
            "executable runner, but the latest repo-target build/live drill is "
            "blocked before Docker build by Docker Hub rust:1.90-slim metadata "
            "timeout. This records registry metadata readiness, repo-target build, "
            "and the official repo-target image proof as false rather than "
            "widening the local wrapper-image live probe into restore runtime "
            "handoff."
        )
    else:
        failing = [
            name
            for name, ok in {
                "repo_target_runtime_shape_ready": repo_target_runtime_shape_ready,
                "repo_target_build_probe_recorded": repo_target_build_probe_recorded,
            }.items()
            if not ok
        ]
        conclusion = (
            "Restore worker repo-target probe truth still drifts across required "
            "repo artifacts: " + ", ".join(failing) + "."
        )

    return {
        "files": {
            "dockerfile": display_path(DOCKERFILE),
            "docker_compose": display_path(DOCKER_COMPOSE),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "restore_worker_repo_target_live_probe": display_path(
                RESTORE_WORKER_REPO_TARGET_LIVE_PROBE
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "repo_target_runtime_shape": runtime_shape,
            "repo_target_live_probe": live_probe,
            "docs": docs,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit repo-native restore-worker Docker target proof status without "
            "claiming live restore runtime or storage/artifact handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        dockerfile=_read(DOCKERFILE),
        docker_compose=_read(DOCKER_COMPOSE),
        docker_entrypoint=_read(DOCKER_ENTRYPOINT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        repo_target_live_probe_summary=_read_json_if_exists(
            RESTORE_WORKER_REPO_TARGET_LIVE_PROBE
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[restore-worker-repo-target-probe-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_worker_repo_target_probe_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
