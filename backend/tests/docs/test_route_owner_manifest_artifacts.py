from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
DEPLOY_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
HYBRID_OWNER_CHAIN_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/hybrid_candidate_domain_owner_chain_contracts.json"
)
RUNTIME_DOMAIN_OWNERSHIP_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/runtime_domain_ownership_contracts.json"
)

DOMAIN_LABELS = {
    "chat_message_stream": "chat message stream write path",
    "token_usage_ledger": "token usage ledger write path",
    "memory_writeback": "memory writeback producer / consumer primitives",
    "export_artifact": "export artifact internal runtime primitive",
    "backup_artifact": "backup artifact internal runtime primitive",
    "restore_trigger": "restore trigger internal runtime primitive",
}

TRAFFIC_OWNER_PREFIXES = {
    "hybrid_exact_export_trigger": "hybrid exact-match gateway route",
    "hybrid_exact_backup_trigger": "hybrid exact-match gateway route",
    "hybrid_exact_restore_trigger": "hybrid exact-match gateway route",
}


def _read(path: Path) -> str:
    return path.read_text()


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


def test_manifest_candidate_snapshot_matches_hybrid_owner_chain_fixture():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    snapshot_rows = _table_rows(
        manifest,
        "## Current implemented candidate-write owner snapshot",
    )
    fixture_rows = json.loads(_read(HYBRID_OWNER_CHAIN_FIXTURE))["candidate_domains"]

    assert len(snapshot_rows) == len(fixture_rows)

    rows_by_label = {row["Candidate domain"]: row for row in snapshot_rows}
    for fixture_row in fixture_rows:
        label = DOMAIN_LABELS[fixture_row["domain"]]
        manifest_row = rows_by_label[label]

        expected_traffic_prefix = TRAFFIC_OWNER_PREFIXES.get(
            fixture_row["traffic_owner"],
            fixture_row["traffic_owner"],
        )
        assert manifest_row["Traffic owner"].lower().startswith(
            expected_traffic_prefix
        )
        assert manifest_row["DB write owner"].lower().startswith(
            fixture_row["db_write_owner"]
        )

        expected_emitter = fixture_row["job_emitter_owner"]
        if expected_emitter == "n/a":
            assert manifest_row["Job emitter owner"] == "n/a"
        else:
            assert manifest_row["Job emitter owner"].lower().startswith(
                expected_emitter
            )

        assert manifest_row["Scheduler owner"] == fixture_row["scheduler_owner"]
        assert manifest_row["Rollback target"].lower() == fixture_row[
            "rollback_target"
        ]


def test_manifest_candidate_snapshot_keeps_backup_artifact_internal_runtime_narrow():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    snapshot_rows = _table_rows(
        manifest,
        "## Current implemented candidate-write owner snapshot",
    )
    backup_row = {
        row["Candidate domain"]: row for row in snapshot_rows
    }["backup artifact internal runtime primitive"]

    assert backup_row["Traffic owner"].startswith(
        "hybrid exact-match gateway route for public `POST /api/v1/data/backup`"
    )
    assert backup_row["DB write owner"].lower().startswith("rust")
    assert backup_row["Job emitter owner"].lower().startswith("rust")
    assert backup_row["Scheduler owner"] == "rust"
    assert backup_row["Rollback target"] == "Python"
    assert "Rust now owns manual + cron backup producer entrypoints" in backup_row["Traffic owner"]
    assert "repo-local Rust archive/list parity exists through `write_storage_archive(...)`" in backup_row["Notes"]
    assert "live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned" in backup_row["Notes"]


def test_manifest_keeps_non_candidate_blockers_explicit():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    excluded_rows = _table_rows(manifest, "## Explicitly excluded from Phase 3")
    reasons_by_domain = {row["Domain"]: row["Reason"] for row in excluded_rows}

    assert (
        reasons_by_domain["backup/export/restore"]
        == "storage/artifact ownership remains Python until storage ADR approval"
    )
    assert (
        reasons_by_domain["full cron runtime"]
        == "blocked on job semantics ADR and scheduler uniqueness proof"
    )


def test_manifest_keeps_public_route_owner_narrow_until_explicit_expansion():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    deploy_review = _read(DEPLOY_REVIEW)
    domain_rows = _table_rows(manifest, "## Domain manifest v0")

    assert len(domain_rows) >= 10
    for row in domain_rows:
        assert row["Rollback target"] == "Python"
        route = row["Route prefix / domain"]
        if "media/image pipeline" in route:
            assert row["Traffic mode"] == "production with candidate_write internal helpers"
        else:
            assert row["Traffic mode"] == "production"
        if (
            "/api/v1/auth" in route
            or "backup public-read GET family" in route
            or "export trigger + download" in route
            or "backup trigger (`POST /backup`)" in route
            or "restore trigger (`POST /restore`)" in route
            or "frontend error report create" in route
            or "token usage read + manual aggregate API" in route
            or "user profile CRUD/default" in route
        ):
            assert "hybrid" in row["Traffic owner"].lower()
        else:
            assert row["Traffic owner"] == "Python"

    assert (
        "the current route-owner switch artifact is still narrow: public `/api/`"
        in deploy_review
    )
    assert "traffic remains Python-owned" in deploy_review


