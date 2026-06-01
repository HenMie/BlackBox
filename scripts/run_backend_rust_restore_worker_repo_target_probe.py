#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COMPOSE_PROJECT = "blackbox-rust-drill"
DEFAULT_IMAGE_TAG = "local/blackbox-rust-restore-worker:repo-target-probe"
DEFAULT_RUST_BUILDER_IMAGE = "rust:1.90-slim"
DEFAULT_ENV_OUTPUT_PATH = Path("/tmp/blackbox-rust-drill.env")
DEFAULT_OVERRIDE_OUTPUT_PATH = Path("/tmp/blackbox-rust-drill.override.yml")


@dataclass(frozen=True)
class CommandResult:
    name: str
    command: list[str]
    returncode: int
    stdout_tail: str
    stderr_tail: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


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
        / f"backend-rust-restore-worker-repo-target-live-probe-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def command_string(cmd: list[str]) -> str:
    return " ".join(cmd)


def tail(text: str, limit: int = 4000) -> str:
    if len(text) <= limit:
        return text
    return text[-limit:]


def append_log(log_path: Path, title: str, payload: str) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n")
        fh.write(payload if payload else "<empty>\n")
        if payload and not payload.endswith("\n"):
            fh.write("\n")


def run_command(name: str, cmd: list[str], *, log_path: Path) -> CommandResult:
    append_log(log_path, f"{name} command", command_string(cmd))
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    append_log(log_path, f"{name} stdout", completed.stdout)
    append_log(log_path, f"{name} stderr", completed.stderr)
    append_log(log_path, f"{name} exit-code", f"{completed.returncode}\n")
    return CommandResult(
        name=name,
        command=cmd,
        returncode=completed.returncode,
        stdout_tail=tail(completed.stdout),
        stderr_tail=tail(completed.stderr),
    )


def planned_commands(
    *,
    image_tag: str,
    compose_project: str,
    prepare_artifact_dir: Path,
    runtime_probe_artifact_dir: Path,
    rust_builder_image: str = DEFAULT_RUST_BUILDER_IMAGE,
    env_output_path: Path = DEFAULT_ENV_OUTPUT_PATH,
    override_output_path: Path = DEFAULT_OVERRIDE_OUTPUT_PATH,
) -> dict[str, list[str]]:
    return {
        "rust_builder_registry_metadata": [
            "docker",
            "manifest",
            "inspect",
            rust_builder_image,
        ],
        "docker_build": [
            "docker",
            "build",
            "--build-arg",
            f"RUST_BUILDER_IMAGE={rust_builder_image}",
            "--target",
            "rust-restore-worker-runtime",
            "-t",
            image_tag,
            ".",
        ],
        "prepare_tmp_drill_stack": [
            sys.executable,
            str(REPO_ROOT / "scripts" / "prepare_backend_rust_tmp_drill_stack.py"),
            "--artifacts-dir",
            str(prepare_artifact_dir),
            "--rust-runtime-mode",
            "candidate_write",
            "--include-rust-artifact-worker-mounts",
            "--enable-rust-restore-executor",
            "--disable-python-restore-worker",
            "--emit-resolved-compose-storage-visibility",
            "--env-output-path",
            str(env_output_path),
            "--override-output-path",
            str(override_output_path),
            "--service-image",
            f"blackbox-rust-restore-worker={image_tag}",
        ],
        "compose_up_restore_worker": [
            "docker",
            "compose",
            "-p",
            compose_project,
            "--env-file",
            str(env_output_path),
            "-f",
            "docker-compose.yml",
            "-f",
            str(override_output_path),
            "up",
            "-d",
            "redis",
            "blackbox-worker",
            "blackbox-rust-restore-worker",
        ],
        "runtime_probe": [
            sys.executable,
            str(REPO_ROOT / "scripts" / "run_backend_rust_restore_handoff_runtime_probe.py"),
            "--compose-project",
            compose_project,
            "--artifacts-dir",
            str(runtime_probe_artifact_dir),
        ],
    }


