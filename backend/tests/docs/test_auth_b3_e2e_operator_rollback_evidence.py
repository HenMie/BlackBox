from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_PATH = REPO_ROOT / "docs/backend-rust/auth-b3-e2e-operator-rollback-evidence-20260411.md"


def test_auth_b3_evidence_note_stays_truthful_and_non_overclaiming():
    content = EVIDENCE_PATH.read_text()
    normalized = " ".join(content.split())

    assert "Status: evidence-grounding note (not a live rollback-drill record)" in content
    assert "operator/manual checklist exists for gateway auth verification" in content
    assert "opt-in automated coverage exists for direct Rust smoke and gateway E2E" in content
    assert "repo-backed truth/review audits pass" in content
    assert "no auth-specific recorded live rollback drill artifact is present yet" in content
    assert "gateway Playwright auth E2E cannot boot locally" in content
    assert "cd: ..backend: No such file or directory" in content
    assert "e2e/playwright.config.ts" in content
    assert "RUST_PUBLIC_API_TEST_URL" in content
    assert "4 skipped" in content
    assert "32 passed" in content
    assert "40 passed" in content
    assert "does **not** support these stronger claims" in content
    assert "recorded auth-specific live rollback drill with real operator names and timestamps" in content
    assert "completed Phase B auth/session hybrid closeout" in content
    assert "Gate B.5 rollback/release-proof closure" in content
    assert "auth retirement" in content
    assert "broad public `/api` cutover" in content
    assert "Python retirement / Phase 5 decommission" in content
    assert "current repo supports these auth B3 claims" in content
    assert "./frontend/node_modules/.bin/eslint --config frontend/eslint.config.mjs e2e/tests/auth-gateway.spec.ts" in content
    assert "cd frontend && npm run lint -- --file ../e2e/tests/auth-gateway.spec.ts" in content
    assert "flat-config ESLint no longer supports `--file`" in content
    assert "File ignored because outside of base path" in content
    assert "before test assertions run" in normalized