def test_broader_route_owner_expansion_stays_blocked_until_manifest_changes():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    deploy_review = _read(DEPLOY_REVIEW)
    readme = _read(BACKEND_RUST_README)
    normalized_readme = " ".join(readme.split())
    allowed_rows = _table_rows(manifest, "## Phase 3 candidate domains only")

    assert len(allowed_rows) == 3
    assert {row["Candidate domain"] for row in allowed_rows} == {
        "chat message stream write path",
        "token usage ledger write path",
        "memory writeback producer / consumer primitives",
    }
    assert "keep the deploy split gate hard for any broader route-owner expansion;" in readme
    assert (
        "keep broad public `/api/` route ownership, storage/artifact ownership, "
        "and Python retirement blocked until those approval and rehearsal gates "
        "are satisfied." in normalized_readme
    )
    assert "It is still not ready for broad Rust production-write ownership." in deploy_review
    assert "explicit route-owner expansion beyond the currently narrow" in deploy_review


def test_table_fill_orchestration_stays_python_owned_outside_phase3_scope():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    readme = _read(BACKEND_RUST_README)
    normalized_readme = " ".join(readme.split())

    excluded_rows = _table_rows(manifest, "## Explicitly excluded from Phase 3")
    reasons_by_domain = {row["Domain"]: row["Reason"] for row in excluded_rows}
    snapshot_rows = _table_rows(
        manifest,
        "## Current implemented candidate-write owner snapshot",
    )
    memory_writeback_row = {
        row["Candidate domain"]: row for row in snapshot_rows
    }["memory writeback producer / consumer primitives"]

    assert (
        reasons_by_domain["table-fill application / auto-fill orchestration"]
        == "not part of post-chat memory-writeback producer / consumer primitives; remains Python-owned outside current Phase 3 allowed-domain scope"
    )
    assert "table-fill application / auto-fill orchestration remain Python-owned" in memory_writeback_row["Notes"]
    assert (
        "What still remains explicitly Python-owned is now mostly **outside this approved Phase 3 narrow scope**:"
        in normalized_readme
    )
    assert "- table-fill application / auto-fill orchestration" in readme
    assert "- broader job runtime / scheduler ownership" in readme


def test_cron_and_scheduler_ownership_stay_python_only_until_gate_changes():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)

    excluded_rows = _table_rows(manifest, "## Explicitly excluded from Phase 3")
    reasons_by_domain = {row["Domain"]: row["Reason"] for row in excluded_rows}

    assert (
        reasons_by_domain["full cron runtime"]
        == "blocked on job semantics ADR and scheduler uniqueness proof"
    )
    assert (
        reasons_by_domain["moments / diary cron domains"]
        == "cron and auto-post semantics still Python-owned"
    )
    assert "- broader job runtime / scheduler ownership" in readme
    assert "2. job runtime ownership" in deploy_review
    assert "3. scheduler ownership" in deploy_review


def test_manifest_snapshot_stays_pre_approval_until_live_route_owner_artifact_exists():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    deploy_review = _read(DEPLOY_REVIEW)
    normalized_manifest = " ".join(manifest.split())

    assert "Status: draft v0" in manifest
    assert (
        "not a statement that the full route has already been globally approved "
        "for production ownership transfer." in normalized_manifest
    )
    assert "current draft narrow route-owner switch scaffold has now been exercised" in deploy_review
    assert "no **approved** route-owner manifest / switch artifact" in deploy_review


def test_manifest_owner_chain_rules_keep_rollback_emitter_and_storage_guards_explicit():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    normalized_manifest = " ".join(manifest.split())

    assert (
        "A domain row must not list both Python and Rust as production write owner."
        in manifest
    )
    assert (
        "If traffic owner becomes Rust for a domain, rollback target must "
        "remain explicit and operator-rehearsable." in normalized_manifest
    )
    assert (
        "If job emitter owner becomes Rust, proof of Python emitter shutdown must "
        "be linked before the cutover is approved." in normalized_manifest
    )
    assert (
        "If storage/artifact owner changes, the storage migration ADR must be "
        "linked in the evidence column." in normalized_manifest
    )


