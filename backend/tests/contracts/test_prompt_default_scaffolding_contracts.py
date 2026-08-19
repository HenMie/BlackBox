import json
from pathlib import Path

from app.services.prompt_defaults import (
    DEFAULT_BLOCKS_HASH,
    DEFAULT_PROMPT_TEMPLATE_CONFIG,
    _DEFAULT_SCHEME_NAMES,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROMPT_DEFAULT_FIXTURE = json.loads(
    (FIXTURES_DIR / "prompt_default_scaffolding_contracts.json").read_text()
)

def _prompt_default_payload() -> dict:
    return {
        "templates": [
            {
                "scope": config["scope"],
                "name": config["name"],
                "block_count": len(config["blocks"]),
                "block_titles": [block["title"] for block in config["blocks"]],
                "blocks_hash": DEFAULT_BLOCKS_HASH[config["scope"]],
            }
            for config in DEFAULT_PROMPT_TEMPLATE_CONFIG
        ],
        "schemes": [
            {
                "scope": config["scope"],
                "name": _DEFAULT_SCHEME_NAMES[config["scope"]],
                "template_scope": config["scope"],
                "template_name": config["name"],
                "template_blocks_hash": DEFAULT_BLOCKS_HASH[config["scope"]],
            }
            for config in DEFAULT_PROMPT_TEMPLATE_CONFIG
        ],
    }


def test_prompt_default_scaffolding_contract_matches_shared_truth_source():
    assert _prompt_default_payload() == PROMPT_DEFAULT_FIXTURE
