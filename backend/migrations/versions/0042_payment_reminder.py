"""Remember when a customer was reminded of a bank transfer still to come.

Written by hand like the migrations before.

- ``sales.orders.payment_reminded_at``: when the payment reminder went out (seven days
  after the order by the shop's job, or by hand in the Stellwerk).

Revision ID: 0042
Revises: 0041
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("payment_reminded_at", sa.DateTime(timezone=True)),
        schema="sales",
    )


def downgrade() -> None:
    op.drop_column("orders", "payment_reminded_at", schema="sales")
