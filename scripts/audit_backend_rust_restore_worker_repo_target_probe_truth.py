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
RESTORE_WORKER_REPO_TARGET_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_worker_repo_target_readiness.rs"
)
RESTORE_WORKER_REPO_TARGET_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_worker_repo_target_readiness_probe.rs"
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
            "FROM rust-runtime-base AS rust-restore-worker-runtime",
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
            "`restore_worker_repo_target_readiness.rs`",
            "`restore_worker_repo_target_readiness_probe.rs`",
            "`restore_worker_repo_target_readiness_ready=true`",
            "Rust proof-shape evidence only",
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
            "restore_worker_repo_target_readiness.rs",
            "restore_worker_repo_target_readiness_probe.rs",
            "restore_worker_repo_target_readiness_ready=true",
            "Rust proof-shape evidence only",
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


def restore_worker_repo_target_readiness_gates(
    *,
    restore_worker_repo_target_readiness_rs: str,
    restore_worker_repo_target_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_worker_repo_target_readiness_rs)
    probe_source = _normalize(restore_worker_repo_target_readiness_probe_rs)

    materializer_shape_ready = _has_all(
        readiness_source,
        "RESTORE_WORKER_REPO_TARGET_READINESS_STOP_LINE",
        "RestoreWorkerRepoTargetProbePacket",
        "RestoreWorkerRepoTargetReadinessMaterializeRequest",
        "RestoreWorkerRepoTargetReadinessSummary",
        "materialize_restore_worker_repo_target_readiness_summary",
        "restore_worker_repo_target_readiness_truth_ready",
        "restore_worker_repo_target_probe_shape_ready",
        "official_restore_worker_image_proof_ready",
    )
    required_packet_fields_bound = _has_all(
        readiness_source,
        "REQUIRED_REPO_TARGET_PACKET_FIELDS",
        "fn has_material_evidence(value: &str) -> bool",
        "image_tag",
        "compose_project",
        "rust_builder_image",
        "restore_worker_repo_target_runner_ready",
        "rust_builder_registry_metadata_ready",
        "repo_target_build_ready",
        "repo_target_stack_prepared",
        "repo_target_compose_started",
        "repo_target_live_probe_ready",
        "official_restore_worker_image_proof_ready",
        "repo_target_probe_packet_field_shape_ready",
        "has_material_evidence(&packet.image_tag)",
        "has_material_evidence(&packet.compose_project)",
        "has_material_evidence(&packet.rust_builder_image)",
        "has_material_evidence(&request.repo_target_runtime_shape_ref)",
        "has_material_evidence(&request.repo_target_build_probe_record_ref)",
        "separator_only_runtime_and_build_refs_do_not_ready_image_proof",
        "separator_only_packet_identity_does_not_ready_image_proof",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "It does not execute restore/import work.",
        "It does not prove restore/import status closeout handoff.",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_worker_repo_target_readiness_probe",
        '"--compact" => options.compact = true',
        '"--sample-probe-packet" => options.sample_probe_packet = true',
        '"--runtime-shape-ref" => options.runtime_shape_ref = true',
        '"--build-probe-record-ref" => options.build_probe_record_ref = true',
        "probe_materializes_repo_target_pending_without_handoff_claims",
        "sample_packet_requires_runtime_shape_and_build_probe_refs",
        "sample_packet_with_refs_stays_below_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "official_restore_worker_image_proof_ready",
        "restore_runtime_handoff_ready",
        "storage_artifact_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        materializer_shape_ready
        and required_packet_fields_bound
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_worker_repo_target_readiness_ready": readiness_ready,
        "materializer_shape_ready": materializer_shape_ready,
        "required_packet_fields_bound": required_packet_fields_bound,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_WORKER_REPO_TARGET_READINESS_RS),
        "probe_ref": display_path(RESTORE_WORKER_REPO_TARGET_READINESS_PROBE_RS),
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore worker repo-target readiness is Rust proof-shape evidence "
            "only; it does not execute restore/import, prove restore runtime "
            "handoff, transfer storage/artifact ownership, broaden /api, or "
            "retire Python."
        ),
    }


def build_summary(
    *,
    dockerfile: str,
    docker_compose: str,
    docker_entrypoint: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_worker_repo_target_readiness_rs: str,
    restore_worker_repo_target_readiness_probe_rs: str,
    repo_target_live_probe_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    runtime_shape = audit_repo_target_runtime_shape(
        dockerfile=dockerfile,
        docker_compose=docker_compose,
        docker_entrypoint=docker_entrypoint,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_probe = repo_target_live_probe_gates(repo_target_live_probe_summary)
    readiness = restore_worker_repo_target_readiness_gates(
        restore_worker_repo_target_readiness_rs=(
            restore_worker_repo_target_readiness_rs
        ),
        restore_worker_repo_target_readiness_probe_rs=(
            restore_worker_repo_target_readiness_probe_rs
        ),
    )

    repo_target_runtime_shape_ready = all(runtime_shape.values())
    repo_target_build_probe_recorded = all(docs.values())
    restore_worker_repo_target_readiness_ready = readiness[
        "restore_worker_repo_target_readiness_ready"
    ]
    stop_line = {
        "repo_target_runtime_shape_ready": repo_target_runtime_shape_ready,
        "repo_target_build_probe_recorded": repo_target_build_probe_recorded,
        "restore_worker_repo_target_readiness_ready": (
            restore_worker_repo_target_readiness_ready
        ),
        "restore_worker_repo_target_probe_truth_ready": (
            repo_target_runtime_shape_ready
            and repo_target_build_probe_recorded
            and restore_worker_repo_target_readiness_ready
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
            "restore_worker_repo_target_readiness_rs": display_path(
                RESTORE_WORKER_REPO_TARGET_READINESS_RS
            ),
            "restore_worker_repo_target_readiness_probe_rs": display_path(
                RESTORE_WORKER_REPO_TARGET_READINESS_PROBE_RS
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "repo_target_runtime_shape": runtime_shape,
            "repo_target_live_probe": live_probe,
            "restore_worker_repo_target_readiness": readiness,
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
        restore_worker_repo_target_readiness_rs=_read(
            RESTORE_WORKER_REPO_TARGET_READINESS_RS
        ),
        restore_worker_repo_target_readiness_probe_rs=_read(
            RESTORE_WORKER_REPO_TARGET_READINESS_PROBE_RS
        ),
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
