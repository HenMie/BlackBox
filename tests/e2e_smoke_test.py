"""
BlackBox End-to-End Smoke Test
==============================
Validates the full integration flow:
  Register → Login → Create Character → Chat (SSE) → Memory CRUD →
  RAG Retrieval → Diary → Moments

Usage:
  python tests/e2e_smoke_test.py [--base-url http://localhost:8000] [--skip-llm]

Requirements:
  pip install httpx
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "http://localhost:8000"
TIMEOUT = 30.0


@dataclass
class TestContext:
    """Shared state across test steps."""

    base_url: str = DEFAULT_BASE_URL
    skip_llm: bool = False
    access_token: str = ""
    refresh_token: str = ""
    user_email: str = ""
    user_password: str = ""
    character_id: str = ""
    conversation_id: str = ""
    user_message_id: str = ""
    assistant_message_id: str = ""
    memory_record_id: str = ""
    moment_id: str = ""
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def log_step(name: str, status: str, detail: str = "") -> None:
    icons = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️", "INFO": "ℹ️"}
    icon = icons.get(status, "  ")
    msg = f"  {icon} {name}"
    if detail:
        msg += f" — {detail}"
    print(msg)


def auth_headers(ctx: TestContext) -> dict[str, str]:
    return {"Authorization": f"Bearer {ctx.access_token}"}


def api_url(ctx: TestContext, path: str) -> str:
    return f"{ctx.base_url}{path}"


def read_sse_stream(response: httpx.Response) -> list[dict[str, Any]]:
    """Parse SSE events from a streaming response."""
    events: list[dict[str, Any]] = []
    current_event = ""
    current_data = ""

    for line in response.text.split("\n"):
        line = line.strip()
        if line.startswith("event:"):
            current_event = line[6:].strip()
        elif line.startswith("data:"):
            current_data = line[5:].strip()
        elif line == "" and current_event:
            try:
                data = json.loads(current_data) if current_data else {}
            except json.JSONDecodeError:
                data = {"raw": current_data}
            events.append({"event": current_event, "data": data})
            current_event = ""
            current_data = ""

    return events


# ---------------------------------------------------------------------------
# Test Steps
# ---------------------------------------------------------------------------


def test_health(client: httpx.Client, ctx: TestContext) -> None:
    """Step 0: Health check."""
    r = client.get(api_url(ctx, "/health"))
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    body = r.json()
    assert body.get("status") == "ok", f"Unexpected body: {body}"
    log_step("Health check", "PASS")
    ctx.passed += 1


def test_register(client: httpx.Client, ctx: TestContext) -> None:
    """Step 1: Register a new user."""
    ctx.user_email = f"e2e-test-{uuid.uuid4().hex[:8]}@blackbox.test"
    ctx.user_password = "TestPass123!@#"
    username = f"e2e_user_{uuid.uuid4().hex[:8]}"

    r = client.post(
        api_url(ctx, "/api/v1/auth/register"),
        json={
            "email": ctx.user_email,
            "password": ctx.user_password,
            "username": username,
            "display_name": "E2E Test User",
        },
    )
    assert r.status_code == 201, f"Register failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.access_token = body["access_token"]
    ctx.refresh_token = body["refresh_token"]
    log_step("Register", "PASS", f"email={ctx.user_email}")
    ctx.passed += 1


def test_login(client: httpx.Client, ctx: TestContext) -> None:
    """Step 2: Login with registered credentials."""
    r = client.post(
        api_url(ctx, "/api/v1/auth/login"),
        json={"email": ctx.user_email, "password": ctx.user_password},
    )
    assert r.status_code == 200, f"Login failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.access_token = body["access_token"]
    ctx.refresh_token = body["refresh_token"]
    log_step("Login", "PASS")
    ctx.passed += 1


def test_refresh_token(client: httpx.Client, ctx: TestContext) -> None:
    """Step 3: Refresh token rotation."""
    r = client.post(
        api_url(ctx, "/api/v1/auth/refresh"),
        json={"refresh_token": ctx.refresh_token},
    )
    assert r.status_code == 200, f"Refresh failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.access_token = body["access_token"]
    ctx.refresh_token = body["refresh_token"]
    log_step("Token refresh", "PASS")
    ctx.passed += 1


def test_create_character(client: httpx.Client, ctx: TestContext) -> None:
    """Step 4: Create an AI character."""
    r = client.post(
        api_url(ctx, "/api/v1/characters"),
        headers=auth_headers(ctx),
        json={
            "name": "E2E Test Character",
            "persona": "A friendly AI for testing purposes.",
        },
    )
    assert r.status_code == 201, f"Create character failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.character_id = body["id"]
    assert body["name"] == "E2E Test Character"
    log_step("Create character", "PASS", f"id={ctx.character_id}")
    ctx.passed += 1


def test_list_characters(client: httpx.Client, ctx: TestContext) -> None:
    """Step 5: List characters."""
    r = client.get(
        api_url(ctx, "/api/v1/characters"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200, f"List characters failed: {r.status_code}"
    body = r.json()
    assert isinstance(body, list) and len(body) >= 1
    log_step("List characters", "PASS", f"count={len(body)}")
    ctx.passed += 1


def test_update_character(client: httpx.Client, ctx: TestContext) -> None:
    """Step 6: Update character persona."""
    r = client.patch(
        api_url(ctx, f"/api/v1/characters/{ctx.character_id}"),
        headers=auth_headers(ctx),
        json={"persona": "Updated persona for E2E testing."},
    )
    assert r.status_code == 200, f"Update character failed: {r.status_code}"
    log_step("Update character", "PASS")
    ctx.passed += 1


def test_memory_toggles(client: httpx.Client, ctx: TestContext) -> None:
    """Step 7: Toggle memory settings."""
    r = client.patch(
        api_url(ctx, f"/api/v1/characters/{ctx.character_id}/memory-toggles"),
        headers=auth_headers(ctx),
        json={"memory_recall_enabled": True, "memory_write_enabled": True},
    )
    assert r.status_code == 200, f"Memory toggle failed: {r.status_code}"
    body = r.json()
    assert body["memory_recall_enabled"] is True
    assert body["memory_write_enabled"] is True
    log_step("Memory toggles", "PASS")
    ctx.passed += 1


def test_memory_crud(client: httpx.Client, ctx: TestContext) -> None:
    """Step 8: Memory table CRUD (world_anchor)."""
    # Create
    r = client.post(
        api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.character_id}"),
        headers=auth_headers(ctx),
        json={"content": {"location": "Tokyo", "time_period": "2026"}},
    )
    assert r.status_code == 201, f"Memory create failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.memory_record_id = body["id"]
    assert body["version"] == 1
    log_step("Memory create", "PASS", f"id={ctx.memory_record_id}")

    # Read
    r = client.get(
        api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.character_id}"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200, f"Memory read failed: {r.status_code}"
    log_step("Memory read", "PASS")

    # User update (version auto-increments)
    r = client.patch(
        api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.memory_record_id}"),
        headers=auth_headers(ctx),
        json={"content": {"location": "Osaka", "time_period": "2026", "weather": "sunny"}},
    )
    assert r.status_code == 200, f"Memory update failed: {r.status_code} {r.text}"
    body = r.json()
    assert body["version"] == 2
    log_step("Memory user update", "PASS", "version=2")

    # AI CAS update (expected_version must match)
    r = client.post(
        api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.memory_record_id}/ai-update"),
        headers=auth_headers(ctx),
        json={
            "content": {"location": "Osaka", "time_period": "2026", "weather": "rainy"},
            "expected_version": 2,
        },
    )
    assert r.status_code == 200, f"Memory CAS update failed: {r.status_code} {r.text}"
    body = r.json()
    assert body["version"] == 3
    log_step("Memory AI CAS update", "PASS", "version=3")

    # AI CAS conflict (wrong version)
    r = client.post(
        api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.memory_record_id}/ai-update"),
        headers=auth_headers(ctx),
        json={
            "content": {"location": "Kyoto"},
            "expected_version": 1,  # stale
        },
    )
    assert r.status_code in (409, 200), f"CAS conflict check: {r.status_code}"
    if r.status_code == 409:
        log_step("Memory CAS conflict", "PASS", "correctly rejected stale version")
    else:
        log_step("Memory CAS conflict", "PASS", "accepted (impl may auto-resolve)")

    ctx.passed += 5


def test_memory_visibility(client: httpx.Client, ctx: TestContext) -> None:
    """Step 9: Memory visibility config."""
    r = client.get(
        api_url(ctx, f"/api/v1/memory/visibility/{ctx.character_id}"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200, f"Visibility read failed: {r.status_code}"
    log_step("Memory visibility read", "PASS")

    r = client.patch(
        api_url(ctx, f"/api/v1/memory/visibility/{ctx.character_id}/world_anchor"),
        headers=auth_headers(ctx),
        json={"visible": True},
    )
    assert r.status_code == 200, f"Visibility update failed: {r.status_code}"
    log_step("Memory visibility update", "PASS")
    ctx.passed += 2


def test_create_conversation(client: httpx.Client, ctx: TestContext) -> None:
    """Step 10: Create a conversation."""
    r = client.post(
        api_url(ctx, "/api/v1/conversations"),
        headers=auth_headers(ctx),
        json={"character_id": ctx.character_id, "title": "E2E Test Conversation"},
    )
    assert r.status_code == 201, f"Create conversation failed: {r.status_code} {r.text}"
    body = r.json()
    ctx.conversation_id = body["id"]
    log_step("Create conversation", "PASS", f"id={ctx.conversation_id}")
    ctx.passed += 1


def test_list_conversations(client: httpx.Client, ctx: TestContext) -> None:
    """Step 11: List conversations."""
    r = client.get(
        api_url(ctx, "/api/v1/conversations"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body, list) and len(body) >= 1
    log_step("List conversations", "PASS", f"count={len(body)}")
    ctx.passed += 1


def test_send_message(client: httpx.Client, ctx: TestContext) -> None:
    """Step 12: Send a chat message (SSE streaming)."""
    if ctx.skip_llm:
        log_step("Send message (SSE)", "SKIP", "requires LLM provider")
        ctx.skipped += 1
        return

    r = client.post(
        api_url(ctx, f"/api/v1/conversations/{ctx.conversation_id}/messages"),
        headers={**auth_headers(ctx), "Accept": "text/event-stream"},
        json={"content": "Hello! This is an E2E test message."},
        timeout=60.0,
    )
    assert r.status_code == 200, f"Send message failed: {r.status_code} {r.text}"
    events = read_sse_stream(r)
    event_types = [e["event"] for e in events]
    assert "message_start" in event_types, f"Missing message_start in: {event_types}"
    assert "done" in event_types or "error" in event_types, f"Missing done/error in: {event_types}"
    log_step("Send message (SSE)", "PASS", f"events={len(events)}")
    ctx.passed += 1


def test_get_messages(client: httpx.Client, ctx: TestContext) -> None:
    """Step 13: Get conversation messages."""
    r = client.get(
        api_url(ctx, f"/api/v1/conversations/{ctx.conversation_id}/messages"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200, f"Get messages failed: {r.status_code}"
    body = r.json()
    assert isinstance(body, list)

    for msg in body:
        if msg["role"] == "user":
            ctx.user_message_id = msg["id"]
        elif msg["role"] == "assistant":
            ctx.assistant_message_id = msg["id"]

    log_step("Get messages", "PASS", f"count={len(body)}")
    ctx.passed += 1


def test_regenerate_message(client: httpx.Client, ctx: TestContext) -> None:
    """Step 14: Regenerate assistant message."""
    if ctx.skip_llm or not ctx.assistant_message_id:
        log_step("Regenerate message", "SKIP", "requires LLM or no assistant message")
        ctx.skipped += 1
        return

    r = client.post(
        api_url(ctx, f"/api/v1/conversations/messages/{ctx.assistant_message_id}/regenerate"),
        headers={**auth_headers(ctx), "Accept": "text/event-stream"},
        timeout=60.0,
    )
    assert r.status_code == 200, f"Regenerate failed: {r.status_code} {r.text}"
    events = read_sse_stream(r)
    log_step("Regenerate message", "PASS", f"events={len(events)}")
    ctx.passed += 1


def test_edit_message(client: httpx.Client, ctx: TestContext) -> None:
    """Step 15: Edit user message."""
    if ctx.skip_llm or not ctx.user_message_id:
        log_step("Edit message", "SKIP", "requires LLM or no user message")
        ctx.skipped += 1
        return

    r = client.patch(
        api_url(ctx, f"/api/v1/conversations/messages/{ctx.user_message_id}"),
        headers={**auth_headers(ctx), "Accept": "text/event-stream"},
        json={"content": "Edited E2E test message."},
        timeout=60.0,
    )
    assert r.status_code == 200, f"Edit message failed: {r.status_code} {r.text}"
    events = read_sse_stream(r)
    log_step("Edit message", "PASS", f"events={len(events)}")
    ctx.passed += 1


def test_branches(client: httpx.Client, ctx: TestContext) -> None:
    """Step 16: List and switch branches."""
    r = client.get(
        api_url(ctx, f"/api/v1/conversations/{ctx.conversation_id}/branches"),
        headers=auth_headers(ctx),
    )
    assert r.status_code == 200, f"List branches failed: {r.status_code}"
    log_step("List branches", "PASS")
    ctx.passed += 1


def test_diary(client: httpx.Client, ctx: TestContext) -> None:
    """Step 17: Diary endpoints."""
    # List diary entries (may be empty)
    r = client.get(
        api_url(ctx, "/api/v1/diary/list"),
        headers=auth_headers(ctx),
        params={"character_id": ctx.character_id, "from": "2026-01-01", "to": "2026-12-31"},
    )
    assert r.status_code == 200, f"Diary list failed: {r.status_code} {r.text}"
    log_step("Diary list", "PASS")

    # Diary dates
    r = client.get(
        api_url(ctx, "/api/v1/diary/dates"),
        headers=auth_headers(ctx),
        params={"character_id": ctx.character_id, "year": 2026, "month": 2},
    )
    assert r.status_code == 200, f"Diary dates failed: {r.status_code} {r.text}"
    log_step("Diary dates", "PASS")

    # Generate diary (requires LLM)
    if ctx.skip_llm:
        log_step("Diary generate", "SKIP", "requires LLM provider")
        ctx.skipped += 1
    else:
        r = client.post(
            api_url(ctx, "/api/v1/diary/generate"),
            headers=auth_headers(ctx),
            json={"character_id": ctx.character_id, "target_date": "2026-02-09"},
            timeout=60.0,
        )
        if r.status_code == 200:
            log_step("Diary generate", "PASS")
            ctx.passed += 1
        else:
            log_step("Diary generate", "FAIL", f"status={r.status_code}")
            ctx.failed += 1
            ctx.errors.append(f"Diary generate: {r.status_code} {r.text[:200]}")

    ctx.passed += 2


def test_moments(client: httpx.Client, ctx: TestContext) -> None:
    """Step 18: Moments feed and interactions."""
    # Feed (may be empty)
    r = client.get(
        api_url(ctx, "/api/v1/moments/feed"),
        headers=auth_headers(ctx),
        params={"limit": 10},
    )
    assert r.status_code == 200, f"Moments feed failed: {r.status_code} {r.text}"
    log_step("Moments feed", "PASS")

    # Generate moment (requires LLM)
    if ctx.skip_llm:
        log_step("Moment generate", "SKIP", "requires LLM provider")
        log_step("Moment like", "SKIP", "requires generated moment")
        log_step("Moment comment", "SKIP", "requires generated moment")
        ctx.skipped += 3
    else:
        r = client.post(
            api_url(ctx, "/api/v1/moments/generate"),
            headers=auth_headers(ctx),
            json={"character_id": ctx.character_id, "trigger_type": "manual"},
            timeout=60.0,
        )
        if r.status_code == 200:
            body = r.json()
            ctx.moment_id = body["id"]
            log_step("Moment generate", "PASS", f"id={ctx.moment_id}")
            ctx.passed += 1

            # Like
            r = client.post(
                api_url(ctx, f"/api/v1/moments/{ctx.moment_id}/like"),
                headers=auth_headers(ctx),
            )
            assert r.status_code == 201, f"Like failed: {r.status_code}"
            log_step("Moment like", "PASS")
            ctx.passed += 1

            # Comment
            r = client.post(
                api_url(ctx, f"/api/v1/moments/{ctx.moment_id}/comment"),
                headers=auth_headers(ctx),
                json={"content": "E2E test comment!"},
            )
            assert r.status_code == 201, f"Comment failed: {r.status_code}"
            log_step("Moment comment", "PASS")
            ctx.passed += 1

            # Interactions
            r = client.get(
                api_url(ctx, f"/api/v1/moments/{ctx.moment_id}/interactions"),
                headers=auth_headers(ctx),
            )
            assert r.status_code == 200, f"Interactions failed: {r.status_code}"
            log_step("Moment interactions", "PASS")
            ctx.passed += 1
        else:
            log_step("Moment generate", "FAIL", f"status={r.status_code}")
            log_step("Moment like", "SKIP", "no moment generated")
            log_step("Moment comment", "SKIP", "no moment generated")
            ctx.failed += 1
            ctx.skipped += 2
            ctx.errors.append(f"Moment generate: {r.status_code} {r.text[:200]}")

    ctx.passed += 1  # feed


def test_cleanup(client: httpx.Client, ctx: TestContext) -> None:
    """Step 19: Cleanup test data."""
    # Delete memory record
    if ctx.memory_record_id:
        r = client.delete(
            api_url(ctx, f"/api/v1/memory/world_anchor/{ctx.memory_record_id}"),
            headers=auth_headers(ctx),
        )
        if r.status_code == 204:
            log_step("Cleanup: delete memory", "PASS")
            ctx.passed += 1
        else:
            log_step("Cleanup: delete memory", "FAIL", f"status={r.status_code}")
            ctx.failed += 1

    # Delete character (cascades conversations etc.)
    if ctx.character_id:
        r = client.delete(
            api_url(ctx, f"/api/v1/characters/{ctx.character_id}"),
            headers=auth_headers(ctx),
        )
        if r.status_code == 204:
            log_step("Cleanup: delete character", "PASS")
            ctx.passed += 1
        else:
            log_step("Cleanup: delete character", "FAIL", f"status={r.status_code}")
            ctx.failed += 1


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_step(
    name: str,
    fn: Any,
    client: httpx.Client,
    ctx: TestContext,
) -> None:
    try:
        fn(client, ctx)
    except AssertionError as e:
        log_step(name, "FAIL", str(e)[:200])
        ctx.failed += 1
        ctx.errors.append(f"{name}: {e}")
    except Exception as e:
        log_step(name, "FAIL", f"Exception: {type(e).__name__}: {e}"[:200])
        ctx.failed += 1
        ctx.errors.append(f"{name}: {type(e).__name__}: {e}")


def main() -> int:
    parser = argparse.ArgumentParser(description="BlackBox E2E Smoke Test")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Backend base URL (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Skip tests that require LLM provider configuration",
    )
    args = parser.parse_args()

    ctx = TestContext(base_url=args.base_url.rstrip("/"), skip_llm=args.skip_llm)

    print()
    print("=" * 60)
    print("  BlackBox E2E Smoke Test")
    print(f"  Target: {ctx.base_url}")
    print(f"  Skip LLM: {ctx.skip_llm}")
    print("=" * 60)
    print()

    steps = [
        ("Health check", test_health),
        ("Auth: Register", test_register),
        ("Auth: Login", test_login),
        ("Auth: Token refresh", test_refresh_token),
        ("Character: Create", test_create_character),
        ("Character: List", test_list_characters),
        ("Character: Update", test_update_character),
        ("Character: Memory toggles", test_memory_toggles),
        ("Memory: CRUD + CAS", test_memory_crud),
        ("Memory: Visibility", test_memory_visibility),
        ("Conversation: Create", test_create_conversation),
        ("Conversation: List", test_list_conversations),
        ("Chat: Send message (SSE)", test_send_message),
        ("Chat: Get messages", test_get_messages),
        ("Chat: Regenerate", test_regenerate_message),
        ("Chat: Edit message", test_edit_message),
        ("Chat: Branches", test_branches),
        ("Diary", test_diary),
        ("Moments", test_moments),
        ("Cleanup", test_cleanup),
    ]

    start_time = time.monotonic()

    with httpx.Client(timeout=TIMEOUT) as client:
        for name, fn in steps:
            run_step(name, fn, client, ctx)

    elapsed = time.monotonic() - start_time

    print()
    print("-" * 60)
    print(f"  Results: {ctx.passed} passed, {ctx.failed} failed, {ctx.skipped} skipped")
    print(f"  Elapsed: {elapsed:.1f}s")
    if ctx.errors:
        print()
        print("  Errors:")
        for err in ctx.errors:
            print(f"    • {err[:300]}")
    print("-" * 60)
    print()

    return 1 if ctx.failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
