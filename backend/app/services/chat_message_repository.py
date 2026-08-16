from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import (
    MESSAGE_FORMAT_VERSION,
    ChatMessage,
    ChatMessageAsset,
    Conversation,
)
from app.models.media import MediaAsset
from app.schemas.chat_message import MESSAGE_PARTS_ADAPTER, MessageUpsert


class ChatMessageRepositoryError(Exception):
    pass


class ChatMessageNotFoundError(ChatMessageRepositoryError):
    pass


class ChatMessageConflictError(ChatMessageRepositoryError):
    pass


class ChatMessageValidationError(ChatMessageRepositoryError):
    pass


def _part_media_asset_id(part: dict[str, Any]) -> uuid.UUID | None:
    provider_metadata = part.get("provider_metadata")
    if isinstance(provider_metadata, dict):
        blackbox = provider_metadata.get("blackbox")
        if isinstance(blackbox, dict) and blackbox.get("media_asset_id"):
            try:
                return uuid.UUID(str(blackbox["media_asset_id"]))
            except ValueError as exc:
                raise ChatMessageValidationError(
                    "provider_metadata.blackbox.media_asset_id must be a UUID"
                ) from exc

    if part.get("type") == "data-sticker" and isinstance(part.get("data"), dict):
        media_asset_id = part["data"].get("media_asset_id")
        if media_asset_id:
            try:
                return uuid.UUID(str(media_asset_id))
            except ValueError as exc:
                raise ChatMessageValidationError(
                    "data-sticker.data.media_asset_id must be a UUID"
                ) from exc
    return None


def message_asset_references(
    parts: Iterable[dict[str, Any]],
) -> tuple[tuple[int, uuid.UUID], ...]:
    references: list[tuple[int, uuid.UUID]] = []
    for part_index, part in enumerate(parts):
        media_asset_id = _part_media_asset_id(part)
        if media_asset_id is not None:
            references.append((part_index, media_asset_id))
    return tuple(references)


class ChatMessageRepository:
    def __init__(self, db: AsyncSession):
        self._db = db

    async def get_owned_conversation(
        self,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        for_update: bool = False,
    ) -> Conversation:
        statement = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        if for_update:
            statement = statement.with_for_update()
        result = await self._db.execute(statement)
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise ChatMessageNotFoundError("Conversation not found")
        return conversation

    async def get_message(
        self,
        *,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
        include_deleted: bool = False,
    ) -> ChatMessage:
        conditions = [
            ChatMessage.id == message_id,
            ChatMessage.conversation_id == conversation_id,
        ]
        if not include_deleted:
            conditions.append(ChatMessage.deleted_at.is_(None))
        result = await self._db.execute(select(ChatMessage).where(*conditions))
        message = result.scalar_one_or_none()
        if message is None:
            raise ChatMessageNotFoundError("Message not found")
        return message

    async def upsert(
        self,
        *,
        conversation: Conversation,
        user_id: uuid.UUID,
        message_id: uuid.UUID,
        payload: MessageUpsert,
    ) -> ChatMessage:
        if payload.parent_id is not None:
            await self.get_message(
                conversation_id=conversation.id,
                message_id=payload.parent_id,
            )

        try:
            serialized_parts = MESSAGE_PARTS_ADAPTER.dump_python(
                payload.parts,
                mode="json",
            )
        except ValidationError as exc:
            raise ChatMessageValidationError(str(exc)) from exc

        asset_references = message_asset_references(serialized_parts)
        await self._validate_asset_ownership(
            user_id=user_id,
            asset_ids={asset_id for _, asset_id in asset_references},
        )

        result = await self._db.execute(
            select(ChatMessage).where(ChatMessage.id == message_id).with_for_update()
        )
        message = result.scalar_one_or_none()
        if message is None:
            message = ChatMessage(
                id=message_id,
                conversation_id=conversation.id,
                parent_id=payload.parent_id,
                role=payload.role,
                parts=serialized_parts,
                metadata_=dict(payload.metadata),
                status=payload.status,
                format_version=MESSAGE_FORMAT_VERSION,
            )
            self._db.add(message)
        else:
            if message.conversation_id != conversation.id:
                raise ChatMessageConflictError(
                    "Message ID already belongs to another conversation"
                )
            if message.role != payload.role or message.parent_id != payload.parent_id:
                raise ChatMessageConflictError(
                    "Idempotent message upsert cannot change role or parent_id"
                )
            message.parts = serialized_parts
            message.metadata_ = dict(payload.metadata)
            message.status = payload.status
            message.format_version = MESSAGE_FORMAT_VERSION
            message.deleted_at = None

        await self._db.flush()
        await self._replace_asset_references(
            message_id=message.id,
            references=asset_references,
        )
        return message

    async def set_active_head(
        self,
        *,
        conversation: Conversation,
        message_id: uuid.UUID | None,
    ) -> None:
        if message_id is not None:
            await self.get_message(
                conversation_id=conversation.id,
                message_id=message_id,
            )
        conversation.active_message_id = message_id
        await self._db.flush()

    async def _validate_asset_ownership(
        self,
        *,
        user_id: uuid.UUID,
        asset_ids: set[uuid.UUID],
    ) -> None:
        if not asset_ids:
            return
        result = await self._db.execute(
            select(MediaAsset.id).where(
                MediaAsset.id.in_(asset_ids),
                MediaAsset.user_id == user_id,
            )
        )
        owned_ids = set(result.scalars().all())
        if owned_ids != asset_ids:
            raise ChatMessageValidationError(
                "Message references a missing or cross-user media asset"
            )

    async def _replace_asset_references(
        self,
        *,
        message_id: uuid.UUID,
        references: tuple[tuple[int, uuid.UUID], ...],
    ) -> None:
        await self._db.execute(
            delete(ChatMessageAsset).where(ChatMessageAsset.message_id == message_id)
        )
        for display_order, (part_index, asset_id) in enumerate(references):
            self._db.add(
                ChatMessageAsset(
                    message_id=message_id,
                    media_asset_id=asset_id,
                    part_index=part_index,
                    display_order=display_order,
                )
            )
        await self._db.flush()
