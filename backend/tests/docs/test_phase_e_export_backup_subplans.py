from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_PATH = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
EXECUTION_BOARD_PATH = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
BLOCKERS_PATH = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)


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


def test_export_current_sources_keep_published_pair_closed_but_export_incomplete():
    content = _current_sources()
    normalized = " ".join(content.split())

    assert "blackbox-rust-export-worker" in content
    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`" in normalized
    assert "isolated local repo-head Rust export live proof 已记录" in normalized
    assert "isolated local repo-head export rollback discoverability proof 已记录" in normalized
    assert "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run exact-match export/backup green" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert "worker-down / rust-only exact-match drills are historical published `v0.2.13` evidence" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert "published rollback discoverability job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` remains distinct from the rust-only writer-attribution job `dec6b422-735a-4eb3-9287-f7130923f9e9`" in normalized
    assert "shipped-path Rust write proof" in normalized
    assert "Python stop-writing proof" in normalized
    assert "completion-grade published/shipped rollback proof" in normalized
    assert "external storage sign-off" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized


def test_export_stop_writing_acceptance_uses_closed_pair_as_baseline_only():
    content = _read(VERIFICATION_PATH)
    normalized = " ".join(content.split())

    assert "## Phase E export stop-writing acceptance audit" in content
    assert "export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact" in normalized
    assert "`dec6b422-735a-4eb3-9287-f7130923f9e9`" in normalized
    assert "`dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz`, 747 bytes" in normalized
    assert "published runtime snapshot excludes `blackbox-api` and `blackbox-worker`" in normalized
    assert "published rollback discoverability job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` remains distinct from the rust-only writer-attribution job" in normalized
    assert "closes export-only stop-writing acceptance but remains **not full Phase E storage/artifact handoff**" in normalized
    assert "it does **not** prove completion-grade rollback/discoverability acceptance after real handoff" in normalized




def test_export_rollback_handoff_keeps_same_artifact_probe_below_acceptance():
    content = _read(VERIFICATION_PATH)
    normalized = " ".join(content.split())

    assert "## Phase E export rollback handoff acceptance audit" in content
    assert ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json" in normalized
    assert "export rollback/discoverability handoff acceptance remains blocked by external sign-off and route-owner manifest flip" in normalized
    assert "route-owner manifest can truthfully flip export storage/artifact ownership only after that gate aligns" in normalized
    assert "same accepted export artifact" in normalized
    assert "keeps the accepted export stop-writing artifact `dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz` separate from the published rollback prerequisite job `9c21314f-9ada-4b8b-b0f9-fb867118ea04`" in normalized
    assert "it does **not** prove export rollback/discoverability handoff acceptance" in normalized


def test_export_runtime_attribution_map_records_artifact_backed_runtime_anchors():
    content = _current_sources()
    normalized = " ".join(content.split())

    assert "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run the exact-match export/backup paths green" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json" in normalized
    assert "export job id / filename / download byte count" in normalized
    assert "while Python API/worker are absent" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert "same-artifact Python rollback discoverability" in normalized


def test_export_touchpoint_map_acknowledges_route_anchor_but_keeps_non_python_gap_open():
    content = _read(EXECUTION_BOARD_PATH)
    normalized = " ".join(content.split())

    assert "public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` contract" in normalized
    assert "gateway exact-match public `POST /api/v1/data/export` 已切到 Rust" in normalized
    assert "gateway download/file-serving handoff 已切到 Rust，但 storage/artifact handoff 仍未完成" in normalized
    assert "Python 独占完整链：`trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir`" in normalized
    assert "gateway exact-match public `POST /api/v1/data/export` traffic owner flip（shipped path）已记录，仍需保持 rollback target explicit" in normalized
    assert "`GET /api/v1/data/export/{job_id}/download` owner-flip 已记录；继续把 storage/artifact handoff、Python stop-writing proof、rollback discoverability 保持为显式 non-claim stop-line" in normalized
    assert "published exact-match Batch A artifact-worker truth 现已记录" in normalized


def test_export_proof_harness_distinguishes_local_live_proof_from_completion_grade_gap():
    content = _current_sources()
    normalized = " ".join(content.split())

    assert "Isolated local repo-head Rust export live proof now also exists in `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`" in normalized
    assert "Local repo-head export rollback discoverability proof now also exists in `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`" in normalized
    assert "Those local proofs are still not published/shipped release-path artifact-worker proof, Python stop-writing proof, completion-grade published/shipped rollback proof, public owner-flip, or handoff proof." in content
    assert "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run the exact-match export/backup paths green" in normalized
    assert "one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through public read surfaces while Python API/worker are absent" in normalized
    assert "records the two evidence layers separately" in normalized
    assert "export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized


def test_backup_post_producer_plan_keeps_published_pair_closed_but_backup_incomplete():
    content = _current_sources()
    normalized = " ".join(content.split())

    assert "blackbox-rust-backup-worker" in content
    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`" in normalized
    assert "isolated local repo-head backup live proof 已记录" in normalized
    assert "isolated local repo-head backup rollback discoverability proof 已记录" in normalized
    assert "published `v0.2.13` exact-match export/backup 已可直接跑通" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert "worker-down / rust-only exact-match historical candidate evidence" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert "published rollback backup job `ffa2a505-060b-494a-8b37-a236a1b44f49` remains distinct from the rust-only writer-attribution job `c6c83981-d287-4f81-a9f9-2467fbe7297a`" in normalized
    assert "backup stop-writing acceptance is now closed only for the published rust-only exact-match backup artifact" in normalized
    assert "backup cleanup-coupled handoff acceptance remains pending" in normalized
    assert "external storage sign-off still pending unless actually received" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized
