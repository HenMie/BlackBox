from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EXPORT_GAP_PLAN = REPO_ROOT / ".omx/plans/phase-e-export-shipped-writer-gap-plan-20260419.md"
EXPORT_PROOF_CHECKLIST = REPO_ROOT / ".omx/plans/phase-e-export-shipped-proof-checklist-20260421.md"
EXPORT_PROOF_HARNESS = REPO_ROOT / ".omx/plans/phase-e-export-proof-harness-slice-20260421.md"
BACKUP_POST_PRODUCER_PLAN = REPO_ROOT / ".omx/plans/phase-e-backup-post-producer-transfer-plan-20260419.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_export_gap_plan_keeps_published_pair_closed_but_export_incomplete():
    content = _read(EXPORT_GAP_PLAN)
    normalized = " ".join(content.split())

    assert "Status: execution-prep only; does **not** claim export storage/artifact handoff complete" in content
    assert "truthful artifact-worker published baseline / rollback pair for `blackbox-rust-export-worker` 已通过 `v0.2.12` / `v0.2.13` 闭合" in normalized
    assert "isolated local repo-head Rust export live proof 已记录" in normalized
    assert "isolated local repo-head export rollback discoverability supplement 已记录" in normalized
    assert "published `v0.2.13` exact-match artifact-worker smoke / same-artifact rollback truth 已记录" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert "worker-down / rust-only exact-match candidate evidence 也已记录" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert "published rollback export job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` 与 rust-only writer-attribution export job `dec6b422-735a-4eb3-9287-f7130923f9e9` 是分层证据" in normalized
    assert "shipped-path Rust-produced export artifact proof bundle under the normal export root" in normalized
    assert "Python stop-writing proof for export artifact creation" in normalized
    assert "completion-grade published/shipped rollback proof for that same export handoff" in normalized
    assert "external storage verdict for the claimed export transfer" in normalized


def test_export_proof_checklist_uses_closed_pair_as_baseline_not_missing_item():
    content = _read(EXPORT_PROOF_CHECKLIST)
    normalized = " ".join(content.split())

    assert "artifact-worker published baseline / rollback pair for `blackbox-rust-export-worker` is now closed via `v0.2.12` / `v0.2.13`" in normalized
    assert "published-tag restart drill now records image-tag rollback proof on that released pair" in normalized
    assert "published `v0.2.13` exact-match artifact-worker smoke audit now records the stronger shipped-path baseline on the running published drill" in normalized
    assert "published same-artifact rollback discoverability and worker-down / rust-only exact-match candidate evidence are now also recorded for that same Batch A lane" in normalized
    assert "the 2026-04-29 acceptance-gap audit keeps rollback job `9c21314f-9ada-4b8b-b0f9-fb867118ea04` distinct from rust-only writer attribution job `dec6b422-735a-4eb3-9287-f7130923f9e9`" in normalized
    assert "Need one evidence bundle showing" in content
    assert "Python `export_user_task` is no longer the artifact-writing lane" in normalized
    assert "The existing local repo-head rollback supplement is useful baseline evidence, but it does **not** satisfy this item by itself." in normalized
    assert "The published same-artifact rollback bundle is also useful baseline evidence" in normalized
    assert "recording rollback discoverability and rust-only writer attribution as distinct job-id layers" in normalized




def test_export_proof_harness_records_current_repo_local_attribution_anchors_but_keeps_non_python_gap_open():
    content = _read(EXPORT_PROOF_HARNESS)
    normalized = " ".join(content.split())

    assert "12-gateway-nginx-route-grep.txt" in normalized
    assert "db/rust_success_job_after_schema_fix.txt" in normalized
    assert "28-container-images-health-mounts-final.txt" in normalized
    assert "21-rollback-gateway-env.txt` plus `31-restored-gateway-env.txt` show the rollback drill only switched the gateway read lane between Rust and Python" in normalized
    assert "cannot be repackaged as same-artifact completion proof" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json" in normalized
    assert "closes the narrower **export same-artifact writer-attribution** slice" in normalized
    assert "guard against evidence-layer collapse, not acceptance of the full handoff" in normalized
    assert "not acceptance of the full handoff" in normalized


def test_export_runtime_attribution_map_records_artifact_backed_runtime_anchors():
    path = REPO_ROOT / ".omx/plans/phase-e-export-runtime-attribution-map-20260421.md"
    content = _read(path)
    normalized = " ".join(content.split())

    assert "## Artifact-backed anchors already captured" in content
    assert "12-gateway-nginx-route-grep.txt" in normalized
    assert "18-gateway-local-rust-export-trigger-after-schema-fix.json" in normalized
    assert "db/rust_success_job_after_schema_fix.txt" in normalized
    assert "28-container-images-health-mounts-final.txt" in normalized
    assert "still stop short of proving Python `export_user_task` did not write the same artifact" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert "same-artifact Python rollback discoverability for that Batch A lane" in normalized


def test_export_touchpoint_map_acknowledges_route_anchor_but_keeps_non_python_gap_open():
    path = REPO_ROOT / ".omx/plans/phase-e-export-touchpoint-map-20260421.md"
    content = _read(path)
    normalized = " ".join(content.split())

    assert "12-gateway-nginx-route-grep.txt" in normalized
    assert "explicit non-Python-writer proof is still missing" in normalized
    assert "published exact-match artifact-worker smoke / same-artifact rollback bundle now strengthens the Batch A baseline" in normalized

def test_export_proof_harness_distinguishes_local_live_proof_from_completion_grade_gap():
    content = _read(EXPORT_PROOF_HARNESS)
    normalized = " ".join(content.split())

    assert "isolated local repo-head Rust export live proof at `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`" in normalized
    assert "isolated local repo-head rollback discoverability supplement at `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`" in normalized
    assert "It still does **not** prove a completion-grade export storage/artifact handoff." in content
    assert "published rust-only exact-match export/backup now have same-artifact writer attribution" in normalized
    assert "the acceptance-gap audit now keeps that writer-attribution layer distinct from published rollback discoverability" in normalized
    assert "export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact" in normalized
    assert "the already-recorded local repo-head live proof bundle by itself" in normalized
    assert "the already-recorded local rollback-discoverability supplement by itself" in normalized


def test_backup_post_producer_plan_keeps_published_pair_closed_but_backup_incomplete():
    content = _read(BACKUP_POST_PRODUCER_PLAN)
    normalized = " ".join(content.split())

    assert "Status: execution-prep only; does **not** claim backup storage/artifact handoff complete" in content
    assert "truthful artifact-worker published baseline / rollback pair for `blackbox-rust-backup-worker` 已通过 `v0.2.12` / `v0.2.13` 闭合" in normalized
    assert "isolated local repo-head Rust backup live proof 已记录" in normalized
    assert "isolated local repo-head backup rollback discoverability supplement 已记录" in normalized
    assert "published `v0.2.13` exact-match artifact-worker smoke / same-artifact rollback truth 已记录" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json" in normalized
    assert ".omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json" in normalized
    assert "worker-down / rust-only exact-match candidate evidence 也已记录；restore 仍在该 rust-only drill 中返回 502" in normalized
    assert ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json" in normalized
    assert "published rollback backup job `ffa2a505-060b-494a-8b37-a236a1b44f49` 与 rust-only writer-attribution backup job `c6c83981-d287-4f81-a9f9-2467fbe7297a` 是分层证据" in normalized
    assert "Rust-produced backup archive visibility parity on the shipped path" in normalized
    assert "Python no-longer-writes proof for backup archive/storage ownership" in normalized
    assert "external storage sign-off for the claimed backup transfer" in normalized
    assert "not only the repo-local probe, the already-closed published pair, or the local rollback supplement, produced the archive" in normalized
