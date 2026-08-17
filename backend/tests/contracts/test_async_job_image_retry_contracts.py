import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from app.services.image_gen import execute_image_job
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_image_retry_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")
ASSET_ID = uuid.UUID("00000000-0000-0000-0000-000000000123")
MESSAGE_ID = uuid.UUID("00000000-0000-0000-0000-000000000456")
CONVERSATION_ID = uuid.UUID("00000000-0000-0000-0000-000000000789")
GENERATED_FILENAME = "generated_abcd1234.png"
GENERATED_STORAGE_PATH = f"uploads/{USER_ID}/2026/05/12345678_{GENERATED_FILENAME}"
GENERATED_UPLOAD_MARKER = "_rust_candidate_generated_image_upload"


def _generated_candidate_asset(*, marked: bool = True, filename: str = GENERATED_FILENAME):
    asset = SimpleNamespace(
        id=ASSET_ID,
        user_id=USER_ID,
        filename=filename,
        storage_path=f"uploads/{USER_ID}/2026/05/12345678_{filename}",
        width=832,
        height=1216,
    )
    if marked:
        setattr(asset, GENERATED_UPLOAD_MARKER, True)
    return asset


class _ScriptedAdapter:
    def __init__(self, scripted_outcomes):
        self._scripted_outcomes = list(scripted_outcomes)
        self._index = 0

    async def generate_image(self, *_args, **_kwargs):
        if self._index >= len(self._scripted_outcomes):
            raise AssertionError("scripted outcome missing")

        outcome = self._scripted_outcomes[self._index]
        self._index += 1

        if outcome == "success":
            return SimpleNamespace(image_data=b"png-bytes", content_type="image/png")

        raise RuntimeError(f"scripted-failure-{self._index}")


def _make_job(case):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "image_generation"
    job.status = case["initial_status"]
    job.payload = {
        "provider_hint": "auto",
        "prompt": "draw a lantern at dusk",
        "negative_prompt": "",
        "width": 832,
        "height": 1216,
        "steps": 28,
        "cfg_scale": 5.0,
        "seed": None,
        "message_id": str(MESSAGE_ID),
        "conversation_id": str(CONVERSATION_ID),
    }
    job.result = None
    job.attempts = case["initial_attempts"]
    job.max_attempts = case["max_attempts"]
    job.error_message = None
    return job


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ASYNC_JOB_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_async_job_image_retry_contract(case):
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job(case)
    adapter = _ScriptedAdapter(case["scripted_outcomes"])
    asset = SimpleNamespace(id=ASSET_ID, width=832, height=1216)

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == case["expected_final_status"]
    assert updated.attempts == case["expected_attempts"]
    assert updated.result == case["expected_result"]
    assert updated.error_message == case["expected_error_message"]

    if case["expected_result"] is not None:
        result_keys = ASYNC_JOB_FIXTURE["completed_result_keys"]
        assert set(result_keys).issubset(updated.result.keys())
        assert updated.result["media_asset_id"] == str(ASSET_ID)


@pytest.mark.asyncio
async def test_store_generated_image_without_candidate_write_materializes_path_but_python_still_saves_and_writes_db():
    from app.services import image_gen as image_gen_service

    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()

    with patch(
        "app.services.image_gen.build_storage_path_for_runtime",
        new_callable=AsyncMock,
        return_value="uploads/rust/generated.png",
    ) as mock_path, patch(
        "app.services.image_gen.save_file",
        new_callable=AsyncMock,
    ) as mock_save, patch(
        "app.services.image_gen.compute_checksum",
        return_value="abc123",
    ), patch(
        "app.services.image_gen.get_image_dimensions",
        return_value=(832, 1216),
    ), patch(
        "app.services.image_gen.rust_candidate_write_enabled",
        return_value=False,
    ):
        asset = await image_gen_service._store_generated_image(
            db,
            USER_ID,
            b"png-bytes",
            "image/png",
        )

    mock_path.assert_awaited_once()
    assert mock_path.await_args.kwargs == {}
    assert mock_path.await_args.args[0] == USER_ID
    assert mock_path.await_args.args[1].startswith("generated_")
    assert mock_path.await_args.args[2] == "image/png"
    mock_save.assert_awaited_once_with("uploads/rust/generated.png", b"png-bytes")
    db.add.assert_called_once_with(asset)
    db.flush.assert_awaited_once()
    assert asset.storage_path == "uploads/rust/generated.png"
    assert asset.mime_type == "image/png"


@pytest.mark.asyncio
async def test_store_generated_image_candidate_write_uses_rust_upload_composite_but_execute_still_links_message():
    from app.models.media import MediaAsset
    from app.services import image_gen as image_gen_service

    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.execute = AsyncMock()

    async def _return_matching_asset(**kwargs):
        asset = MediaAsset()
        asset.id = ASSET_ID
        asset.user_id = kwargs["user_id"]
        asset.filename = kwargs["filename"]
        asset.storage_path = kwargs["storage_path"]
        asset.mime_type = kwargs["mime_type"]
        asset.file_size = kwargs["file_size"]
        asset.checksum = kwargs["checksum"]
        asset.width = kwargs["width"]
        asset.height = kwargs["height"]
        asset.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        return asset

    async def _materialize_generated_path(user_id, filename, _mime_type):
        return f"uploads/{user_id}/2026/05/12345678_{filename}"

    with patch(
        "app.services.image_gen.build_storage_path_for_runtime",
        new_callable=AsyncMock,
        side_effect=_materialize_generated_path,
    ) as mock_path, patch(
        "app.services.image_gen.save_file",
        new_callable=AsyncMock,
    ) as mock_save, patch(
        "app.services.image_gen.compute_checksum",
        return_value="abc123",
    ), patch(
        "app.services.image_gen.get_image_dimensions",
        return_value=(832, 1216),
    ), patch(
        "app.services.image_gen.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.services.image_gen.create_media_upload_for_candidate_runtime",
        new_callable=AsyncMock,
        side_effect=_return_matching_asset,
    ) as mock_upload:
        created = await image_gen_service._store_generated_image(
            db,
            USER_ID,
            b"png-bytes",
            "image/png",
        )

    mock_path.assert_awaited_once()
    generated_filename = mock_path.await_args.args[1]
    assert mock_path.await_args.args[0] == USER_ID
    assert generated_filename.startswith("generated_")
    assert generated_filename.endswith(".png")
    assert mock_path.await_args.args[2] == "image/png"
    expected_storage_path = f"uploads/{USER_ID}/2026/05/12345678_{generated_filename}"
    mock_upload.assert_awaited_once_with(
        user_id=USER_ID,
        filename=generated_filename,
        storage_path=expected_storage_path,
        mime_type="image/png",
        file_size=9,
        checksum="abc123",
        width=832,
        height=1216,
        data=b"png-bytes",
    )
    mock_save.assert_not_awaited()
    db.add.assert_not_called()
    db.flush.assert_not_awaited()
    db.execute.assert_not_awaited()
    assert created.id == ASSET_ID
    assert created.filename == generated_filename
    assert created.storage_path == expected_storage_path
    assert getattr(created, GENERATED_UPLOAD_MARKER) is True


