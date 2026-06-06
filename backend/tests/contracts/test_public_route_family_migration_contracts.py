import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MATRIX_FIXTURE = json.loads(
    (FIXTURES_DIR / "public_route_family_migration_contracts.json").read_text()
)


def _row(route_family: str) -> dict:
    return next(
        item
        for item in MATRIX_FIXTURE["contracts"]
        if item["route_family"] == route_family
    )


def test_public_route_family_matrix_names_current_route_families_in_order():
    route_families = [item["route_family"] for item in MATRIX_FIXTURE["contracts"]]

    assert route_families == [
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/data restore/import writes except trigger",
        "/api/v1/conversations + chat import",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE",
        "/api/v1/characters create/update residual except memory toggles",
        "/api/v1/memory",
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
        "/api/v1/usage/tokens",
        "/api/v1/user-profiles",
        "/api/v1/media",
        "/api/v1/moments + /api/v1/diary",
        "/api/v1/calendar anniversary writes",
        "/api/v1/calendar month/festival reads",
        "/api/v1/stickers",
        "/api/v1/admin*",
    ]


def test_public_route_family_matrix_keeps_hybrid_exceptions_narrow():
    for route_family in [
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/conversations + chat import",
        "/api/v1/memory",
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
        "/api/v1/usage/tokens",
        "/api/v1/user-profiles",
        "/api/v1/media",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE",
        "/api/v1/calendar anniversary writes",
        "/api/v1/calendar month/festival reads",
        "/api/v1/stickers",
        "/api/v1/moments + /api/v1/diary",
        "/api/v1/admin*",
    ]:
        row = _row(route_family)
        assert row["traffic_owner"].startswith("hybrid")
        assert row["rollback_target"].startswith("Python")
        assert row["cutover_ready"] is False
        assert "broad /api" in row["stop_line"]

    restore = _row("/api/v1/data restore trigger")
    assert restore["storage_artifact_owner"] == "Python"
    assert "restore runtime" in restore["stop_line"]
    assert "uploads extraction" in restore["stop_line"]


def test_public_route_family_matrix_keeps_remaining_families_python_owned():
    remaining = [
        "/api/v1/characters create/update residual except memory toggles",
    ]

    for route_family in remaining:
        row = _row(route_family)
        assert row["traffic_owner"] == "Python"
        assert row["rollback_target"] == "Python"
        assert "DEFAULT_API_UPSTREAM" in row["gateway_surface"]
        assert row["cutover_ready"] is False


