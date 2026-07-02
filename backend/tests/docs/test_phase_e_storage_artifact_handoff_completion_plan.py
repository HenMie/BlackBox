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


def _read() -> str:
    return "\n".join(
        path.read_text()
        for path in [
            README_PATH,
            VERIFICATION_PATH,
            EXECUTION_BOARD_PATH,
            BLOCKERS_PATH,
        ]
    )


def test_current_phase_e_sources_keep_phase_e_incomplete_but_published_pairs_closed():
    content = _read()
    normalized = " ".join(content.split())

    assert "Phase E -- Storage / Artifact Ownership Handoff" in content
    assert "truthful artifact-worker published baseline / rollback pair 已闭合" in normalized
    assert "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run the exact-match export/backup paths green" in normalized
    assert "one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through public read surfaces while Python API/worker are absent" in normalized
    assert "published rollback job ids (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) 与 rust-only writer-attribution job ids (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`) 分层记录" in normalized
    assert "final Phase E-wide Python stop-writing claim acceptance、backup cleanup-coupled handoff acceptance、external sign-off、以及 non-Batch-A lanes" in normalized
    assert "completion-grade rollback/discoverability acceptance after real handoff" in normalized
    assert "cleanup-handoff proof" in normalized
    assert "restore/upload/media handoff" in normalized
    assert "external storage sign-off" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized
    assert "not Python retirement" in normalized


def test_current_phase_e_export_lane_requires_handoff_acceptance_not_new_pair():
    content = _read()
    normalized = " ".join(content.split())

    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`" in normalized
    assert "isolated local repo-head Rust export live proof 已记录" in normalized
    assert "isolated local repo-head export rollback discoverability proof 已记录" in normalized
    assert "published rust-only exact-match export artifact" in normalized
    assert "export rollback/discoverability handoff acceptance remains blocked by external sign-off and route-owner manifest flip" in normalized
    assert "External storage sign-off for export transfer remains pending until a real verdict is recorded" in normalized
    assert "published rollback discoverability job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` remains distinct from the rust-only writer-attribution job `dec6b422-735a-4eb3-9287-f7130923f9e9`" in normalized
    assert "it does **not** prove export rollback/discoverability handoff acceptance" in normalized


def test_current_phase_e_backup_lane_requires_cleanup_coupled_handoff_not_new_pair():
    content = _read()
    normalized = " ".join(content.split())

    assert "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`" in normalized
    assert "backup stop-writing acceptance is now closed only for the published rust-only exact-match backup artifact" in normalized
    assert "`c6c83981-d287-4f81-a9f9-2467fbe7297a`, `2026-04-27.tar.gz`, 747 bytes" in normalized
    assert "backup cleanup-coupled handoff acceptance remains pending" in normalized
    assert "backup cleanup-coupled handoff acceptance remains blocked by external sign-off" in normalized
    assert "external storage sign-off" in normalized
    assert "not full Phase E storage/artifact handoff" in normalized


def test_current_phase_e_sources_use_closed_pairs_as_baseline_only():
    content = _read()
    normalized = " ".join(content.split())

    assert "Phase E export stop-writing acceptance audit" in content
    assert "Phase E export rollback handoff acceptance audit" in content
    assert "Phase E backup stop-writing acceptance audit" in content
    assert "Phase E backup cleanup-coupled handoff acceptance audit" in content
    assert "export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact" in normalized
    assert "backup stop-writing acceptance is now closed only for the published rust-only exact-match backup artifact" in normalized
    assert "the same accepted export artifact is now Python-rollback discoverable" in normalized
    assert "the same accepted backup artifact is now Python-rollback discoverable" in normalized
    assert "external storage sign-off still pending unless actually received" in normalized