def test_auth_route_manifest_evidence_stays_specific_and_python_rollback_scoped():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    domain_rows = _table_rows(manifest, "## Domain manifest v0")
    auth_row = next(
        row
        for row in domain_rows
        if "/api/v1/auth" in row["Route prefix / domain"]
    )

    assert auth_row["Traffic owner"] == "hybrid (gateway default → Rust)"
    assert auth_row["Rollback target"] == "Python"
    assert auth_row["DB write owner"] == "hybrid (Rust public handlers; Python router still mounted)"
    assert "location ^~ /api/v1/auth/" in auth_row["Evidence"]
    assert "AUTH_API_UPSTREAM" in auth_row["Evidence"]
    assert "DEFAULT_API_UPSTREAM" in auth_row["Evidence"]
    assert "location /api/" in auth_row["Evidence"]
    assert "without widening auth hybrid into broad `/api` owner flip" in auth_row[
        "Evidence"
    ]
    assert "backend/app/routers/auth.py" in auth_row["Evidence"]


def test_backup_restore_followup_guard_keeps_public_data_routes_python_owned():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    runtime_fixture = json.loads(_read(RUNTIME_DOMAIN_OWNERSHIP_FIXTURE))
    domain_rows = _table_rows(manifest, "## Domain manifest v0")

    backup_public_row = next(
        row
        for row in domain_rows
        if "backup public-read GET family" in row["Route prefix / domain"]
    )
    assert backup_public_row["Traffic owner"] == "hybrid (gateway default → Rust)"
    assert backup_public_row["DB write owner"] == "hybrid (Rust public-read query handlers; Python router still mounted for rollback)"
    assert backup_public_row["Job emitter owner"] == "Python"
    assert backup_public_row["Scheduler owner"] == "Python"
    assert backup_public_row["Storage / artifact owner"] == "Python"
    assert backup_public_row["Rollback target"] == "Python"

    followup_surface = next(
        item
        for item in runtime_fixture["ownership_surfaces"]
        if item["domain"] == "backup_restore_vector_rebuild_followup"
    )
    assert followup_surface["surface"] == "internal_control_plane"
    assert followup_surface["owner"] == "rust"
    assert "warning aggregation" in followup_surface["notes"]
    assert "storage/artifact rollback" in followup_surface["notes"]


def test_backup_shadow_control_plane_guard_keeps_public_data_routes_python_owned():
    manifest = _read(ROUTE_OWNER_MANIFEST)
    readme = _read(BACKEND_RUST_README)
    blockers = _read(PHASE5_BLOCKERS)
    runtime_fixture = json.loads(_read(RUNTIME_DOMAIN_OWNERSHIP_FIXTURE))
    domain_rows = _table_rows(manifest, "## Domain manifest v0")

    backup_public_row = next(
        row
        for row in domain_rows
        if "backup public-read GET family" in row["Route prefix / domain"]
    )
    assert backup_public_row["Traffic owner"] == "hybrid (gateway default → Rust)"
    assert backup_public_row["DB write owner"] == "hybrid (Rust public-read query handlers; Python router still mounted for rollback)"
    assert backup_public_row["Job emitter owner"] == "Python"
    assert backup_public_row["Scheduler owner"] == "Python"
    assert backup_public_row["Storage / artifact owner"] == "Python"
    assert backup_public_row["Rollback target"] == "Python"

    shadow_row = next(
        item
        for item in runtime_fixture["ownership_surfaces"]
        if item["domain"] == "backup_public_read_shadow_control_plane"
    )
    assert shadow_row["surface"] == "internal_control_plane"
    assert shadow_row["owner"] == "rust"
    assert "public /api/v1/data traffic" in shadow_row["notes"]
    assert "storage ownership" in shadow_row["notes"]
    assert "rollback target" in shadow_row["notes"]

    backup_trigger_row = next(
        row
        for row in domain_rows
        if "backup trigger (`POST /backup`)" in row["Route prefix / domain"]
    )
    assert backup_trigger_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
    assert backup_trigger_row["Storage / artifact owner"] == "Python"

    restore_trigger_row = next(
        row
        for row in domain_rows
        if "restore trigger (`POST /restore`)" in row["Route prefix / domain"]
    )
    assert restore_trigger_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
    assert restore_trigger_row["Job emitter owner"] == "Rust"
    assert restore_trigger_row["Scheduler owner"] == "Python"
    assert restore_trigger_row["Storage / artifact owner"] == "Python"

    restore_import_row = next(
        row
        for row in domain_rows
        if "restore/import writes except trigger" in row["Route prefix / domain"]
    )
    assert restore_import_row["Traffic owner"] == "Python"
    assert restore_import_row["Storage / artifact owner"] == "Python"

    normalized_readme = " ".join(readme.split())
    assert (
        "backup public-read shadow compare remains a Rust **internal control-plane only** surface"
        in normalized_readme
    )
    assert "backup/export/restore writes, download/file-serving, storage ownership, and rollback target remain Python-owned" in blockers
    assert "exact restore trigger ingress/job emission is the only restore write exception" in blockers
