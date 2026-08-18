#!/usr/bin/env python3
"""Rebuild Hindsight banks from the effective BlackBox chat history.

The command is intentionally read-only unless ``--execute`` is supplied. It
does not delete legacy data; the destructive Alembic cutover remains a
separate, explicitly ordered step after this script reaches a clean terminal
state.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

import asyncpg
import httpx


def bank_id(user_id: uuid.UUID, character_id: uuid.UUID) -> str:
    digest = hashlib.sha256(
        b"blackbox-memory-bank-v1\0" + user_id.bytes + character_id.bytes
    ).digest()
    return "bb-" + digest[:16].hex()


def text_from_parts(parts: Any) -> str:
    if not isinstance(parts, list):
        return ""
    return "".join(
        str(part.get("text") or "")
        for part in parts
        if isinstance(part, dict) and part.get("type") == "text"
    ).strip()


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def effective_chain(messages: Iterable[asyncpg.Record], head_id: uuid.UUID | None) -> list[asyncpg.Record]:
    by_id = {row["id"]: row for row in messages}
    chain: list[asyncpg.Record] = []
    current = head_id
    seen: set[uuid.UUID] = set()
    while current and current not in seen:
        seen.add(current)
        row = by_id.get(current)
        if row is None:
            break
        chain.append(row)
        current = row["parent_id"]
    chain.reverse()
    return chain


class Hindsight:
    def __init__(self, client: httpx.AsyncClient, base_url: str, execute: bool) -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.execute = execute
        self.operations: list[tuple[str, str]] = []

    def url(self, bank: str, *parts: str) -> str:
        encoded_parts = "/".join(quote(part, safe="") for part in parts)
        return f"/v1/default/banks/{quote(bank, safe='')}/{encoded_parts}"

    async def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        *,
        allow_not_found: bool = False,
    ) -> dict[str, Any] | None:
        if not self.execute:
            return {}
        response = await self.client.request(method, f"{self.base_url}{path}", json=body)
        if allow_not_found and response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise RuntimeError(f"Hindsight {response.status_code}: {response.text[:1000]}")
        if not response.content:
            return {}
        value = response.json()
        return value if isinstance(value, dict) else {"value": value}

    async def ensure_bank(self, bank: str, name: str) -> None:
        await self.request("PUT", f"/v1/default/banks/{bank}", {"name": name})

    async def delete_document(self, bank: str, document_id: str) -> None:
        await self.request(
            "DELETE",
            self.url(bank, "documents", document_id),
            allow_not_found=True,
        )

    async def replace_document(
        self,
        bank: str,
        document_id: str,
        items: list[dict[str, Any]],
        operation_id: uuid.UUID,
    ) -> None:
        body = {
            "items": [{**item, "update_mode": "replace"} for item in items],
            "async": True,
            "operation_id": str(operation_id),
        }
        result = await self.request("POST", self.url(bank, "memories"), body)
        if self.execute and result is not None:
            operation = result.get("operation_id") or str(operation_id)
            self.operations.append((bank, str(operation)))

    async def upsert_mental_model(self, bank: str, profile_id: uuid.UUID, profile_name: str) -> None:
        mental_model_id = f"relationship-{profile_id}"
        body = {
            "name": f"{profile_name} relationship",
            "source_query": "What is the current relationship with this user identity, and what should the companion remember about the relationship?",
            "tags": [f"profile:{profile_id}"],
            "max_tokens": 2048,
            "trigger": {"refresh_after_consolidation": True},
        }
        existing = await self.request(
            "GET",
            self.url(bank, "mental-models", mental_model_id),
            allow_not_found=True,
        )
        if existing is None:
            result = await self.request(
                "POST",
                self.url(bank, "mental-models"),
                {"id": mental_model_id, **body},
            )
        else:
            await self.request(
                "PATCH",
                self.url(bank, "mental-models", mental_model_id),
                body,
            )
            result = await self.request(
                "POST",
                self.url(bank, "mental-models", mental_model_id, "refresh"),
            )
        if self.execute and result is not None and result.get("operation_id"):
            self.operations.append((bank, str(result["operation_id"])))

    async def wait_operations(self) -> None:
        if not self.execute:
            return
        pending = set(self.operations)
        self.operations.clear()
        retried: set[tuple[str, str]] = set()
        terminal = {"completed", "failed", "cancelled"}
        while pending:
            next_pending: set[tuple[str, str]] = set()
            for bank, operation_id in pending:
                result = await self.request("GET", self.url(bank, "operations", operation_id))
                if result is None:
                    raise RuntimeError(f"Hindsight operation {operation_id} returned no status")
                status = str(result.get("status") or "unknown").lower()
                if status not in terminal:
                    next_pending.add((bank, operation_id))
                elif status == "failed" and (bank, operation_id) not in retried:
                    await self.request(
                        "POST",
                        self.url(bank, "operations", operation_id, "retry"),
                    )
                    retried.add((bank, operation_id))
                    next_pending.add((bank, operation_id))
                elif status != "completed":
                    raise RuntimeError(f"Hindsight operation {operation_id} ended as {status}: {result.get('error_message')}")
            pending = next_pending
            if pending:
                await asyncio.sleep(2)


async def migrate(args: argparse.Namespace) -> int:
    database_url = args.database_url or os.environ.get("DATABASE_URL", "")
    database_url = database_url.replace("postgresql+asyncpg://", "postgresql://")
    if not database_url:
        raise RuntimeError("DATABASE_URL or --database-url is required")
    hindsight_url = args.hindsight_url or os.environ.get("HINDSIGHT_API_URL", "http://127.0.0.1:8888")

    pool = await asyncpg.create_pool(database_url, min_size=1, max_size=4)
    try:
        async with pool.acquire() as connection:
            conversations = await connection.fetch(
                "SELECT c.id, c.user_id, c.character_id, c.user_profile_id, c.active_message_id, "
                "c.title, ch.name AS character_name, up.username AS profile_name "
                "FROM conversations c JOIN ai_characters ch ON ch.id = c.character_id "
                "JOIN user_profiles up ON up.id = c.user_profile_id WHERE c.status <> 'deleted' "
                "ORDER BY c.user_id, c.character_id, c.created_at"
            )
            character_ids = {(row["user_id"], row["character_id"]) for row in conversations}
            calendar_rows = await connection.fetch(
                "SELECT me.id, me.user_id, me.character_id, me.title, ch.name AS character_name, "
                "COALESCE(me.event_date::date, NULLIF(me.content->>'date', '')::date) AS event_date, "
                "COALESCE(me.content->>'note', me.description) AS note "
                "FROM memory_events me JOIN ai_characters ch ON ch.id = me.character_id "
                "WHERE me.content->>'kind' = 'anniversary' "
                "AND COALESCE(me.event_date::date, NULLIF(me.content->>'date', '')::date) IS NOT NULL"
            )
            profile_rows = await connection.fetch(
                "SELECT DISTINCT c.user_id, c.character_id, c.user_profile_id, up.username "
                "FROM conversations c JOIN user_profiles up ON up.id = c.user_profile_id "
                "WHERE c.status <> 'deleted'"
            )

            print(json.dumps({
                "conversations": len(conversations),
                "characters": len(character_ids | {(row["user_id"], row["character_id"]) for row in calendar_rows}),
                "anniversaries": len(calendar_rows),
                "mental_models": len(profile_rows),
                "execute": args.execute,
            }, ensure_ascii=False))
            if not args.execute:
                return 0

            async with httpx.AsyncClient(timeout=60) as client:
                hindsight = Hindsight(client, hindsight_url, True)
                grouped: dict[tuple[uuid.UUID, uuid.UUID], list[asyncpg.Record]] = {}
                for row in conversations:
                    grouped.setdefault((row["user_id"], row["character_id"]), []).append(row)

                for (user_id, character_id), rows in grouped.items():
                    bank = bank_id(user_id, character_id)
                    await hindsight.ensure_bank(bank, rows[0]["character_name"])
                    for conversation in rows:
                        messages = await connection.fetch(
                            "SELECT id, parent_id, role, parts, metadata, created_at FROM chat_messages "
                            "WHERE conversation_id = $1 AND deleted_at IS NULL",
                            conversation["id"],
                        )
                        chain = effective_chain(messages, conversation["active_message_id"])
                        items = []
                        for message in chain:
                            content = text_from_parts(message["parts"])
                            if not content:
                                continue
                            items.append({
                                "content": content,
                                "context": f"角色：{conversation['character_name']}；用户身份：{conversation['profile_name']}；会话：{conversation['id']}",
                                "timestamp": iso(message["created_at"]),
                                "metadata": {"role": message["role"], "profile_id": str(conversation["user_profile_id"]), "profile_name": conversation["profile_name"], "conversation_id": str(conversation["id"]), "source": "blackbox-migration"},
                                "document_id": f"conversation:{conversation['id']}",
                                "tags": [f"profile:{conversation['user_profile_id']}", f"conversation:{conversation['id']}", f"role:{message['role']}", "source:chat"],
                                "observation_scopes": [[f"profile:{conversation['user_profile_id']}"]],
                            })
                        if items:
                            await hindsight.replace_document(bank, f"conversation:{conversation['id']}", items, uuid.uuid5(uuid.NAMESPACE_URL, f"retain:{conversation['id']}"))
                        else:
                            await hindsight.delete_document(bank, f"conversation:{conversation['id']}")

                for anniversary in calendar_rows:
                    bank = bank_id(anniversary["user_id"], anniversary["character_id"])
                    await hindsight.ensure_bank(bank, anniversary["character_name"])
                    content = f"纪念日：{anniversary['title']}（{anniversary['event_date']}）"
                    if anniversary["note"]:
                        content += f"；备注：{anniversary['note']}"
                    await hindsight.replace_document(
                        bank,
                        f"calendar-anniversary:{anniversary['id']}",
                        [{"content": content, "context": "BlackBox 日历周年纪念", "timestamp": anniversary["event_date"].isoformat(), "metadata": {"source": "calendar", "anniversary_id": str(anniversary["id"])}, "document_id": f"calendar-anniversary:{anniversary['id']}", "tags": ["source:calendar", "kind:anniversary"], "observation_scopes": "shared"}],
                        uuid.uuid5(uuid.NAMESPACE_URL, f"anniversary:{anniversary['id']}"),
                    )
                await hindsight.wait_operations()

                for profile in profile_rows:
                    bank = bank_id(profile["user_id"], profile["character_id"])
                    await hindsight.upsert_mental_model(
                        bank,
                        profile["user_profile_id"],
                        profile["username"],
                    )
                await hindsight.wait_operations()
    finally:
        await pool.close()
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="write banks and wait for every operation")
    parser.add_argument("--database-url")
    parser.add_argument("--hindsight-url")
    return parser.parse_args()


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(migrate(parse_args())))
    except (OSError, RuntimeError, asyncpg.PostgresError, httpx.HTTPError) as error:
        print(f"migration failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
