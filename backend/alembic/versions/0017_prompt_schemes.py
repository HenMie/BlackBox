"""add prompt schemes domain and character bindings

Revision ID: 0017_prompt_schemes
Revises: 0016_table_fill_schemes
Create Date: 2026-02-12
"""

from typing import Sequence, Union
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0017_prompt_schemes"
down_revision: Union[str, None] = "0016_table_fill_schemes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "prompt_schemes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False, server_default="chat"),
        sa.Column(
            "template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "model_preset_id",
            UUID(as_uuid=True),
            sa.ForeignKey("model_presets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("temperature", sa.Float, nullable=False, server_default="0.7"),
        sa.Column("top_p", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("max_tokens", sa.Integer, nullable=False, server_default="4096"),
        sa.Column("reasoning_effort", sa.String(20), nullable=True),
        sa.Column("enable_thinking", sa.Boolean, nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_index("ix_prompt_schemes_user_id", "prompt_schemes", ["user_id"])
    op.create_index("ix_prompt_schemes_template_id", "prompt_schemes", ["template_id"])
    op.create_index("ix_prompt_schemes_model_preset_id", "prompt_schemes", ["model_preset_id"])

    op.add_column(
        "ai_characters",
        sa.Column(
            "chat_scheme_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "ai_characters",
        sa.Column(
            "diary_scheme_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "ai_characters",
        sa.Column(
            "moment_scheme_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_ai_characters_chat_scheme_id", "ai_characters", ["chat_scheme_id"])
    op.create_index("ix_ai_characters_diary_scheme_id", "ai_characters", ["diary_scheme_id"])
    op.create_index("ix_ai_characters_moment_scheme_id", "ai_characters", ["moment_scheme_id"])

    conn = op.get_bind()

    rows = conn.execute(
        sa.text(
            """
            SELECT id, user_id, scope, model_preset_id, temperature, top_p, max_tokens,
                   reasoning_effort, enable_thinking
            FROM prompt_templates
            """
        )
    ).mappings().all()

    scheme_map: dict[tuple[str, str], str] = {}

    for row in rows:
        scheme_id = uuid.uuid4()

        conn.execute(
            sa.text(
                """
                INSERT INTO prompt_schemes (
                    id, user_id, name, scope, template_id, model_preset_id,
                    temperature, top_p, max_tokens, reasoning_effort, enable_thinking
                ) VALUES (
                    :id, :user_id, :name, :scope, :template_id, :model_preset_id,
                    :temperature, :top_p, :max_tokens, :reasoning_effort, :enable_thinking
                )
                """
            ),
            {
                "id": scheme_id,
                "user_id": row["user_id"],
                "name": f"{row['scope']}-{row['id']}"[:100],
                "scope": row["scope"],
                "template_id": row["id"],
                "model_preset_id": row["model_preset_id"],
                "temperature": row["temperature"],
                "top_p": row["top_p"],
                "max_tokens": row["max_tokens"],
                "reasoning_effort": row["reasoning_effort"],
                "enable_thinking": row["enable_thinking"],
            },
        )
        scheme_map[(str(row["user_id"]), str(row["id"]))] = str(scheme_id)

    chars = conn.execute(
        sa.text(
            """
            SELECT id, user_id, prompt_template_id, diary_template_id, moment_template_id
            FROM ai_characters
            """
        )
    ).mappings().all()

    for row in chars:
        user_key = str(row["user_id"])
        updates = {}

        if row["prompt_template_id"] is not None:
            sid = scheme_map.get((user_key, str(row["prompt_template_id"])))
            if sid:
                updates["chat_scheme_id"] = sid

        if row["diary_template_id"] is not None:
            sid = scheme_map.get((user_key, str(row["diary_template_id"])))
            if sid:
                updates["diary_scheme_id"] = sid

        if row["moment_template_id"] is not None:
            sid = scheme_map.get((user_key, str(row["moment_template_id"])))
            if sid:
                updates["moment_scheme_id"] = sid

        if updates:
            conn.execute(
                sa.text(
                    """
                    UPDATE ai_characters
                    SET chat_scheme_id = COALESCE(:chat_scheme_id, chat_scheme_id),
                        diary_scheme_id = COALESCE(:diary_scheme_id, diary_scheme_id),
                        moment_scheme_id = COALESCE(:moment_scheme_id, moment_scheme_id)
                    WHERE id = :character_id
                    """
                ),
                {
                    "character_id": row["id"],
                    "chat_scheme_id": updates.get("chat_scheme_id"),
                    "diary_scheme_id": updates.get("diary_scheme_id"),
                    "moment_scheme_id": updates.get("moment_scheme_id"),
                },
            )


def downgrade() -> None:
    op.drop_index("ix_ai_characters_moment_scheme_id", table_name="ai_characters")
    op.drop_index("ix_ai_characters_diary_scheme_id", table_name="ai_characters")
    op.drop_index("ix_ai_characters_chat_scheme_id", table_name="ai_characters")
    op.drop_column("ai_characters", "moment_scheme_id")
    op.drop_column("ai_characters", "diary_scheme_id")
    op.drop_column("ai_characters", "chat_scheme_id")

    op.drop_index("ix_prompt_schemes_model_preset_id", table_name="prompt_schemes")
    op.drop_index("ix_prompt_schemes_template_id", table_name="prompt_schemes")
    op.drop_index("ix_prompt_schemes_user_id", table_name="prompt_schemes")
    op.drop_table("prompt_schemes")