def command_result_payload(result: CommandResult | None) -> dict[str, Any] | None:
    return asdict(result) if result is not None else None


def build_summary(
    *,
    image_tag: str,
    compose_project: str,
    rust_builder_image: str,
    commands: dict[str, list[str]],
    results: dict[str, CommandResult | None],
    runtime_probe_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    registry_metadata_ready = (
        results.get("rust_builder_registry_metadata") is not None
        and results["rust_builder_registry_metadata"].ok
    )
    build_ready = (
        registry_metadata_ready
        and results.get("docker_build") is not None
        and results["docker_build"].ok
    )
    stack_prepared = (
        build_ready
        and results.get("prepare_tmp_drill_stack") is not None
        and results["prepare_tmp_drill_stack"].ok
    )
    compose_started = (
        stack_prepared
        and results.get("compose_up_restore_worker") is not None
        and results["compose_up_restore_worker"].ok
    )
    runtime_probe_ran = (
        compose_started
        and results.get("runtime_probe") is not None
        and results["runtime_probe"].ok
        and runtime_probe_summary is not None
    )
    runtime_stop_line = (
        runtime_probe_summary.get("stop_line", {}) if runtime_probe_summary else {}
    )
    repo_target_live_probe_ready = (
        runtime_probe_ran
        and runtime_stop_line.get("restore_worker_container_ready") is True
        and runtime_stop_line.get("python_old_restore_consumer_shutdown_proof_ready")
        is True
        and runtime_stop_line.get("queue_drain_no_dual_consumer_observation_ready")
        is True
        and runtime_stop_line.get("restore_executor_live_handoff_ready") is True
    )
    official_restore_worker_image_proof_ready = (
        build_ready and stack_prepared and compose_started and repo_target_live_probe_ready
    )

    stop_line = {
        "restore_worker_repo_target_runner_ready": True,
        "rust_builder_registry_metadata_ready": registry_metadata_ready,
        "repo_target_build_ready": build_ready,
        "repo_target_stack_prepared": stack_prepared,
        "repo_target_compose_started": compose_started,
        "repo_target_live_probe_ready": repo_target_live_probe_ready,
        "official_restore_worker_image_proof_ready": (
            official_restore_worker_image_proof_ready
        ),
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }

    if not registry_metadata_ready:
        blocker = results.get("rust_builder_registry_metadata")
        conclusion = (
            "Restore worker repo-target live probe is executable, but Docker "
            f"could not resolve the Rust builder image metadata for {rust_builder_image}. "
            "The Docker build was skipped so registry/network unavailability is not "
            "misclassified as a repo-target build failure. The official restore-worker "
            "image proof remains false."
        )
        if blocker and blocker.stderr_tail:
            conclusion += f" Registry stderr tail: {blocker.stderr_tail.strip()}"
    elif not build_ready:
        blocker = results.get("docker_build")
        conclusion = (
            "Restore worker repo-target live probe is executable, but the Docker "
            "build did not produce the repo-native restore-worker image. The "
            "official restore-worker image proof remains false."
        )
        if blocker and blocker.stderr_tail:
            conclusion += f" Build stderr tail: {blocker.stderr_tail.strip()}"
    elif official_restore_worker_image_proof_ready:
        conclusion = (
            "The repo-native rust-restore-worker-runtime image built, the tmp "
            "drill stack selected that image for blackbox-rust-restore-worker, "
            "and the restore handoff runtime probe observed the restore worker, "
            "old Python restore consumer shutdown signal, and empty restore/taskiq "
            "queues. This closes only the official restore-worker image proof; "
            "restore runtime handoff and storage/artifact handoff remain false "
            "until restore execution, closeout, rollback-after-effects, and "
            "storage sign-off evidence exist."
        )
    else:
        conclusion = (
            "The repo-native restore-worker image build succeeded, but the selected "
            "tmp drill stack or live runtime probe did not satisfy every image-proof "
            "observation. The official restore-worker image proof remains false."
        )

    return {
        "image_tag": image_tag,
        "compose_project": compose_project,
        "rust_builder_image": rust_builder_image,
        "commands": {name: command_string(cmd) for name, cmd in commands.items()},
        "results": {name: command_result_payload(result) for name, result in results.items()},
        "runtime_probe_summary": runtime_probe_summary,
        "stop_line": stop_line,
        "non_claims": [
            "This runner proves only repo-target image build plus selected compose-stack observation.",
            "It does not execute restore/import work.",
            "It does not prove restore/import status closeout handoff.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "conclusion": conclusion,
    }


CommandRunner = Callable[[str, list[str]], CommandResult]


def run_repo_target_probe(
    *,
    artifact_dir: Path,
    image_tag: str,
    compose_project: str,
    rust_builder_image: str = DEFAULT_RUST_BUILDER_IMAGE,
    command_runner: CommandRunner | None = None,
) -> dict[str, Any]:
    log_path = artifact_dir / "repo-target-probe.log"
    prepare_artifact_dir = artifact_dir / "prepare-tmp-drill-stack"
    runtime_probe_artifact_dir = artifact_dir / "restore-handoff-runtime-probe"
    commands = planned_commands(
        image_tag=image_tag,
        compose_project=compose_project,
        prepare_artifact_dir=prepare_artifact_dir,
        runtime_probe_artifact_dir=runtime_probe_artifact_dir,
        rust_builder_image=rust_builder_image,
    )

    if command_runner is None:
        command_runner = lambda name, cmd: run_command(name, cmd, log_path=log_path)

    results: dict[str, CommandResult | None] = {name: None for name in commands}
    runtime_probe_summary: dict[str, Any] | None = None

    results["rust_builder_registry_metadata"] = command_runner(
        "rust_builder_registry_metadata", commands["rust_builder_registry_metadata"]
    )
    if (
        results["rust_builder_registry_metadata"]
        and results["rust_builder_registry_metadata"].ok
    ):
        results["docker_build"] = command_runner("docker_build", commands["docker_build"])
    if results["docker_build"] and results["docker_build"].ok:
        results["prepare_tmp_drill_stack"] = command_runner(
            "prepare_tmp_drill_stack", commands["prepare_tmp_drill_stack"]
        )
    if (
        results["prepare_tmp_drill_stack"] is not None
        and results["prepare_tmp_drill_stack"].ok
    ):
        results["compose_up_restore_worker"] = command_runner(
            "compose_up_restore_worker", commands["compose_up_restore_worker"]
        )
    if (
        results["compose_up_restore_worker"] is not None
        and results["compose_up_restore_worker"].ok
    ):
        results["runtime_probe"] = command_runner("runtime_probe", commands["runtime_probe"])
        runtime_summary_path = runtime_probe_artifact_dir / "summary.json"
        if runtime_summary_path.exists():
            runtime_probe_summary = json.loads(runtime_summary_path.read_text())

    return build_summary(
        image_tag=image_tag,
        compose_project=compose_project,
        rust_builder_image=rust_builder_image,
        commands=commands,
        results=results,
        runtime_probe_summary=runtime_probe_summary,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build the repo-native rust-restore-worker-runtime image, select it in "
            "a tmp drill stack, and record the restore-worker live probe without "
            "claiming restore runtime or storage/artifact handoff."
        )
    )
    parser.add_argument("--compose-project", default=DEFAULT_COMPOSE_PROJECT)
    parser.add_argument("--image-tag", default=DEFAULT_IMAGE_TAG)
    parser.add_argument("--rust-builder-image", default=DEFAULT_RUST_BUILDER_IMAGE)
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument(
        "--require-official-image-proof",
        action="store_true",
        help=(
            "Exit non-zero unless the repo-target image build, tmp stack selection, "
            "and live restore-worker probe all pass."
        ),
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = run_repo_target_probe(
        artifact_dir=artifact_dir,
        image_tag=args.image_tag,
        compose_project=args.compose_project,
        rust_builder_image=args.rust_builder_image,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-worker-repo-target-live-probe] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    if (
        args.require_official_image_proof
        and not summary["stop_line"]["official_restore_worker_image_proof_ready"]
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
