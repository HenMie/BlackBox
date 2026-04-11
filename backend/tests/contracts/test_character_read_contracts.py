import json
import uuid
from pathlib import Path

from app.schemas.character import CharacterResponse
from tests.conftest import make_character

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CHARACTER_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "character_read_contracts.json").read_text()
)


LEGACY_CHARACTER_ID = uuid.UUID("00000000-0000-0000-0000-000000000022")


def _character_from_fixture(payload: dict):
    return make_character(
        id=uuid.UUID(payload["id"]),
        name=payload["name"],
        avatar_url=payload["avatar_url"],
        is_default=payload["is_default"],
        embedding_model=payload["embedding_model"],
        embedding_dim=payload["embedding_dim"],
        memory_recall_enabled=payload["memory_recall_enabled"],
        memory_write_enabled=payload["memory_write_enabled"],
        memory_recall_visible_in_chat=payload["memory_recall_visible_in_chat"],
        memory_write_visible_in_chat=payload["memory_write_visible_in_chat"],
        prompt_template_id=(uuid.UUID(payload["prompt_template_id"]) if payload["prompt_template_id"] else None),
        diary_template_id=(uuid.UUID(payload["diary_template_id"]) if payload["diary_template_id"] else None),
        moment_template_id=(uuid.UUID(payload["moment_template_id"]) if payload["moment_template_id"] else None),
        chat_scheme_id=(uuid.UUID(payload["chat_scheme_id"]) if payload["chat_scheme_id"] else None),
        diary_scheme_id=(uuid.UUID(payload["diary_scheme_id"]) if payload["diary_scheme_id"] else None),
        moment_scheme_id=(uuid.UUID(payload["moment_scheme_id"]) if payload["moment_scheme_id"] else None),
        diary_enabled=payload["diary_enabled"],
        diary_auto_rule=payload["diary_auto_rule"],
        moment_enabled=payload["moment_enabled"],
        moment_auto_rule=payload["moment_auto_rule"],
        festivals_enabled=payload["festivals_enabled"],
        memory_recall_config=(
            {
                "vector_top_k": 6,
                "structured_top_k": 11,
                "summary_skip_turns": 8,
                "summary_load_turns": 14,
            }
            if uuid.UUID(payload["id"]) == LEGACY_CHARACTER_ID
            else payload["memory_recall_config"]
        ),
    )


def _response_payload(character) -> dict:
    return CharacterResponse.model_validate(character).model_dump(mode="json")


def test_character_list_read_contract_matches_shared_truth_source():
    characters = [
        _character_from_fixture(CHARACTER_READ_FIXTURE["list_response"][0]),
        _character_from_fixture(CHARACTER_READ_FIXTURE["list_response"][1]),
    ]

    payload = [_response_payload(character) for character in characters]

    assert payload == CHARACTER_READ_FIXTURE["list_response"]


def test_character_detail_read_contract_matches_shared_truth_source():
    character = _character_from_fixture(CHARACTER_READ_FIXTURE["detail_response"])

    assert _response_payload(character) == CHARACTER_READ_FIXTURE["detail_response"]


def test_character_detail_read_contract_normalizes_legacy_memory_recall_shape():
    character = _character_from_fixture(CHARACTER_READ_FIXTURE["legacy_detail_response"])

    assert _response_payload(character) == CHARACTER_READ_FIXTURE["legacy_detail_response"]
