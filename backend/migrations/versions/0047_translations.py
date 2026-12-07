"""Translations of the shop's texts (ADR 0056).

Revision ID: 0047
Revises: 0046
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0047"
down_revision: str | None = "0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA i18n")
    op.create_table(
        "translations",
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("source_key", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "language IN ('en', 'fr', 'nl', 'cs', 'uk', 'ru')", name="ck_translations_language"
        ),
        sa.CheckConstraint("text <> ''", name="ck_translations_text"),
        sa.PrimaryKeyConstraint("language", "source_key", name="pk_translations"),
        schema="i18n",
    )


def downgrade() -> None:
    op.drop_table("translations", schema="i18n")
    op.execute("DROP SCHEMA i18n")
