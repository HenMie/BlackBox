import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
STICKER_CONTRACTS = json.loads((FIXTURES_DIR / "sticker_contracts.json").read_text())


def test_sticker_contracts_lock_pack_sticker_and_match_shapes():
    assert STICKER_CONTRACTS["pack_create_request"] == {
        "name": "猫猫表情",
        "cover_url": "/uploads/stickers/cat-cover.png",
    }
    assert STICKER_CONTRACTS["pack_response"]["id"] == "00000000-0000-0000-0000-000000000401"
    assert STICKER_CONTRACTS["pack_with_stickers_response"]["stickers"][0] == {
        "id": "00000000-0000-0000-0000-000000000403",
        "created_at": "2026-01-01T00:00:00Z",
        "pack_id": "00000000-0000-0000-0000-000000000401",
        "media_asset_id": "00000000-0000-0000-0000-000000000402",
        "tags": "开心,猫,挥手",
    }
    assert STICKER_CONTRACTS["match_result"]["score"] == 1.0


def test_sticker_contracts_lock_python_constraints():
    assert STICKER_CONTRACTS["constraints"] == {
        "max_size_mb": 5,
        "max_size_bytes": 5 * 1024 * 1024,
        "pack_name_max_length": 100,
        "tags_max_length": 1000,
        "auto_tag_locale_pattern": "^(zh-CN|en)$",
    }
    assert STICKER_CONTRACTS["search_query"] == {
        "q": "猫",
        "min_length": 1,
        "max_length": 100,
        "limit": 50,
    }


def test_sticker_contracts_remain_parity_prep_not_route_ownership():
    stop_line = STICKER_CONTRACTS["stop_line"]
    assert "F-A parity prep only" in stop_line
    assert "does not migrate production /api/v1/stickers gateway traffic" in stop_line
    assert "MediaAsset production ownership" in stop_line
    assert "Vision auto-tag generation" in stop_line
    assert "search/match production runtime ownership" in stop_line
    assert "broad /api cutover" in stop_line
    assert "Python retirement" in stop_line
