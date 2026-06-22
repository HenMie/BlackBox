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
        "/api/v1/data import trigger",
        "/api/v1/data restore/import runtime closeout residuals",
        "/api/v1/conversations + chat import",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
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


def test_public_route_family_matrix_records_auth_as_rust_owned_without_python_rollback():
    auth = _row("/api/v1/auth")

    assert auth["traffic_owner"] == (
        "Rust-owned route-family (AUTH_API_UPSTREAM defaults to Rust; "
        "no mounted Python auth rollback target)"
    )
    assert auth["rollback_target"].startswith("No Python auth rollback target")
    assert auth["cutover_ready"] is False
    assert "broad /api" in auth["stop_line"]
    assert "Python retirement" in auth["stop_line"]


def test_public_route_family_matrix_records_error_reports_as_rust_owned_without_python_rollback():
    error_reports = _row("/api/v1/error-reports")

    assert error_reports["traffic_owner"] == (
        "Rust-owned route-family (ERROR_REPORTS_API_UPSTREAM exact exception -> Rust; "
        "no mounted Python error-report rollback target)"
    )
    assert error_reports["python_router"] == (
        "backend/app/routers/error_reports.py (compatibility/reference only; not mounted)"
    )
    assert error_reports["db_write_owner"] == (
        "Rust public error-report create handler; Python error-report router not mounted"
    )
    assert error_reports["rollback_target"].startswith(
        "No Python error-report rollback target"
    )
    assert error_reports["readiness_mode"] == "route_family_retired_python_rollback"
    assert error_reports["cutover_ready"] is False
    assert "long-tail admin error-log CRUD cutover" in error_reports["stop_line"]
    assert "broad admin/runtime transfer beyond maintenance cleanup" in error_reports["stop_line"]
    assert "broad /api" in error_reports["stop_line"]
    assert "runtime/scheduler handoff outside maintenance cleanup" in error_reports["stop_line"]
    assert "approval/review closure" in error_reports["stop_line"]
    assert "Python retirement" in error_reports["stop_line"]


def test_public_route_family_matrix_records_user_profiles_as_rust_owned_without_python_rollback():
    user_profiles = _row("/api/v1/user-profiles")

    assert user_profiles["traffic_owner"] == (
        "Rust-owned route-family (RUST_API_UPSTREAM exact-prefix exception; "
        "no mounted Python user-profile rollback target)"
    )
    assert user_profiles["rollback_target"].startswith("No Python user-profile rollback target")
    assert user_profiles["readiness_mode"] == "route_family_retired_python_rollback"
    assert user_profiles["cutover_ready"] is False
    assert "broad /api" in user_profiles["stop_line"]
    assert "non-user-profile Python router retirement" in user_profiles["stop_line"]
    assert "Python retirement" in user_profiles["stop_line"]


def test_public_route_family_matrix_records_token_usage_as_rust_owned_without_python_rollback():
    token_usage = _row("/api/v1/usage/tokens")

    assert token_usage["traffic_owner"] == (
        "Rust-owned route-family (TOKEN_USAGE_API_UPSTREAM defaults to Rust; "
        "no mounted Python token-usage rollback target)"
    )
    assert token_usage["rollback_target"].startswith("No Python token-usage rollback target")
    assert token_usage["readiness_mode"] == "route_family_retired_python_rollback"
    assert token_usage["cutover_ready"] is False
    assert "chat token ledger write/runtime ownership outside this public read/manual aggregate prefix" in token_usage["stop_line"]
    assert "broad /api" in token_usage["stop_line"]
    assert "other Python router retirement" in token_usage["stop_line"]
    assert "Python retirement" in token_usage["stop_line"]


def test_public_route_family_matrix_records_provider_model_prompt_as_rust_owned_without_python_rollback():
    provider = _row(
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )

    assert provider["traffic_owner"] == (
        "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; "
        "no mounted Python provider/model/prompt/settings rollback target)"
    )
    assert provider["rollback_target"] == (
        "No Python provider/model/prompt/settings rollback target; "
        "restore reviewed Python route targets or approved service before rollback"
    )
    assert provider["readiness_mode"] == "route_family_retired_python_rollback"
    assert provider["storage_owner"] == "n/a"
    assert provider["storage_artifact_owner"] == "n/a"
    assert provider["cutover_ready"] is False
    assert "broad /api" in provider["stop_line"]
    assert "admin model-preset/admin task-default widening" in provider["stop_line"]
    assert "Python retirement" in provider["stop_line"]


def test_public_route_family_matrix_keeps_hybrid_exceptions_narrow():
    backup_public_read = _row("/api/v1/data backup public-read GET family")
    assert backup_public_read["traffic_owner"] == (
        "Rust-owned route-family (backup public-read/download/status GETs -> Rust; "
        "no mounted Python /api/v1/data public ingress rollback target)"
    )
    assert backup_public_read["python_router"].endswith(
        "public-read/download/status GET handlers not mounted)"
    )
    assert backup_public_read["rollback_target"].startswith(
        "No mounted Python /api/v1/data public ingress rollback target"
    )
    assert backup_public_read["readiness_mode"] == "route_family_retired_python_rollback"
    assert "GET/OPTIONS /api/v1/data/export/{job_id}/download" in backup_public_read[
        "gateway_surface"
    ]
    assert "exact POST backup/export/restore/import public ingress also routes to Rust" in backup_public_read["gateway_surface"]
    assert "public ingress is not mounted in Python FastAPI" in backup_public_read["stop_line"]
    assert "storage/artifact handoff" in backup_public_read["stop_line"]
    assert "broad /api" in backup_public_read["stop_line"]
    assert "Python retirement" in backup_public_read["stop_line"]

    export_trigger_download = _row("/api/v1/data export trigger + download")
    assert export_trigger_download["traffic_owner"] == (
        "Rust-owned route-family (exact POST /export and download GET -> Rust; "
        "no mounted Python export public ingress rollback target)"
    )
    assert export_trigger_download["rollback_target"].startswith(
        "No mounted Python POST /api/v1/data/export or export download rollback target"
    )
    assert "download GET are Rust-owned public ingress" in export_trigger_download[
        "parity_status"
    ]

    for route_family in [
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/data import trigger",
    ]:
        row = _row(route_family)
        assert row["traffic_owner"].startswith("Rust-owned route-family (exact")
        assert row["rollback_target"].startswith("No mounted Python POST /api/v1/data/")
        assert row["cutover_ready"] is False
        assert "broad /api" in row["stop_line"]

    for route_family in [
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
        "/api/v1/conversations + chat import",
        "/api/v1/stickers",
        "/api/v1/admin*",
        "/api/v1/media",
        "/api/v1/moments + /api/v1/diary",
        "/api/v1/memory",
    ]:
        row = _row(route_family)
        assert row["traffic_owner"].startswith(
            "Rust-owned public HTTP route-family"
            if route_family == "/api/v1/moments + /api/v1/diary"
            else "Rust-owned route-family"
        )
        if route_family == "/api/v1/admin*":
            assert "no mounted Python admin rollback target" in row["traffic_owner"]
            assert row["rollback_target"].startswith(
                "No mounted Python admin rollback target"
            )
        elif route_family == "/api/v1/conversations + chat import":
            assert "no mounted Python conversation/chat-import rollback target" in row[
                "traffic_owner"
            ]
            assert row["rollback_target"].startswith(
                "No Python conversation/chat-import rollback target"
            )
        elif route_family == "/api/v1/stickers":
            assert "no mounted Python sticker rollback target" in row["traffic_owner"]
            assert row["rollback_target"].startswith(
                "No mounted Python sticker rollback target"
            )
        elif route_family == "/api/v1/media":
            assert "no mounted Python media rollback target" in row["traffic_owner"]
            assert row["rollback_target"].startswith(
                "No Python media rollback target"
            )
        elif route_family == "/api/v1/moments + /api/v1/diary":
            assert row["traffic_owner"].startswith(
                "Rust-owned public HTTP route-family"
            )
            assert "no mounted Python diary/moments rollback target" in row[
                "traffic_owner"
            ]
            assert row["rollback_target"].startswith(
                "No Python diary/moments route rollback target"
            )
        elif route_family == "/api/v1/memory":
            assert "no mounted Python memory rollback target" in row["traffic_owner"]
            assert row["rollback_target"].startswith(
                "No mounted Python memory rollback target"
            )
        else:
            assert "no mounted Python characters rollback target" in row["traffic_owner"]
            assert row["rollback_target"].startswith("No Python characters rollback target")
        assert row["cutover_ready"] is False
        assert "broad /api" in row["stop_line"]

    restore = _row("/api/v1/data restore trigger")
    assert restore["storage_artifact_owner"] == "Python"
    assert "restore runtime" in restore["stop_line"]
    assert "uploads extraction" in restore["stop_line"]

    import_trigger = _row("/api/v1/data import trigger")
    assert import_trigger["traffic_owner"] == (
        "Rust-owned route-family (exact import trigger exception -> Rust; "
        "no mounted Python import public ingress rollback target)"
    )
    assert (
        "POST/OPTIONS /api/v1/data/import -> RUST_API_UPSTREAM"
        in import_trigger["gateway_surface"]
    )
    assert import_trigger["rollback_target"].startswith(
        "No mounted Python POST /api/v1/data/import rollback target"
    )
    assert "ImportResponse shape" in import_trigger["parity_status"]
    assert "temp cleanup" in import_trigger["parity_status"]
    assert "restore/import runtime closeout beyond this route" in import_trigger["stop_line"]
    assert "scheduler/runtime handoff" in import_trigger["stop_line"]
    assert "storage/artifact handoff" in import_trigger["stop_line"]
    assert "Python retirement" in import_trigger["stop_line"]

    restore_import = _row("/api/v1/data restore/import runtime closeout residuals")
    assert restore_import["traffic_owner"].startswith(
        "Python for restore/import runtime closeout residuals"
    )
    assert "exact backup/export/restore/import triggers can land on Rust" in restore_import["stop_line"]


