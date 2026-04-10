#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CHAT_SERVICE = REPO_ROOT / "backend/app/services/chat.py"
IMAGE_GEN_SERVICE = REPO_ROOT / "backend/app/services/image_gen.py"
MEDIA_ROUTER = REPO_ROOT / "backend/app/routers/media.py"
MEDIA_SERVICE = REPO_ROOT / "backend/app/services/media.py"
MEDIA_MODEL = REPO_ROOT / "backend/app/models/media.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-media-owner-truth-{now_utc_compact()}"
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


def audit_chat_and_image_runtime(chat_service: str, image_gen_service: str) -> dict[str, bool]:
    normalized_chat = _normalize(chat_service)
    normalized_image = _normalize(image_gen_service)
    return {
        "chat_image_lane_keeps_candidate_write_stop_line": _has_all(
            normalized_chat,
            "modified_text, image_jobs = await process_image_tags(",
            "content_write_delegated = candidate_write_active and not matched_stickers and not image_jobs",
            "yield {\"event\": \"image_job\"",
            "completed_job = await execute_image_job(db, job)",
        ),
        "image_runtime_keeps_python_asyncjob_and_storage_chain": _has_all(
            normalized_image,
            "async def create_detached_image_job(",
            "async def execute_image_job(",
            "Store the generated image as a MediaAsset",
            "Link to message via MessageMedia",
            "await save_file(storage_path, image_data)",
            "asset = MediaAsset(",
            "db.add(MessageMedia(",
        ),
    }


def audit_media_route_sources(media_router: str, media_service: str, media_model: str) -> dict[str, bool]:
    normalized_router = _normalize(media_router)
    normalized_service = _normalize(media_service)
    normalized_model = _normalize(media_model)
    return {
        "media_route_stays_python_owned": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/media", tags=["media"])',
            "@router.post(\"/upload\"",
            "@router.get(\"\"",
            "return FileResponse(",
            "@router.delete(\"/{media_id}\"",
            "await save_file(relative_path, data)",
            "await delete_file(relative_path)",
            "await delete_file(asset.storage_path)",
        ),
        "media_storage_helpers_and_model_remain_python_truth": _has_all(
            normalized_service,
            "async def save_file(",
            "async def delete_file(",
        )
        and _has_all(
            normalized_model,
            "class MediaAsset(",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    domain_rows = _table_rows(content, "## Domain manifest v0")
    excluded_rows = _table_rows(content, "## Explicitly excluded from Phase 3")
    media_row = next(
        row for row in domain_rows if "/api/v1/media" in row["Route prefix / domain"]
    )
    excluded_reasons = {row["Domain"]: row["Reason"] for row in excluded_rows}
    return {
        "manifest_keeps_media_python_owned": (
            media_row["Traffic owner"] == "Python"
            and media_row["DB write owner"] == "Python"
            and media_row["Job emitter owner"] == "Python"
            and media_row["Storage / artifact owner"] == "Python"
            and media_row["Rollback target"] == "Python"
        ),
        "manifest_keeps_media_excluded_from_phase3": (
            excluded_reasons["media/image pipeline"]
            == "async jobs + storage semantics are wider than first cutover scope"
        )
        and _has_all(
            normalized,
            "| `/api/v1/media` media/image pipeline | Python | production | Python | Python | n/a | Python | Python |",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    return {
        "phase5_keeps_storage_and_cleanup_python_owned": _has_all(
            storage_row["Current ownership truth"],
            "Uploads, backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists",
        )
        and _has_all(
            storage_row["Exact repo evidence"],
            "backend/app/services/media.py",
            "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md",
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md",
            "scripts/audit_backend_rust_media_owner_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
            "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py",
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts",
            "helper materializers",
            "live cleanup field evidence",
            "reviewer-facing narrow backup public-read evidence",
            "narrow public-read routing",
            "live rollback drill",
            "do not equal owner transfer",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_media_owner_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_media_owner_truth.py`",
            "`backend/app/services/chat.py`",
            "`backend/app/services/image_gen.py`",
            "`backend/app/routers/media.py`",
            "`backend/app/services/media.py`",
            "`backend/app/models/media.py`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_media_truth_nonclaims_explicit": _has_all(
            normalized,
            "The media/image owner-boundary truth audit is **not** image job runtime ownership handoff",
            "**not** `MediaAsset` / `MessageMedia` ownership handoff",
            "**not** generated-image storage ownership transfer",
            "**not** public media route cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Media/image owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "indexes_media_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_media_owner_truth.py --artifacts-dir .omx/artifacts/media-owner-truth-audit",
            "backend/app/services/chat.py",
            "backend/app/services/image_gen.py",
            "backend/app/routers/media.py",
            "backend/app/services/media.py",
            "backend/app/models/media.py",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
        ),
        "keeps_media_truth_stop_line": _has_all(
            section,
            "does **not** prove image job runtime ownership handoff",
            "does **not** prove `MediaAsset` / `MessageMedia` ownership handoff",
            "does **not** prove generated-image storage ownership transfer",
            "does **not** prove public media route cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    chat_service: str,
    image_gen_service: str,
    media_router: str,
    media_service: str,
    media_model: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    runtime = audit_chat_and_image_runtime(chat_service, image_gen_service)
    route_sources = audit_media_route_sources(media_router, media_service, media_model)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    stop_line = {
        "runtime_sources_ready": all(runtime.values()),
        "media_route_sources_ready": all(route_sources.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["media_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "media_owner_truth_ready" and not ok
    ]
    if stop_line["media_owner_truth_ready"]:
        conclusion = (
            "Media/image owner-boundary truth is now explicit and executable across "
            "the Python chat/image runtime path, media route/storage helpers, route-owner "
            "manifest, Phase 5 blocker matrix, README index, and verification map. "
            "The repo keeps image job runtime, `MediaAsset` / `MessageMedia`, generated-image "
            "storage, and `/api/v1/media` ownership on Python while any broader handoff remains out of scope."
        )
    else:
        conclusion = (
            "Media/image owner-boundary truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "chat_service": display_path(CHAT_SERVICE),
            "image_gen_service": display_path(IMAGE_GEN_SERVICE),
            "media_router": display_path(MEDIA_ROUTER),
            "media_service": display_path(MEDIA_SERVICE),
            "media_model": display_path(MEDIA_MODEL),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "runtime_sources": runtime,
            "media_route_sources": route_sources,
            "route_owner_manifest": manifest,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether media/image owner-boundary truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        chat_service=_read(CHAT_SERVICE),
        image_gen_service=_read(IMAGE_GEN_SERVICE),
        media_router=_read(MEDIA_ROUTER),
        media_service=_read(MEDIA_SERVICE),
        media_model=_read(MEDIA_MODEL),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[media-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["media_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
