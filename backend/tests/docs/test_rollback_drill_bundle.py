from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "render_backend_rust_rollback_drill_bundle.py"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
ROLLBACK_PLAN_PATH = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
TEMPLATE_PATH = REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"


def _render(candidate_domain: str) -> str:
    return subprocess.check_output(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--candidate-domain",
            candidate_domain,
        ],
        text=True,
    )


def test_default_template_matches_rendered_chat_message_stream_bundle():
    rendered = _render("chat_message_stream")
    assert TEMPLATE_PATH.read_text() == rendered


def test_renderer_supports_all_current_candidate_domains():
    cases = {
        "chat_message_stream": (
            "Candidate domain: chat message stream write path",
            "`CHAT_API_UPSTREAM`",
            "`/api/v1/conversations`",
        ),
        "token_usage_ledger": (
            "Candidate domain: token usage ledger write path",
            "`TOKEN_USAGE_API_UPSTREAM`",
            "`/api/v1/usage/tokens`",
        ),
        "memory_writeback": (
            "Candidate domain: memory writeback producer / consumer primitives",
            "`MEMORY_WRITEBACK_API_UPSTREAM`",
            "`/api/v1/memory`",
        ),
    }

    for candidate_domain, expected_fragments in cases.items():
        rendered = _render(candidate_domain)
        for fragment in expected_fragments:
            assert fragment in rendered
        assert "recorded rollback drill with real operator names and timestamps" in rendered


def test_docs_reference_the_rendered_rollback_bundle_artifact():
    readme = README_PATH.read_text()
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "rollback-drill-dry-run-template.md" in readme
    assert "render_backend_rust_rollback_drill_bundle.py" in rollback_plan
    assert "rollback-drill-dry-run-template.md" in rollback_plan
    assert "rollback-drill-dry-run-template.md" in runbook
