#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RELEASE_TAGS = ["v0.2.9", "v0.2.11"]
DEFAULT_IMAGE_NAMESPACE = "chouann"
DEFAULT_RUNTIME_IMAGES = {
    "blackbox-api": "chouann/blackbox-api",
    "blackbox-rust-api": "chouann/blackbox-rust-api",
    "blackbox-gateway": "chouann/blackbox-gateway",
}
ALL_RUNTIME_SERVICES = [
    "blackbox-api",
    "blackbox-worker",
    "blackbox-scheduler",
    "blackbox-frontend",
    "blackbox-gateway",
    "blackbox-rust-api",
    "blackbox-rust-memory-writeback-worker",
    "blackbox-rust-memory-rebuild-worker",
    "blackbox-rust-export-worker",
    "blackbox-rust-backup-worker",
    "blackbox-rust-backup-cron-scheduler-once",
    "blackbox-rust-backup-cron-scheduler",
    "blackbox-rust-moments-diary-cron-scheduler-preview",
    "blackbox-rust-moments-diary-cron-scheduler-enqueue-once",
    "blackbox-rust-moments-diary-cron-scheduler-duplicate-probe",
    "blackbox-rust-moments-diary-cron-scheduler",
    "blackbox-rust-moments-diary-worker-claim-once",
    "blackbox-rust-moments-diary-worker-dispose-once",
    "blackbox-rust-moments-diary-worker",
    "blackbox-rust-restore-worker",
]
TRANSIENT_MANIFEST_ERROR_FRAGMENTS = (
    "error pinging v2 registry",
    "EOF",
    "TLS handshake timeout",
    "i/o timeout",
    "connection reset by peer",
)


@dataclass
class ReleaseCheck:
    tag: str
    git_tag_present: bool
    github_release_present: bool
    github_release_url: str | None
    workflow_run_present: bool
    workflow_run_id: str | None
    workflow_conclusion: str | None


@dataclass
class ImageManifestCheck:
    tag: str
    target: str
    image_ref: str
    manifest_present: bool
    error: str | None


@dataclass
class PublicationPlan:
    tag: str
    publication_mode: str
    compatible_with_requested_runtime_services: bool
    compatibility_reason: str | None
    image_targets: dict[str, str]
    missing_requested_runtime_services: list[str]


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
        / f"backend-rust-published-release-image-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def append_log(log_path: Path, title: str, payload: str) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n")
        fh.write(payload)
        if not payload.endswith("\n"):
            fh.write("\n")


def run_command(
    cmd: list[str],
    *,
    log_path: Path,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    pretty = " ".join(shlex.quote(part) for part in cmd)
    append_log(log_path, "command", pretty)
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
        env=os.environ.copy(),
    )
    append_log(log_path, "stdout", completed.stdout or "<empty>\n")
    append_log(log_path, "stderr", completed.stderr or "<empty>\n")
    append_log(log_path, "exit-code", f"{completed.returncode}\n")
    if check and completed.returncode != 0:
        raise subprocess.CalledProcessError(
            completed.returncode,
            completed.args,
            output=completed.stdout,
            stderr=completed.stderr,
        )
    return completed


