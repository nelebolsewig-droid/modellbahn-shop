"""Where a help topic's photos stand: below the text or beside it.

Revision ID: 0046
Revises: 0045
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0046"
down_revision: str | None = "0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "help_topics",
        sa.Column("photo_layout", sa.Text(), nullable=False, server_default="below"),
        schema="site",
    )
    op.create_check_constraint(
        "ck_help_topics_photo_layout",
        "help_topics",
        "photo_layout IN ('below', 'beside')",
        schema="site",
    )


def downgrade() -> None:
    op.drop_constraint("ck_help_topics_photo_layout", "help_topics", schema="site")
    op.drop_column("help_topics", "photo_layout", schema="site")
