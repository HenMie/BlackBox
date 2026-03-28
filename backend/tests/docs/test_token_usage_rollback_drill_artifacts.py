from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DRILL_RECORD = REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_recorded_token_usage_drill_keeps_narrow_stop_line():
    content = _read(DRILL_RECORD)

    assert (
        "Status: recorded live rollback drill for the narrow `token_usage_ledger`"
        in content
    )
    assert (
        "Artifact bundle:" in content
        and ".omx/artifacts/backend-rust-token-usage-rollback-drill-20260328T183145Z/"
        in content
    )
    assert "It does **not** approve:" in content
    assert "- broad public `/api` cutover" in content
    assert "- Phase 5 Python retirement" in content


def test_recorded_token_usage_drill_captures_gateway_only_control_plane_change():
    content = _read(DRILL_RECORD)

    assert "up -d --no-deps blackbox-gateway" in content
    assert "Only `blackbox-gateway` changed container id" in content
    assert "`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed" in content


def test_recorded_token_usage_drill_captures_real_python_and_rust_ledger_writes():
    content = _read(DRILL_RECORD)

    assert "token-rust-drill-baseline" in content
    assert "token-python-drill-rollback" in content
    assert "token-rust-drill-restored" in content
    assert "both sides now perform real `token_usage_ledger` writes" in content


def test_recorded_token_usage_drill_is_linked_from_readme():
    readme = _read(README_PATH)

    assert "token-usage-rollback-drill-20260328.md" in readme
