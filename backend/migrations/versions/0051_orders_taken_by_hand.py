"""Orders taken by hand on the phone or from WhatsApp (ADR 0060).

Revision ID: 0051
Revises: 0050
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0051"
down_revision: str | None = "0050"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("taken_via", sa.Text(), nullable=True), schema="sales")
    op.add_column(
        "orders",
        sa.Column("contact_phone", sa.Text(), nullable=False, server_default=""),
        schema="sales",
    )
    op.create_check_constraint(
        "ck_orders_taken_via", "orders", "taken_via IN ('phone', 'whatsapp')", schema="sales"
    )


def downgrade() -> None:
    op.drop_constraint("ck_orders_taken_via", "orders", schema="sales")
    op.drop_column("orders", "contact_phone", schema="sales")
    op.drop_column("orders", "taken_via", schema="sales")
