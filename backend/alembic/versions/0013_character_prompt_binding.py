"""add prompt/diary/moment template binding FKs to ai_characters

Revision ID: 0013_character_prompt_binding
Revises: 0012_vectors
Create Date: 2026-02-10
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0013_character_prompt_binding"
down_revision: Union[str, None] = "0012_vectors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- DDL: add 3 FK columns ---
    op.add_column(
        "ai_characters",
        sa.Column(
            "prompt_template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "ai_characters",
        sa.Column(
            "diary_template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "ai_characters",
        sa.Column(
            "moment_template_id",
            UUID(as_uuid=True),
            sa.ForeignKey("prompt_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_ai_characters_prompt_template_id",
        "ai_characters",
        ["prompt_template_id"],
    )
    op.create_index(
        "ix_ai_characters_diary_template_id",
        "ai_characters",
        ["diary_template_id"],
    )
    op.create_index(
        "ix_ai_characters_moment_template_id",
        "ai_characters",
        ["moment_template_id"],
    )

    # --- Data migration: copy active character-specific bindings ---
    conn = op.get_bind()
    for col, scope_val in [
        ("prompt_template_id", "chat"),
        ("diary_template_id", "diary"),
        ("moment_template_id", "moment"),
    ]:
        conn.execute(
            sa.text(f"""
                UPDATE ai_characters c
                SET {col} = t.id
                FROM prompt_templates t
                WHERE t.character_id = c.id
                  AND t.scope = :scope
                  AND t.is_active = true
            """),
            {"scope": scope_val},
        )


def downgrade() -> None:
    op.drop_index("ix_ai_characters_moment_template_id", table_name="ai_characters")
    op.drop_index("ix_ai_characters_diary_template_id", table_name="ai_characters")
    op.drop_index("ix_ai_characters_prompt_template_id", table_name="ai_characters")
    op.drop_column("ai_characters", "moment_template_id")
    op.drop_column("ai_characters", "diary_template_id")
    op.drop_column("ai_characters", "prompt_template_id")
