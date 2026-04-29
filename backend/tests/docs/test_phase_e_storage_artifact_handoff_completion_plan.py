from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)


def _read() -> str:
    return COMPLETION_PLAN.read_text()


def test_completion_plan_keeps_phase_e_incomplete_but_published_pairs_closed():
    content = _read()
    normalized = " ".join(content.split())

    assert "Status: planning artifact only; does **not** claim Phase E complete" in content
    assert "Phase E is **not complete**." in content
    assert "export/backup artifact-worker published baseline / rollback pairs are now closed" in normalized
    assert "published rust-only export/backup same-artifact writer attribution" in normalized
    assert "2026-04-29 published acceptance-gap layering" in normalized
    assert "rollback discoverability (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) separate from rust-only writer attribution (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`)" in normalized
    assert "final stop-writing acceptance, cleanup-coupled handoff acceptance, external sign-off, restore/upload/media handoff, cleanup proof, and Phase E completion as still missing" in normalized
    assert "Phase E-wide stop-writing acceptance beyond the narrow export/backup exact-match artifact acceptances" in normalized
    assert "completion-grade published/shipped rollback proof" in normalized
    assert "restore/upload/media handoff" in normalized
    assert "external storage sign-off" in normalized
    assert "cannot replace completion-grade full handoff acceptance or external sign-off" in normalized


def test_completion_plan_export_lane_requires_shipped_path_proof_not_new_pair():
    content = _read()
    normalized = " ".join(content.split())

    assert "truthful artifact-worker published baseline / rollback pair for `blackbox-rust-export-worker` via `v0.2.12` / `v0.2.13`" in normalized
    assert "local repo-head Rust export live proof" in normalized
    assert "local repo-head export rollback discoverability supplement" in normalized
    assert "published rust-only export/backup same-artifact writer attribution" in normalized
    assert "final Python stop-writing claim acceptance for export artifact creation" in normalized
    assert "external storage sign-off for export transfer" in normalized
    assert "truthful artifact-worker published baseline / rollback pair for `blackbox-rust-export-worker`" not in normalized.split("### R1. Export shipped-path writer-chain replacement",1)[1].split("### R2. Backup artifact owner transfer after producer transfer",1)[0].split("Still missing:",1)[1]


def test_completion_plan_backup_lane_requires_shipped_path_proof_not_new_pair():
    content = _read()
    normalized = " ".join(content.split())

    assert "truthful artifact-worker published baseline / rollback pair for `blackbox-rust-backup-worker` via `v0.2.12` / `v0.2.13`" in normalized
    assert "shipped-path Rust backup artifact proof under the normal backup root" in normalized
    assert "Python stop-writing proof for backup artifact creation" in normalized
    assert "cleanup coupling proof after backup artifact transfer" in normalized
    assert "external storage sign-off" in normalized


def test_completion_plan_recommended_order_uses_closed_pairs_as_baseline_only():
    content = _read()
    normalized = " ".join(content.split())

    assert "freeze the already-landed export/backup narrow stop-writing acceptance facts as artifact-scoped only, not Phase E-wide ownership transfer" in normalized
    assert "leverage the already-closed export worker published pair and rust-only export attribution as the rollback/ownership baseline" in normalized
    assert "keep final Python stop-writing acceptance wording closed only for the published rust-only exact-match export artifact" in normalized
    assert "completion-grade rollback/discoverability handoff acceptance + external sign-off" in normalized
    assert "keep producer transfer, local rollback discoverability, and published pair closure frozen as landed" in normalized
    assert "define and audit the backup cleanup-coupled handoff acceptance proof shape" in normalized