@pytest.mark.asyncio
async def test_store_generated_image_candidate_write_rejects_owner_mismatch_without_python_db_read():
    from app.models.media import MediaAsset
    from app.services import image_gen as image_gen_service

    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.execute = AsyncMock()
    asset = MediaAsset()
    asset.id = ASSET_ID
    asset.user_id = uuid.UUID("00000000-0000-0000-0000-000000000999")
    asset.filename = "generated_abcd1234.png"
    asset.storage_path = "uploads/rust/generated.png"
    asset.mime_type = "image/png"
    asset.file_size = 9
    asset.checksum = "abc123"
    asset.width = 832
    asset.height = 1216
    asset.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    with patch(
        "app.services.image_gen.build_storage_path_for_runtime",
        new_callable=AsyncMock,
        return_value="uploads/rust/generated.png",
    ), patch(
        "app.services.image_gen.save_file",
        new_callable=AsyncMock,
    ) as mock_save, patch(
        "app.services.image_gen.compute_checksum",
        return_value="abc123",
    ), patch(
        "app.services.image_gen.get_image_dimensions",
        return_value=(832, 1216),
    ), patch(
        "app.services.image_gen.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.services.image_gen.create_media_upload_for_candidate_runtime",
        new_callable=AsyncMock,
        return_value=asset,
    ):
        with pytest.raises(
            RuntimeError,
            match="Rust generated image upload created asset owner mismatch",
        ):
            await image_gen_service._store_generated_image(
                db,
                USER_ID,
                b"png-bytes",
                "image/png",
            )

    mock_save.assert_not_awaited()
    db.add.assert_not_called()
    db.flush.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_store_generated_image_candidate_write_rejects_nil_asset_id_without_python_db_read():
    from app.models.media import MediaAsset
    from app.services import image_gen as image_gen_service

    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.execute = AsyncMock()
    asset = MediaAsset()
    asset.id = uuid.UUID("00000000-0000-0000-0000-000000000000")
    asset.user_id = USER_ID
    asset.filename = "generated_abcd1234.png"
    asset.storage_path = "uploads/rust/generated.png"
    asset.mime_type = "image/png"
    asset.file_size = 9
    asset.checksum = "abc123"
    asset.width = 832
    asset.height = 1216
    asset.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    with patch(
        "app.services.image_gen.build_storage_path_for_runtime",
        new_callable=AsyncMock,
        return_value="uploads/rust/generated.png",
    ), patch(
        "app.services.image_gen.save_file",
        new_callable=AsyncMock,
    ) as mock_save, patch(
        "app.services.image_gen.compute_checksum",
        return_value="abc123",
    ), patch(
        "app.services.image_gen.get_image_dimensions",
        return_value=(832, 1216),
    ), patch(
        "app.services.image_gen.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.services.image_gen.create_media_upload_for_candidate_runtime",
        new_callable=AsyncMock,
        return_value=asset,
    ):
        with pytest.raises(
            RuntimeError,
            match="Rust generated image upload created nil asset id",
        ):
            await image_gen_service._store_generated_image(
                db,
                USER_ID,
                b"png-bytes",
                "image/png",
            )

    mock_save.assert_not_awaited()
    db.add.assert_not_called()
    db.flush.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_store_generated_image_candidate_write_rejects_metadata_mismatch_without_python_db_read():
    from app.models.media import MediaAsset
    from app.services import image_gen as image_gen_service

    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.execute = AsyncMock()
    asset = MediaAsset()
    asset.id = ASSET_ID
    asset.user_id = USER_ID
    asset.filename = "generated_abcd1234.png"
    asset.storage_path = "uploads/rust/generated-drift.png"
    asset.mime_type = "image/png"
    asset.file_size = 9
    asset.checksum = "abc123"
    asset.width = 832
    asset.height = 1216
    asset.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    with patch(
        "app.services.image_gen.build_storage_path_for_runtime",
        new_callable=AsyncMock,
        return_value="uploads/rust/generated.png",
    ), patch(
        "app.services.image_gen.save_file",
        new_callable=AsyncMock,
    ) as mock_save, patch(
        "app.services.image_gen.compute_checksum",
        return_value="abc123",
    ), patch(
        "app.services.image_gen.get_image_dimensions",
        return_value=(832, 1216),
    ), patch(
        "app.services.image_gen.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.services.image_gen.create_media_upload_for_candidate_runtime",
        new_callable=AsyncMock,
        return_value=asset,
    ):
        with pytest.raises(
            RuntimeError,
            match="Rust generated image upload created asset metadata mismatch",
        ):
            await image_gen_service._store_generated_image(
                db,
                USER_ID,
                b"png-bytes",
                "image/png",
            )

    mock_save.assert_not_awaited()
    db.add.assert_not_called()
    db.flush.assert_not_awaited()
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_execute_image_job_candidate_write_links_message_media_via_rust_prep_helper():
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job({"initial_status": "pending", "initial_attempts": 0, "max_attempts": 3})
    adapter = _ScriptedAdapter(["success"])
    asset = SimpleNamespace(id=ASSET_ID, width=832, height=1216)

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
        patch("app.services.image_gen.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.services.image_gen.link_message_media_for_candidate_runtime",
            new_callable=AsyncMock,
            return_value=uuid.UUID("00000000-0000-0000-0000-000000000654"),
        ) as mock_link,
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == "completed"
    mock_link.assert_awaited_once_with(
        user_id=USER_ID,
        message_id=MESSAGE_ID,
        media_asset_id=ASSET_ID,
        display_order=0,
    )
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_execute_image_job_candidate_write_rolls_back_generated_image_upload_on_link_failure():
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job({"initial_status": "pending", "initial_attempts": 0, "max_attempts": 1})
    adapter = _ScriptedAdapter(["success"])
    asset = _generated_candidate_asset()

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
        patch("app.services.image_gen.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.services.image_gen.link_message_media_for_candidate_runtime",
            new_callable=AsyncMock,
            side_effect=RuntimeError("link failed"),
        ) as mock_link,
        patch(
            "app.services.image_gen.delete_media_upload_for_candidate_runtime",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_delete,
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == "failed"
    assert updated.error_message == "link failed"
    mock_link.assert_awaited_once_with(
        user_id=USER_ID,
        message_id=MESSAGE_ID,
        media_asset_id=ASSET_ID,
        display_order=0,
    )
    mock_delete.assert_awaited_once_with(
        user_id=USER_ID,
        asset_id=ASSET_ID,
        storage_path=GENERATED_STORAGE_PATH,
    )
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_execute_image_job_candidate_write_refuses_to_delete_unmarked_generated_image_upload():
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job({"initial_status": "pending", "initial_attempts": 0, "max_attempts": 1})
    adapter = _ScriptedAdapter(["success"])
    asset = _generated_candidate_asset(marked=False)

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
        patch("app.services.image_gen.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.services.image_gen.link_message_media_for_candidate_runtime",
            new_callable=AsyncMock,
            side_effect=RuntimeError("link failed"),
        ),
        patch(
            "app.services.image_gen.delete_media_upload_for_candidate_runtime",
            new_callable=AsyncMock,
        ) as mock_delete,
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == "failed"
    assert updated.error_message.startswith(
        "Rust generated image ChatMessageAsset link failed and upload rollback failed: "
    )
    assert "link failed" in updated.error_message
    assert "refused to delete unmarked generated-image upload" in updated.error_message
    mock_delete.assert_not_awaited()
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_execute_image_job_candidate_write_reports_generated_image_upload_rollback_failure():
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job({"initial_status": "pending", "initial_attempts": 0, "max_attempts": 1})
    adapter = _ScriptedAdapter(["success"])
    asset = _generated_candidate_asset()

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
        patch("app.services.image_gen.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.services.image_gen.link_message_media_for_candidate_runtime",
            new_callable=AsyncMock,
            side_effect=RuntimeError("link failed"),
        ),
        patch(
            "app.services.image_gen.delete_media_upload_for_candidate_runtime",
            new_callable=AsyncMock,
            return_value=False,
        ) as mock_delete,
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == "failed"
    assert updated.error_message.startswith(
        "Rust generated image ChatMessageAsset link failed and upload rollback failed: "
    )
    assert "link failed" in updated.error_message
    assert "rollback did not delete visible asset" in updated.error_message
    mock_delete.assert_awaited_once_with(
        user_id=USER_ID,
        asset_id=ASSET_ID,
        storage_path=GENERATED_STORAGE_PATH,
    )
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_execute_image_job_without_candidate_write_keeps_python_message_media_link():
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job({"initial_status": "pending", "initial_attempts": 0, "max_attempts": 3})
    adapter = _ScriptedAdapter(["success"])
    asset = SimpleNamespace(id=ASSET_ID, width=832, height=1216)

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
        patch("app.services.image_gen.rust_candidate_write_enabled", return_value=False),
        patch("app.services.image_gen.link_message_media_for_candidate_runtime", new_callable=AsyncMock) as mock_link,
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == "completed"
    mock_link.assert_not_awaited()
    db.add.assert_called_once()
    link = db.add.call_args.args[0]
    assert link.message_id == MESSAGE_ID
    assert link.media_asset_id == ASSET_ID
    assert link.display_order == 0