def git_tag_present(tag: str, *, log_path: Path) -> bool:
    completed = run_command(
        ["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
        log_path=log_path,
        check=False,
    )
    return completed.returncode == 0


def github_release_info(tag: str, *, log_path: Path) -> tuple[bool, str | None]:
    completed = run_command(
        ["gh", "release", "view", tag, "--json", "url"],
        log_path=log_path,
        check=False,
    )
    if completed.returncode != 0:
        return False, None
    payload = json.loads(completed.stdout)
    return True, payload.get("url")


def workflow_run_info(
    tag: str,
    *,
    log_path: Path,
) -> tuple[bool, str | None, str | None]:
    completed = run_command(
        [
            "gh",
            "run",
            "list",
            "--workflow",
            "Release & Publish Docker",
            "--json",
            "databaseId,headBranch,displayTitle,conclusion,event",
            "--limit",
            "50",
        ],
        log_path=log_path,
        check=False,
    )
    if completed.returncode != 0:
        return False, None, None
    payload = json.loads(completed.stdout)
    for run in payload:
        if run.get("headBranch") == tag:
            return True, str(run.get("databaseId")), run.get("conclusion")
    return False, None, None


def workflow_file_for_tag(tag: str, *, log_path: Path) -> str | None:
    completed = run_command(
        ["git", "show", f"{tag}:.github/workflows/release.yml"],
        log_path=log_path,
        check=False,
    )
    if completed.returncode != 0:
        return None
    return completed.stdout


def list_local_tags(*, log_path: Path) -> list[str]:
    completed = run_command(
        ["git", "tag", "--sort=creatordate"],
        log_path=log_path,
        check=False,
    )
    if completed.returncode != 0:
        return []
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def detect_publication_mode(workflow_text: str | None) -> str:
    if not workflow_text:
        return "unknown"
    if "images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}" in workflow_text:
        return "per_runtime_split"
    if "BACKEND_IMAGE:" in workflow_text and "FRONTEND_IMAGE:" in workflow_text:
        return "backend_frontend_split"
    if "images: ${{ env.IMAGE }}" in workflow_text:
        return "monolith_blackbox"
    return "unknown"


def build_publication_plan(
    tag: str,
    *,
    workflow_text: str | None,
    requested_runtime_services: list[str],
    image_namespace: str,
) -> PublicationPlan:
    mode = detect_publication_mode(workflow_text)
    requested_services_text = ", ".join(requested_runtime_services)
    missing_requested_runtime_services: list[str] = []
    if mode == "per_runtime_split":
        workflow_targets = build_runtime_images(
            requested_runtime_services,
            image_namespace=image_namespace,
        )
        missing_requested_runtime_services = [
            service
            for service in requested_runtime_services
            if runtime_target_for_service(service) not in (workflow_text or "")
        ]
        if missing_requested_runtime_services:
            missing_services_text = ", ".join(missing_requested_runtime_services)
            return PublicationPlan(
                tag=tag,
                publication_mode=mode,
                compatible_with_requested_runtime_services=False,
                compatibility_reason=(
                    f"tag {tag} uses the split-runtime workflow shape, but that historical "
                    f"workflow revision does not publish the requested runtime service(s): "
                    f"{missing_services_text}"
                ),
                image_targets=workflow_targets,
                missing_requested_runtime_services=missing_requested_runtime_services,
            )
        return PublicationPlan(
            tag=tag,
            publication_mode=mode,
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets=workflow_targets,
            missing_requested_runtime_services=[],
        )
    if mode == "monolith_blackbox":
        return PublicationPlan(
            tag=tag,
            publication_mode=mode,
            compatible_with_requested_runtime_services=False,
            compatibility_reason=(
                f"tag {tag} published only the historical monolith image "
                f"{image_namespace}/blackbox:<tag> instead of separate split-runtime "
                f"images for {requested_services_text}"
            ),
            image_targets={
                "blackbox": f"{image_namespace}/blackbox",
            },
            missing_requested_runtime_services=list(requested_runtime_services),
        )
    if mode == "backend_frontend_split":
        return PublicationPlan(
            tag=tag,
            publication_mode=mode,
            compatible_with_requested_runtime_services=False,
            compatibility_reason=(
                f"tag {tag} published backend/frontend images only, not the split-runtime "
                f"images required for {requested_services_text}"
            ),
            image_targets={
                "blackbox-backend": f"{image_namespace}/blackbox-backend",
                "blackbox-frontend": f"{image_namespace}/blackbox-frontend",
            },
            missing_requested_runtime_services=list(requested_runtime_services),
        )
    return PublicationPlan(
        tag=tag,
        publication_mode=mode,
        compatible_with_requested_runtime_services=False,
        compatibility_reason=(
            f"tag {tag} uses an unknown release workflow shape; cannot prove split-runtime "
            f"publication compatibility for {requested_services_text}"
        ),
        image_targets={},
        missing_requested_runtime_services=list(requested_runtime_services),
    )


def check_manifest(image_ref: str, *, log_path: Path) -> tuple[bool, str | None]:
    last_error: str | None = None
    for attempt in range(1, 4):
        completed = run_command(
            ["docker", "manifest", "inspect", image_ref],
            log_path=log_path,
            check=False,
        )
        if completed.returncode == 0:
            return True, None
        error = (completed.stderr or completed.stdout or "").strip()
        last_error = error or f"exit {completed.returncode}"
        if not any(fragment in last_error for fragment in TRANSIENT_MANIFEST_ERROR_FRAGMENTS):
            return False, last_error
        append_log(
            log_path,
            "manifest-retry",
            f"transient manifest inspect error on attempt {attempt} for {image_ref}: {last_error}\n",
        )
        if attempt < 3:
            time.sleep(1)
    return False, last_error


def version_from_tag(tag: str) -> str:
    return tag[1:] if tag.startswith("v") else tag


def parse_runtime_services(
    raw_items: list[str] | None = None,
    raw_csv: str | None = None,
) -> list[str]:
    requested = list(raw_items or [])
    if raw_csv:
        requested.extend(part.strip() for part in raw_csv.split(",") if part.strip())
    if not requested:
        return list(DEFAULT_RUNTIME_IMAGES)
    unknown = [service for service in requested if service not in ALL_RUNTIME_SERVICES]
    if unknown:
        raise ValueError(
            "unknown runtime service(s): "
            + ", ".join(sorted(unknown))
            + "; expected one of "
            + ", ".join(ALL_RUNTIME_SERVICES)
        )
    seen: set[str] = set()
    ordered: list[str] = []
    for service in requested:
        if service in seen:
            continue
        seen.add(service)
        ordered.append(service)
    return ordered


def build_runtime_images(
    services: list[str],
    *,
    image_namespace: str,
) -> dict[str, str]:
    return {
        service: f"{image_namespace}/{service}"
        for service in services
    }


def runtime_target_for_service(service: str) -> str:
    if not service.startswith("blackbox-"):
        raise ValueError(f"unexpected runtime service name: {service}")
    return f"{service.removeprefix('blackbox-')}-runtime"


def build_summary(
    release_tags: list[str],
    release_checks: list[ReleaseCheck],
    publication_plans: list[PublicationPlan],
    manifest_checks: list[ImageManifestCheck],
    runtime_images: dict[str, str],
    compatible_local_release_tags: list[str],
) -> dict[str, Any]:
    release_summary = {item.tag: asdict(item) for item in release_checks}
    publication_plan_summary = {item.tag: asdict(item) for item in publication_plans}
    manifest_summary: dict[str, dict[str, Any]] = {}
    for item in manifest_checks:
        tag_summary = manifest_summary.setdefault(
            item.tag,
            {"targets": {}, "all_present": True},
        )
        tag_summary["targets"][item.target] = asdict(item)
        tag_summary["all_present"] = tag_summary["all_present"] and item.manifest_present

    published_release_evidence_present = all(
        item.git_tag_present
        and item.github_release_present
        and item.workflow_run_present
        and item.workflow_conclusion == "success"
        for item in release_checks
    )
    published_image_manifests_present = all(
        item.manifest_present for item in manifest_checks
    )
    requested_runtime_publication_compatible = all(
        item.compatible_with_requested_runtime_services for item in publication_plans
    )
    compatible_local_release_tags_present = len(compatible_local_release_tags) >= 2
    audited_distinct_release_versions_present = (
        len({version_from_tag(tag) for tag in release_tags}) >= 2
    )

    if published_release_evidence_present and not requested_runtime_publication_compatible:
        incompatible_tags = [
            item.tag for item in publication_plans if not item.compatible_with_requested_runtime_services
        ]
        reasons = [
            item.compatibility_reason
            for item in publication_plans
            if item.compatibility_reason
        ]
        conclusion = (
            "Published GitHub release/tag evidence exists for every audited tag, "
            "and the historical published image manifests are inspectable, but "
            "the audited tags do not publish a truthful released baseline for the requested "
            "runtime services; published-tag rollback remains unproven. "
            + " ".join(reasons)
            + f" Audited incompatible tags: {', '.join(incompatible_tags)}."
        )
        if not compatible_local_release_tags_present:
            conclusion += (
                " No local tags currently point at a split-runtime publication "
                "workflow, so a stronger published-tag rollback drill first "
                "requires at least two new released tags after the split-runtime "
                "release workflow landed."
            )
    elif published_release_evidence_present and not published_image_manifests_present:
        conclusion = (
            "Published GitHub release/tag evidence exists for every audited tag, "
            "but at least one required per-unit Docker manifest is not currently "
            "inspectable from the current operator environment; "
            "published-tag rollback remains unproven."
        )
    elif (
        published_release_evidence_present
        and published_image_manifests_present
        and requested_runtime_publication_compatible
        and not audited_distinct_release_versions_present
    ):
        conclusion = (
            "The audited release set is split-runtime compatible and its "
            "published image manifests are inspectable, but the current audit "
            "does not yet cover two distinct released versions needed to form a "
            "truthful published-tag baseline/rollback pair."
        )
    elif (
        published_release_evidence_present
        and published_image_manifests_present
        and requested_runtime_publication_compatible
        and not compatible_local_release_tags_present
    ):
        conclusion = (
            "The audited release tags are split-runtime compatible and their "
            "published image manifests are inspectable, but the repo still lacks "
            "two released tags from the split-runtime publication era to form a "
            "truthful published-tag baseline/rollback pair."
        )
    elif published_release_evidence_present and published_image_manifests_present:
        conclusion = (
            "Published release tags and per-unit Docker manifests are both "
            "present for the audited set."
        )
    else:
        conclusion = (
            "Published release/tag evidence itself is incomplete for at least "
            "one audited tag; published-tag rollback remains unproven."
        )

    return {
        "release_tags": release_tags,
        "compatible_local_release_tags": compatible_local_release_tags,
        "runtime_images": runtime_images,
        "release_checks": release_summary,
        "publication_plans": publication_plan_summary,
        "manifest_checks": manifest_summary,
        "stop_line": {
            "published_release_evidence_present": published_release_evidence_present,
            "published_image_manifests_present": published_image_manifests_present,
            "requested_runtime_publication_compatible": requested_runtime_publication_compatible,
            "compatible_local_release_tags_present": compatible_local_release_tags_present,
            "audited_distinct_release_versions_present": audited_distinct_release_versions_present,
            "published_tag_rollback_ready": (
                published_release_evidence_present
                and requested_runtime_publication_compatible
                and published_image_manifests_present
                and compatible_local_release_tags_present
                and audited_distinct_release_versions_present
            ),
        },
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether published GitHub release tags also have per-unit "
            "Docker image manifests for Gate B.5 release-proof readiness."
        )
    )
    parser.add_argument(
        "--release-tag",
        action="append",
        dest="release_tags",
        help=(
            "Git release tag to audit (can be passed multiple times). "
            "Defaults to v0.2.9 and v0.2.11."
        ),
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    parser.add_argument(
        "--runtime-service",
        action="append",
        default=[],
        help=(
            "Runtime service to audit (can be passed multiple times). "
            "Defaults to the auth-lane trio."
        ),
    )
    parser.add_argument(
        "--runtime-services",
        help="Comma-separated runtime services to audit.",
    )
    parser.add_argument(
        "--image-namespace",
        default=DEFAULT_IMAGE_NAMESPACE,
        help="Container registry namespace/user (default: %(default)s).",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    release_tags = args.release_tags or list(DEFAULT_RELEASE_TAGS)
    runtime_services = parse_runtime_services(args.runtime_service, args.runtime_services)
    runtime_images = build_runtime_images(
        runtime_services,
        image_namespace=args.image_namespace,
    )

    release_checks: list[ReleaseCheck] = []
    publication_plans: list[PublicationPlan] = []
    manifest_checks: list[ImageManifestCheck] = []
    compatible_local_release_tags: list[str] = []
    compatible_local_release_versions_seen: set[str] = set()

    for tag in list_local_tags(log_path=log_path):
        workflow_text = workflow_file_for_tag(tag, log_path=log_path)
        publication_plan = build_publication_plan(
            tag,
            workflow_text=workflow_text,
            requested_runtime_services=runtime_services,
            image_namespace=args.image_namespace,
        )
        if publication_plan.compatible_with_requested_runtime_services:
            normalized_version = version_from_tag(tag)
            if normalized_version in compatible_local_release_versions_seen:
                continue
            compatible_local_release_versions_seen.add(normalized_version)
            compatible_local_release_tags.append(tag)

    for tag in release_tags:
        release_check = ReleaseCheck(
            tag=tag,
            git_tag_present=git_tag_present(tag, log_path=log_path),
            github_release_present=False,
            github_release_url=None,
            workflow_run_present=False,
            workflow_run_id=None,
            workflow_conclusion=None,
        )
        present, url = github_release_info(tag, log_path=log_path)
        release_check.github_release_present = present
        release_check.github_release_url = url
        run_present, run_id, conclusion = workflow_run_info(tag, log_path=log_path)
        release_check.workflow_run_present = run_present
        release_check.workflow_run_id = run_id
        release_check.workflow_conclusion = conclusion
        release_checks.append(release_check)

        workflow_text = workflow_file_for_tag(tag, log_path=log_path)
        publication_plan = build_publication_plan(
            tag,
            workflow_text=workflow_text,
            requested_runtime_services=runtime_services,
            image_namespace=args.image_namespace,
        )
        publication_plans.append(publication_plan)

        version = version_from_tag(tag)
        for target, image_repo in publication_plan.image_targets.items():
            image_ref = f"{image_repo}:{version}"
            manifest_present, error = check_manifest(image_ref, log_path=log_path)
            manifest_checks.append(
                ImageManifestCheck(
                    tag=tag,
                    target=target,
                    image_ref=image_ref,
                    manifest_present=manifest_present,
                    error=error,
                )
            )

    summary = build_summary(
        release_tags,
        release_checks,
        publication_plans,
        manifest_checks,
        runtime_images,
        compatible_local_release_tags,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(display_path(summary_path))
    print(json.dumps(summary["stop_line"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