def test_public_route_family_matrix_identifies_blocked_dependency_lanes():
    memory = _row("/api/v1/memory")
    media = _row("/api/v1/media")
    moments_diary = _row("/api/v1/moments + /api/v1/diary")
    provider = _row(
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )
    character_memory_toggle = _row("/api/v1/characters memory-toggle writes")
    character_read = _row("/api/v1/characters list/detail + exact DELETE")
    characters = _row("/api/v1/characters create/update residual except memory toggles")
    conversation = _row("/api/v1/conversations + chat import")

    assert "table_fill/all" in memory["stop_line"]
    assert "Memory hybrid routes" in memory["stop_line"]
    assert "exact vector-clear DELETE" in memory["stop_line"]
    assert (
        "gateway-routed Rust GET/OPTIONS vector list/page/detail, existing table-scheme list, existing table-fill scheme list handlers, and exact Rust DELETE"
        in memory["rust_public_surface"]
    )
    assert (
        "internal table-fill scheme/block, auto-config upsert, and table-scheme create/update/delete/duplicate preflights, vector-clear preflight"
        in memory["rust_public_surface"]
    )
    assert memory["traffic_owner"].startswith("hybrid")
    assert "RUST_API_UPSTREAM" in memory["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}" in memory["gateway_surface"]
    assert "only vector-clear DELETE is Rust-owned among memory writes" in memory["gateway_surface"]
    assert "memory CRUD/table-scheme/table-fill/rebuild/status/runtime" in memory["gateway_surface"]
    assert "auto-fill config PUT ownership" in memory["stop_line"]
    assert "table-scheme create/update/delete/duplicate ownership" in memory["stop_line"]
    assert "default table-scheme ensure/create/demotion" in memory["stop_line"]
    assert "vector-clear ownership covers chat_memory_vectors delete" in memory["stop_line"]
    assert "embedding lock reset" in memory["stop_line"]
    assert "memory audit log write only for DELETE" in memory["stop_line"]
    assert "auto_fill_if_due orchestration" in memory["stop_line"]
    assert "default table-fill scheme creation/legacy block patching" in memory["stop_line"]
    assert media["traffic_owner"].startswith("hybrid")
    assert "GET/OPTIONS /api/v1/media -> RUST_API_UPSTREAM" in media["gateway_surface"]
    assert "/api/v1/media/{media_id}" in media["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in media["gateway_surface"]
    assert "storage/artifact handoff" in media["stop_line"]
    assert "gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list handler" in media["rust_public_surface"]
    assert (
        "direct Rust sidecar POST /api/v1/media/upload multipart upload capability plus GET and DELETE "
        "/api/v1/media/{media_id} file-serving/delete route registration"
        in media["rust_public_surface"]
    )
    assert "upload/serve/delete route ownership" in media["stop_line"]
    assert "unauthenticated /api/v1/media/{media_id} file-serving handoff" in media["stop_line"]
    assert "route-family-complete /api/v1/media cutover" in media["stop_line"]
    admin = _row("/api/v1/admin*")
    assert "GET/OPTIONS admin read handlers" in admin[
        "rust_public_surface"
    ]
    assert "PATCH /api/v1/admin/model-task-defaults/{task_type} assignment handler" in admin[
        "rust_public_surface"
    ]
    assert "GET/PATCH/OPTIONS system-settings handler" in admin[
        "rust_public_surface"
    ]
    assert "POST/OPTIONS error-log cleanup trigger" in admin[
        "rust_public_surface"
    ]
    assert "no broad Rust admin write, admin model-preset validation, delete, or cleanup worker/runtime owner" in admin[
        "rust_public_surface"
    ]
    assert "GET/PATCH/OPTIONS /api/v1/admin/system-settings" in admin["gateway_surface"]
    assert "POST/OPTIONS /api/v1/admin/error-logs/cleanup" in admin["gateway_surface"]
    assert "PATCH/GET/OPTIONS /api/v1/admin/model-task-defaults/{task_type}" in admin["gateway_surface"]
    assert "non-allowed-method fallback to DEFAULT_API_UPSTREAM" in admin["gateway_surface"]
    assert "admin user create/update/delete" in admin["gateway_surface"]
    assert "Rust for error-log cleanup trigger enqueue" in admin["job_emitter_owner"]
    assert admin["traffic_owner"].startswith("hybrid")
    assert "not broad admin user/model/settings write ownership" in admin["stop_line"]
    assert "not broad admin audit-write transfer" in admin["stop_line"]
    assert "not error-log cleanup worker/runtime" in admin["stop_line"]
    assert "memory-toggle write exception only" in character_memory_toggle["parity_status"]
    assert "RUST_API_UPSTREAM" in character_memory_toggle["gateway_surface"]
    assert "character list/detail reads are tracked" in character_memory_toggle["stop_line"]
    assert "gateway-routed Rust GET/OPTIONS list/detail route registration" in character_read["rust_public_surface"]
    assert character_read["traffic_owner"].startswith("hybrid")
    assert "RUST_API_UPSTREAM" in character_read["gateway_surface"]
    assert provider["traffic_owner"].startswith("hybrid")
    assert "GET/OPTIONS /api/v1/prompts/variables" in provider["gateway_surface"]
    assert "RUST_API_UPSTREAM" in provider["gateway_surface"]
    assert "GET/POST/OPTIONS /api/v1/providers/credentials" in provider["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}" in provider["gateway_surface"]
    assert "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate" in provider["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in provider["gateway_surface"]
    assert "prompt variables/templates/schemes GET/OPTIONS" in provider["stop_line"]
    assert "GET/OPTIONS hybrids" in provider["stop_line"]
    assert "prompt template CRUD write ownership" in provider["stop_line"]
    assert "prompt-scheme write ownership" in provider["stop_line"]
    assert "exact Rust DELETE is gateway-routed" in characters["rust_public_surface"]
    assert "no Rust character create/update gateway route owner" in characters["rust_public_surface"]
    assert characters["traffic_owner"] == "Python"
    assert "permission-write behavior beyond exact owned delete" in characters["stop_line"]
    assert "character create/update writes" in characters["stop_line"]
    assert conversation["traffic_owner"].startswith("hybrid")
    assert "GET/OPTIONS /api/v1/conversations" in conversation["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in conversation["gateway_surface"]
    assert "chat import, SSE" in conversation["parity_status"]
    assert "branch-switch mutation or conversation CRUD write transfer" in conversation["stop_line"]
    assert moments_diary["traffic_owner"].startswith("hybrid")
    assert "GET/OPTIONS /api/v1/diary" in moments_diary["gateway_surface"]
    assert "/api/v1/moments/feed" in moments_diary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in moments_diary["gateway_surface"]
    assert "gateway-routed Rust GET/OPTIONS /api/v1/diary" in moments_diary["rust_public_surface"]
    assert "GET/OPTIONS diary read and moments feed/interactions" in moments_diary["parity_status"]
    assert "diary generation ownership" in moments_diary["stop_line"]
    assert "moments like/comment/generate ownership" in moments_diary["stop_line"]
    assert "Rust scheduler" in moments_diary["stop_line"]
    calendar_anniversary_writes = _row("/api/v1/calendar anniversary writes")
    assert "anniversary write exception only" in calendar_anniversary_writes["parity_status"]
    assert "RUST_API_UPSTREAM" in calendar_anniversary_writes["gateway_surface"]
    assert "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_anniversary_writes["gateway_surface"]
    assert "calendar month/festival reads are tracked" in calendar_anniversary_writes["stop_line"]

    calendar_reads = _row("/api/v1/calendar month/festival reads")
    assert calendar_reads["traffic_owner"].startswith("hybrid")
    assert "festival parity" in calendar_reads["parity_status"]
    assert "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_reads["gateway_surface"]
    assert "broad /api cutover" in calendar_reads["stop_line"]

    stickers = _row("/api/v1/stickers")
    assert stickers["traffic_owner"].startswith("hybrid")
    assert "RUST_API_UPSTREAM" in stickers["gateway_surface"]
    assert "/api/v1/stickers/auto-tag -> DEFAULT_API_UPSTREAM" in stickers["gateway_surface"]
    assert "gateway-routed Rust sticker CRUD/search/match exceptions exist" in stickers["parity_status"]
    assert "/api/v1/stickers/auto-tag remains Python-owned" in stickers["stop_line"]
    assert "gateway-routed Rust provider credential list/detail/create/delete/official-validation" in provider["rust_public_surface"]
    assert "POST/OPTIONS model-preset validation" in provider["rust_public_surface"]
    assert "model-preset validation POST" in provider["parity_status"]
    assert "no model-preset CRUD write gateway owner" in provider["rust_public_surface"]
    assert "render-preview POST sidecar" in provider["rust_public_surface"]
    assert "prompt template/block/scheme write sidecars" in provider["rust_public_surface"]
    assert "settings assignment PATCH" in provider["rust_public_surface"]
    assert "settings assignment PATCH gateway exception" in provider["parity_status"]
    assert "model-preset CRUD write ownership" in provider["parity_status"]
    assert "production preview/token owner" in provider["parity_status"]
    assert "settings assignment full settings ownership" in provider["parity_status"]
    assert "prompt-scheme write ownership remain Python" in provider[
        "parity_status"
    ]
    assert "Provider credential list/detail/create/delete/official-validation" in provider["stop_line"]
    assert "not full provider/prompt/model/settings write ownership transfer" in provider["stop_line"]
    assert "not broad /api cutover" in provider["stop_line"]
    assert "public HTTPS-only custom base_url validation" in provider["stop_line"]


def test_public_route_family_matrix_keeps_media_residual_routes_explicit():
    media = _row("/api/v1/media")

    assert media["phase_f_batch"] == (
        "F-E/F-F media metadata-list exact exception; Rust sidecar upload, file-serving, "
        "and delete registrations are live below gateway owner transfer, while upload/delete "
        "remain Python-owned at the gateway boundary"
    )
    assert media["readiness_mode"] == "shadow"
    assert media["traffic_owner"] == (
        "hybrid (metadata-list exact GET/OPTIONS -> Rust; Python router still owns "
        "upload/delete/file-serving/generated-image runtime)"
    )
    assert media["db_owner"].startswith(
        "Python production public writes; Rust metadata-list read only"
    )
    assert media["db_write_owner"].startswith(
        "Python production public writes; Rust metadata-list read only"
    )
    assert media["storage_owner"] == "Python"
    assert media["storage_artifact_owner"] == "Python"
    assert media["rollback_target"] == (
        "Python via removing the exact /api/v1/media nginx exception or routing it "
        "to DEFAULT_API_UPSTREAM"
    )
    assert "GET/OPTIONS /api/v1/media -> RUST_API_UPSTREAM exact-match" in media[
        "gateway_surface"
    ]
    assert "/api/v1/media/{media_id}" in media["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in media["gateway_surface"]
    assert (
        "direct Rust sidecar POST /api/v1/media/upload multipart upload capability plus "
        "GET and DELETE /api/v1/media/{media_id} file-serving/delete route registration"
        in media["rust_public_surface"]
    )
    assert "no Rust media upload/delete/file-serving production route owner" in media[
        "rust_public_surface"
    ]
    assert "upload/serve/delete route ownership" in media["stop_line"]
    assert "generated-image storage" in media["stop_line"]
    assert "storage/artifact handoff" in media["stop_line"]
    assert "route-family-complete /api/v1/media cutover" in media["stop_line"]
