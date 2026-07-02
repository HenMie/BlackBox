from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_PATH = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
EXECUTION_BOARD_PATH = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
BLOCKERS_PATH = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"


def _read(path: Path) -> str:
    return path.read_text()


def _current_sources() -> str:
    return "\n".join(
        _read(path)
        for path in [
            README_PATH,
            VERIFICATION_PATH,
            EXECUTION_BOARD_PATH,
            BLOCKERS_PATH,
        ]
    )


def _normalized_sources() -> str:
    return " ".join(_current_sources().split())


def test_export_local_live_artifact_keeps_scope_narrow_but_records_rust_written_export():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json" in normalized
    assert "local `blackbox-rust-api`, `blackbox-rust-export-worker`, and `blackbox-gateway` images can complete a gateway exact-match `POST /api/v1/data/export`" in normalized
    assert "3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz" in normalized
    assert "GET /api/v1/data/jobs/{job_id}`, `GET /api/v1/data/exports`, and `GET /api/v1/data/export/{job_id}/download` observe that Rust-produced archive as `completed` / `download_ready=true`" in normalized
    assert "These local proofs still record repo-head runtime and rollback-discoverability capability only" in normalized
    assert "does **not** prove shipped-path Rust write ownership, Python stop-writing proof, storage/artifact handoff, or completion-grade published/shipped rollback proof" in normalized


def test_export_local_rollback_artifact_is_supplement_only_not_completion_grade_proof():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json" in normalized
    assert "separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download" in normalized
    assert "after restoring the gateway baseline, those rollback-supplement checks still returned 200" in normalized
    assert "This closes a **local repo-head rollback discoverability** slice for export only, not a published/shipped release-path proof or handoff claim" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized
    assert "not Python retirement" in normalized


def test_backup_local_live_artifact_keeps_scope_narrow_but_records_rust_written_backup():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json" in normalized
    assert "local `blackbox-rust-api`, `blackbox-rust-backup-worker`, and `blackbox-gateway` images can complete a gateway exact-match backup trigger" in normalized
    assert "write `2026-04-22.tar.gz` under the shared normal backup root" in normalized
    assert "GET /api/v1/data/jobs/{job_id}` plus `GET /api/v1/data/backups` observe that Rust-produced archive as `completed` / listed" in normalized
    assert "Rust `GET /api/v1/data/jobs/{job_id}` lookup was incorrectly filtering out `backup` jobs" in normalized
    assert "includes `backup` in the supported public job-type set instead of returning a false `Async Job not found` for real backup jobs" in normalized
    assert "does **not** prove published/shipped backup write handoff, Python stop-writing proof, backup owner flip, or completion-grade published/shipped rollback proof" in normalized


def test_backup_local_rollback_artifact_is_supplement_only_not_completion_grade_proof():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json" in normalized
    assert "separate rollback-supplement Rust-produced backup job returned 200 for job status, backup list, and restore trigger" in normalized
    assert "after restoring the gateway baseline, the rollback-supplement job status and backup list checks still returned 200" in normalized
    assert "This closes a **local repo-head rollback discoverability** slice for backup only, not a published/shipped release-path proof or handoff claim" in normalized
    assert "backup artifact owner flip" in normalized
    assert "Python retirement" in normalized


def test_published_artifact_worker_smoke_uses_v0213_release_tags_but_keeps_phase_e_incomplete():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run the exact-match export/backup paths green" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert "same-artifact Python rollback discoverability for that same Batch A path" in normalized
    assert "worker-down / rust-only exact-match drills keep the remaining gap explicit as historical published `v0.2.13` evidence" in normalized
    assert "Treat that 502 as historical evidence only, not current route-owner truth" in normalized
    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`" in normalized
    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`" in normalized


def test_published_artifact_worker_attribution_layers_do_not_collapse_acceptance():
    normalized = _normalized_sources()

    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json" in normalized
    assert "one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through public read surfaces while Python API/worker are absent" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert "rollback discoverability uses export job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` and backup job `ffa2a505-060b-494a-8b37-a236a1b44f49`" in normalized
    assert "rust-only writer attribution uses export job `dec6b422-735a-4eb3-9287-f7130923f9e9` and backup job `c6c83981-d287-4f81-a9f9-2467fbe7297a`" in normalized
    assert "final stop-writing acceptance, cleanup-coupled handoff acceptance, external storage sign-off, restore/upload/media handoff, cleanup-handoff proof, and Phase E completion remain missing" in normalized
    assert "same backup filename/date is not enough to collapse those job ids into one acceptance artifact" in normalized


def test_local_and_published_artifacts_keep_phase_e_and_phase5_nonclaims_visible():
    normalized = _normalized_sources()

    assert "not full Phase E storage/artifact handoff" in normalized
    assert "not backup cleanup-coupled handoff acceptance" in normalized
    assert "completion-grade rollback/discoverability acceptance after real handoff" in normalized
    assert "not** restore/upload/media handoff" in normalized
    assert "not** cleanup-handoff proof" in normalized
    assert "not** external storage sign-off" in normalized
    assert "not** Phase E completion" in normalized
    assert "not** Phase 5 decommission" in normalized
    assert "not** Python retirement" in normalized