def test_public_route_family_matrix_keeps_remaining_families_python_owned():
    remaining = []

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
    character_crud = _row("/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles")
    characters = _row("/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles")
    conversation = _row("/api/v1/conversations + chat import")

    assert "table_fill/all" in memory["stop_line"]
    assert "Memory public route-family Python rollback dependency is retired" in memory["stop_line"]
    assert "exact vector-clear DELETE" in memory["stop_line"]
    assert (
        "gateway-routed Rust GET/OPTIONS vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization handlers, public table-fill generate/apply handlers, public table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder handlers, auto-fill config GET/PUT handlers, health/audit/visibility support handlers, memory record CRUD/search/AI-update handlers, writeback status polling and writeback-progress SSE handlers, and exact Rust DELETE"
        in memory["rust_public_surface"]
    )
    assert (
        "internal table-fill scheme/block and auto-config upsert preflights, vector-clear preflight"
        in memory["rust_public_surface"]
    )
    assert "Rust public memory rebuild estimate/start/active/status/cancel control-plane handlers" in memory["rust_public_surface"]
    assert memory["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python memory rollback target" in memory["traffic_owner"]
    assert memory["rollback_target"].startswith("No mounted Python memory rollback target")
    assert "RUST_API_UPSTREAM" in memory["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}" in memory["gateway_surface"]
    assert "vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are Rust-owned among memory public routes" in memory["gateway_surface"]
    assert "auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff" in memory["gateway_surface"]
    assert "table-scheme list/create/update/delete/duplicate/default materialization" in memory["stop_line"]
    assert "vector-clear ownership covers chat_memory_vectors delete" in memory["stop_line"]
    assert "embedding lock reset" in memory["stop_line"]
    assert "memory audit log write only for DELETE" in memory["stop_line"]
    assert "auto_fill_if_due orchestration" in memory["stop_line"]
    assert "default table-fill scheme creation/legacy block patching" in memory["stop_line"]
    assert media["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python media rollback target" in media["traffic_owner"]
    assert media["rollback_target"].startswith("No Python media rollback target")
    assert "GET/OPTIONS /api/v1/media" in media["gateway_surface"]
    assert "POST/OPTIONS /api/v1/media/upload" in media["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/media/{media_id}" in media["gateway_surface"]
    assert "RUST_API_UPSTREAM" in media["gateway_surface"]
    assert "generated-image runtime routes" in media["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in media["gateway_surface"]
    assert "storage/artifact handoff" in media["stop_line"]
    assert "gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list handler" in media["rust_public_surface"]
    assert "POST/OPTIONS /api/v1/media/upload multipart upload handler" in media["rust_public_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete handlers" in media["rust_public_surface"]
    assert "generated-image runtime ownership" in media["stop_line"]
    assert "media auto-tag/Vision side-effect ownership" in media["stop_line"]
    assert "route-family-complete /api/v1/media cutover for generated-image/runtime paths" in media["stop_line"]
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
    assert "no broad cleanup/runtime owner beyond that lane" in admin[
        "rust_public_surface"
    ]
    assert "GET/PATCH/OPTIONS /api/v1/admin/system-settings" in admin["gateway_surface"]
    assert "POST/OPTIONS /api/v1/admin/error-logs/cleanup" in admin["gateway_surface"]
    assert "PATCH/GET/OPTIONS /api/v1/admin/model-task-defaults/{task_type}" in admin["gateway_surface"]
    assert "GET/POST/OPTIONS /api/v1/admin/model-presets" in admin["gateway_surface"]
    assert "GET/PATCH/DELETE/OPTIONS /api/v1/admin/model-presets/{preset_id}" in admin["gateway_surface"]
    assert "POST/OPTIONS /api/v1/admin/model-presets/{preset_id}/validate" in admin["gateway_surface"]
    assert "POST/OPTIONS /api/v1/admin/model-presets/{preset_id}/decrypt" in admin["gateway_surface"]
    assert "admin model-preset CRUD/validate/decrypt" in admin["stop_line"]
    assert "non-allowed-method fallback to DEFAULT_API_UPSTREAM" in admin["gateway_surface"]
    assert "admin user create/update/delete" in admin["gateway_surface"]
    assert "Rust for error-log cleanup trigger enqueue" in admin["job_emitter_owner"]
    assert admin["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python admin rollback target" in admin["traffic_owner"]
    assert "admin user create/update/delete are Rust-owned" in admin["gateway_surface"]
    assert "not broad admin audit-write transfer beyond system-settings/admin-user/admin-model-preset/task-default side effects" in admin["stop_line"]
    assert "not non-maintenance worker/runtime transfer" in admin["stop_line"]
    assert "memory-toggle write exception is Rust-owned" in character_memory_toggle["parity_status"]
    assert "RUST_API_UPSTREAM" in character_memory_toggle["gateway_surface"]
    assert "character CRUD is Rust-owned in the paired row with no mounted Python rollback target" in character_memory_toggle["stop_line"]
    assert "gateway-routed Rust GET/POST/OPTIONS list/create route registration" in character_crud["rust_public_surface"]
    assert "GET/PATCH/DELETE/OPTIONS detail route registration" in character_crud["rust_public_surface"]
    assert character_crud["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python characters rollback target" in character_crud["traffic_owner"]
    assert character_crud["rollback_target"].startswith("No Python characters rollback target")
    assert "RUST_API_UPSTREAM" in character_crud["gateway_surface"]
    assert provider["traffic_owner"].startswith("Rust-owned route-family")
    assert "GET/OPTIONS /api/v1/prompts/variables" in provider["gateway_surface"]
    assert "RUST_API_UPSTREAM" in provider["gateway_surface"]
    assert "GET/POST/OPTIONS /api/v1/providers/credentials" in provider["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}" in provider["gateway_surface"]
    assert "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate" in provider["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in provider["gateway_surface"]
    assert "no mounted provider/model/prompt/settings rollback target" in provider["gateway_surface"]
    assert "Provider/model/prompt/settings route-family Python rollback dependency is retired" in provider["stop_line"]
    assert "not admin model-preset/admin task-default widening" in provider["stop_line"]
    assert "not Python retirement" in provider["stop_line"]
    assert "gateway-routed Rust GET/POST/OPTIONS list/create route registration" in characters["rust_public_surface"]
    assert "GET/PATCH/DELETE/OPTIONS detail route registration" in characters["rust_public_surface"]
    assert characters["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python characters rollback target" in characters["traffic_owner"]
    assert "character create/update/exact DELETE are Rust-owned among character writes" in characters["gateway_surface"]
    assert "memory-write side-effect ownership beyond character row/default auto-fill config setup" in characters["stop_line"]
    assert conversation["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python conversation/chat-import rollback target" in conversation["traffic_owner"]
    assert conversation["rollback_target"].startswith("No Python conversation/chat-import rollback target")
    assert conversation["readiness_mode"] == "route_family_retired_python_rollback"
    assert "GET/POST/OPTIONS /api/v1/conversations" in conversation["gateway_surface"]
    assert "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch" in conversation["gateway_surface"]
    assert "PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}" in conversation["gateway_surface"]
    assert "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from" in conversation["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in conversation["gateway_surface"]
    assert "Rust-owned conversation/chat-import route-family" in conversation[
        "parity_status"
    ]
    assert "Python conversations/chat_import routers are compatibility/reference only" in conversation[
        "parity_status"
    ]
    assert "Conversation/chat-import route-family Python rollback dependency is retired" in conversation[
        "stop_line"
    ]
    assert "conversation-delete cleanup parity" in conversation["db_write_owner"]
    assert "POST/OPTIONS branch-switch" in conversation["parity_status"]
    assert "PATCH/DELETE/OPTIONS message edit/delete" in conversation["parity_status"]
    assert "POST/OPTIONS delete-from" in conversation["parity_status"]
    assert "not table_fill/all or writeback runtime ownership" in conversation["stop_line"]
    assert "not approval/review closure" in conversation["stop_line"]
    assert moments_diary["traffic_owner"].startswith("Rust-owned public HTTP route-family")
    assert "no mounted Python diary/moments rollback target" in moments_diary["traffic_owner"]
    assert "compatibility/reference only; not mounted" in moments_diary["python_router"]
    assert moments_diary["rollback_target"].startswith("No Python diary/moments route rollback target")
    assert "GET/OPTIONS /api/v1/diary" in moments_diary["gateway_surface"]
    assert "/api/v1/moments/feed" in moments_diary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in moments_diary["gateway_surface"]
    assert "Python app has no mounted diary/moments rollback target" in moments_diary["gateway_surface"]
    assert "gateway-routed Rust GET/OPTIONS /api/v1/diary" in moments_diary["rust_public_surface"]
    assert "gateway-routed Rust diary/moments public HTTP route-family is Rust-owned" in moments_diary["parity_status"]
    assert "POST/OPTIONS /api/v1/diary/generate" in moments_diary["gateway_surface"]
    assert "POST/OPTIONS /api/v1/moments/generate" in moments_diary["gateway_surface"]
    assert "public HTTP route-family Python rollback dependency is retired" in moments_diary["stop_line"]
    assert "not cron generation ownership" in moments_diary["stop_line"]
    assert "not TaskIQ moments/diary worker execution" in moments_diary["stop_line"]
    assert "not moments AI-reply worker ownership" in moments_diary["stop_line"]
    assert "Rust scheduler" in moments_diary["stop_line"]
    calendar_anniversary_writes = _row("/api/v1/calendar anniversary writes")
    assert calendar_anniversary_writes["traffic_owner"].startswith("Rust-owned route-family")
    assert "not mounted" in calendar_anniversary_writes["python_router"]
    assert calendar_anniversary_writes["rollback_target"].startswith("No Python calendar rollback target")
    assert calendar_anniversary_writes["readiness_mode"] == "route_family_retired_python_rollback"
    assert "no mounted Python calendar rollback target" in calendar_anniversary_writes["parity_status"]
    assert "RUST_API_UPSTREAM" in calendar_anniversary_writes["gateway_surface"]
    assert "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_anniversary_writes["gateway_surface"]
    assert "Python app has no mounted calendar rollback target" in calendar_anniversary_writes["gateway_surface"]
    assert "Python rollback dependency is retired" in calendar_anniversary_writes["stop_line"]

    calendar_reads = _row("/api/v1/calendar month/festival reads")
    assert calendar_reads["traffic_owner"].startswith("Rust-owned route-family")
    assert "not mounted" in calendar_reads["python_router"]
    assert calendar_reads["rollback_target"].startswith("No Python calendar rollback target")
    assert calendar_reads["readiness_mode"] == "route_family_retired_python_rollback"
    assert "festival parity" in calendar_reads["parity_status"]
    assert "no mounted Python calendar rollback target" in calendar_reads["parity_status"]
    assert "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_reads["gateway_surface"]
    assert "Python app has no mounted calendar rollback target" in calendar_reads["gateway_surface"]
    assert "broad /api cutover" in calendar_reads["stop_line"]

    stickers = _row("/api/v1/stickers")
    assert stickers["traffic_owner"].startswith("Rust-owned route-family")
    assert "not mounted" in stickers["python_router"]
    assert stickers["rollback_target"].startswith("No mounted Python sticker rollback target")
    assert stickers["readiness_mode"] == "route_family_retired_python_rollback"
    assert "RUST_API_UPSTREAM" in stickers["gateway_surface"]
    assert "POST/OPTIONS /api/v1/stickers/auto-tag -> RUST_API_UPSTREAM" in stickers["gateway_surface"]
    assert "Python app has no mounted sticker rollback target" in stickers["gateway_surface"]
    assert "auto-tag Vision generation" in stickers["parity_status"]
    assert "Python rollback dependency is retired" in stickers["stop_line"]
    assert "provider/model/prompt/settings public handlers" in provider["rust_public_surface"]
    assert "provider credential list/detail/create/delete/official-validation" in provider["rust_public_surface"]
    assert "public model-preset CRUD/validation routes" in provider["rust_public_surface"]
    assert "Python rollback targets unmounted" in provider["parity_status"]
    assert "provider credential CRUD/official-validation" in provider["parity_status"]
    assert "settings-model GET/PATCH assignment routes exist in Rust" in provider["parity_status"]
    assert "admin model-preset/admin task-default widening" in provider["parity_status"]
    assert "Provider/model/prompt/settings route-family Python rollback dependency is retired" in provider["stop_line"]
    assert "not broad /api cutover" in provider["stop_line"]
    assert "not memory runtime ownership" in provider["stop_line"]
    assert "not media/storage ownership" in provider["stop_line"]
    assert "not Python retirement" in provider["stop_line"]


def test_public_route_family_matrix_keeps_media_residual_routes_explicit():
    media = _row("/api/v1/media")

    assert media["phase_f_batch"] == (
        "G038 media public upload/list/file-serving/delete route-family Rust-owned; "
        "generated-image runtime and broad storage/artifact handoff remain Python-owned"
    )
    assert media["readiness_mode"] == "route_family_retired_python_rollback"
    assert media["traffic_owner"] == (
        "Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete "
        "exceptions -> Rust; no mounted Python media rollback target)"
    )
    assert "not mounted" in media["python_router"]
    assert media["db_owner"].startswith(
        "Rust public media metadata-list/upload/file-serving/delete handlers own"
    )
    assert media["db_write_owner"].startswith(
        "Rust public upload MediaAsset create and public delete MediaAsset delete"
    )
    assert media["storage_owner"].startswith("Rust route-scoped user media")
    assert media["storage_artifact_owner"] == (
        "Rust route-scoped user media only; broad storage/artifact ownership handoff "
        "remains Python/pending"
    )
    assert media["rollback_target"].startswith("No Python media rollback target")
    assert "GET/OPTIONS /api/v1/media" in media["gateway_surface"]
    assert "POST/OPTIONS /api/v1/media/upload" in media["gateway_surface"]
    assert "GET/DELETE/OPTIONS /api/v1/media/{media_id}" in media["gateway_surface"]
    assert "RUST_API_UPSTREAM" in media["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in media["gateway_surface"]
    assert "generated-image runtime routes" in media["gateway_surface"]
    assert "Python app has no mounted media rollback target" in media["gateway_surface"]
    assert "POST/OPTIONS /api/v1/media/upload multipart upload handler" in media[
        "rust_public_surface"
    ]
    assert "GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete handlers" in media[
        "rust_public_surface"
    ]
    assert "Rust route-scoped user upload/delete writes file and MediaAsset rows" in media[
        "rust_public_surface"
    ]
    assert "generated-image runtime ownership" in media["stop_line"]
    assert "media auto-tag/Vision side-effect ownership" in media["stop_line"]
    assert "broad storage/artifact handoff" in media["stop_line"]
    assert "route-family-complete /api/v1/media cutover for generated-image/runtime paths" in media["stop_line"]
    assert "Python rollback dependency is retired" in media["stop_line"]
    assert "no mounted Python media rollback target" in media["parity_status"]
