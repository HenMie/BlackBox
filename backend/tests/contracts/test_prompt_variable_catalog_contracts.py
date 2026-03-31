import json
from pathlib import Path

from app.services.prompt_variables import get_variable_definitions

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROMPT_VARIABLE_FIXTURE = json.loads(
    (FIXTURES_DIR / "prompt_variable_catalog_contracts.json").read_text()
)

NS_DESCRIPTION_KEYS = {
    "system": "variables.ns.system",
    "user": "variables.ns.user",
    "api": "variables.ns.api",
    "memory": "variables.ns.memory",
    "chat": "variables.ns.chat",
}


def _variable_catalog_payload() -> dict:
    namespace_map: dict[str, list[dict]] = {}
    for definition in get_variable_definitions(None):
        namespace_map.setdefault(definition.namespace, []).append(
            {
                "key": definition.key,
                "full_key": definition.full_key,
                "description_key": definition.description_key,
                "scopes": list(definition.scopes),
                "parameters": [
                    {
                        "name": parameter.name,
                        "type": parameter.type,
                        "default": parameter.default,
                        "description_key": parameter.description_key,
                        "min_value": parameter.min_value,
                        "max_value": parameter.max_value,
                    }
                    for parameter in definition.parameters
                ]
                or None,
            }
        )

    return {
        "namespaces": [
            {
                "namespace": namespace,
                "description_key": NS_DESCRIPTION_KEYS[namespace],
                "variables": variables,
            }
            for namespace, variables in namespace_map.items()
        ]
    }


def test_prompt_variable_catalog_contract_matches_shared_truth_source():
    assert _variable_catalog_payload() == PROMPT_VARIABLE_FIXTURE
