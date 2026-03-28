import json
from pathlib import Path

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACT_FIXTURE = json.loads(
    (FIXTURES_DIR / "export_history_shadow_contract_map_contracts.json").read_text()
)
REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_MAP_PATH = REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-contract-map.md"


def test_export_history_shadow_contract_map_required_sections_and_paths():
    content = CONTRACT_MAP_PATH.read_text()

    for section in CONTRACT_FIXTURE["required_sections"]:
        assert section in content

    for path in CONTRACT_FIXTURE["required_paths"]:
        assert path in content


def test_export_history_shadow_contract_map_owner_boundary_phrases():
    content = " ".join(CONTRACT_MAP_PATH.read_text().split())

    for phrase in CONTRACT_FIXTURE["required_owner_boundary_phrases"]:
        assert " ".join(phrase.split()) in content
