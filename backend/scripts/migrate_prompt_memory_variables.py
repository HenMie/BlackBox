from __future__ import annotations

import asyncio
import re

from sqlalchemy import or_, select

from app.db import async_session
from app.models.prompt import PromptBlock


# 旧变量 -> 新变量（memory.summary 参数会被移除）
_MEMORY_SUMMARY_PATTERN = re.compile(
    r"\{\{\s*memory\.summary(?:\([^{}]*\))?\s*\}\}",
    re.IGNORECASE,
)
_RAG_CONTEXT_PATTERN = re.compile(
    r"\{\{\s*rag\.context\s*\}\}",
    re.IGNORECASE,
)


def _migrate_content(content: str) -> tuple[str, bool]:
    migrated = _MEMORY_SUMMARY_PATTERN.sub("{{memory.structured_hits}}", content)
    migrated = _RAG_CONTEXT_PATTERN.sub("{{memory.chat_hits}}", migrated)
    return migrated, migrated != content


async def run() -> None:
    updated_count = 0
    scanned_count = 0

    async with async_session() as db:
        result = await db.execute(
            select(PromptBlock).where(
                or_(
                    PromptBlock.content.ilike("%memory.summary%"),
                    PromptBlock.content.ilike("%rag.context%"),
                )
            )
        )
        blocks = list(result.scalars().all())
        scanned_count = len(blocks)

        for block in blocks:
            content = block.content or ""
            migrated, changed = _migrate_content(content)
            if not changed:
                continue
            block.content = migrated
            updated_count += 1

        if updated_count > 0:
            await db.commit()

    print(f"Scanned blocks: {scanned_count}")
    print(f"Updated blocks: {updated_count}")


if __name__ == "__main__":
    asyncio.run(run())
