"""Sonderwünsche also from the shop's page and the phone, not only the fair's iPad (ADR 0058).

Revision ID: 0053
Revises: 0052
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0053"
down_revision: str | None = "0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fair_wishes",
        sa.Column("source", sa.Text(), server_default=sa.text("'fair'"), nullable=False),
        schema="sales",
    )
    op.create_check_constraint(
        "ck_fair_wishes_source",
        "fair_wishes",
        "source IN ('fair', 'shop', 'phone')",
        schema="sales",
    )
    op.alter_column("fair_wishes", "kiosk_id", nullable=True, schema="sales")


def downgrade() -> None:
    op.execute("DELETE FROM sales.fair_wishes WHERE kiosk_id IS NULL")
    op.alter_column("fair_wishes", "kiosk_id", nullable=False, schema="sales")
    op.drop_constraint("ck_fair_wishes_source", "fair_wishes", schema="sales")
    op.drop_column("fair_wishes", "source", schema="sales")
