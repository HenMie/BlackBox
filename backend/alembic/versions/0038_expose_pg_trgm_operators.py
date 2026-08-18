"""Expose pg_trgm operators to Hindsight connections.

Hindsight creates extensions while its dedicated schema is active. PostgreSQL
then installs pg_trgm operators in that schema, but Hindsight emits unqualified
trigram operators from connections whose search path does not include it.

Revision ID: 0038_expose_pg_trgm_operators
Revises: 0037_hindsight_memory_cutover
"""

from collections.abc import Sequence

from alembic import op


revision: str = "0038_expose_pg_trgm_operators"
down_revision: str | None = "0037_hindsight_memory_cutover"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public")
    op.execute(
        """
        DO $$
        DECLARE
            extension_schema text;
        BEGIN
            SELECT namespace.nspname
            INTO extension_schema
            FROM pg_extension AS extension
            JOIN pg_namespace AS namespace
              ON namespace.oid = extension.extnamespace
            WHERE extension.extname = 'pg_trgm';

            IF extension_schema IS DISTINCT FROM 'public' THEN
                EXECUTE 'ALTER EXTENSION pg_trgm SET SCHEMA public';
            END IF;
        END
        $$
        """
    )


def downgrade() -> None:
    raise RuntimeError(
        "0038_expose_pg_trgm_operators is irreversible; moving pg_trgm out of "
        "public would break Hindsight trigram queries"
    )
