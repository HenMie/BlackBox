import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
USER_PROFILE_CONTRACTS = json.loads((FIXTURES_DIR / "user_profile_contracts.json").read_text())


def test_user_profile_contracts_lock_response_and_clear_update_shapes():
    assert USER_PROFILE_CONTRACTS["create_request"] == {
        "username": "小夏",
        "avatar_url": "/uploads/profiles/xia.png",
        "persona": "温暖、可靠、喜欢夜间散步",
        "signature": "今天也要好好聊天",
        "birthday": "1998-06-01",
    }
    assert USER_PROFILE_CONTRACTS["update_clear_optional_fields_request"] == {
        "avatar_url": None,
        "persona": None,
        "signature": None,
        "birthday": None,
    }
    assert USER_PROFILE_CONTRACTS["detail_response"]["is_default"] is True
    assert USER_PROFILE_CONTRACTS["set_default_response"]["is_default"] is True


def test_user_profile_contracts_lock_constraints_and_delete_guards():
    assert USER_PROFILE_CONTRACTS["constraints"] == {
        "username_min_length": 1,
        "username_max_length": 100,
        "signature_max_length": 500,
    }
    assert USER_PROFILE_CONTRACTS["delete_guards"] == {
        "default_profile": "Cannot delete the default profile",
        "last_profile": "Cannot delete the last profile",
        "bound_conversation": "Cannot delete a profile bound to conversations",
        "not_found": "User profile not found",
    }


def test_user_profile_contracts_remain_route_family_only_not_broad_cutover():
    stop_line = USER_PROFILE_CONTRACTS["stop_line"]
    assert "Rust-owned route-family" in stop_line
    assert "no mounted Python user-profile rollback target" in stop_line
    assert "broad /api cutover" in stop_line
    assert "non-user-profile Python router retirement" in stop_line
    assert "conversations/profile-binding semantics outside this route family" in stop_line
    assert "storage/artifact handoff" in stop_line
    assert "runtime/scheduler handoff" in stop_line
    assert "approval/review closure" in stop_line
    assert "Python retirement" in stop_line
