"""Return labels for customers (ADR 0057).

Revision ID: 0048
Revises: 0047
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0048"
down_revision: str | None = "0047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "return_labels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("carrier", sa.Text(), nullable=False),
        sa.Column("shipment_number", sa.Text(), nullable=False),
        sa.Column("weight_g", sa.Integer(), nullable=False),
        sa.Column("document", sa.LargeBinary(), nullable=False),
        sa.Column("qr_code", sa.LargeBinary(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_return_labels"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["sales.orders.id"],
            name="fk_return_labels_order_id_orders",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "shipment_number <> ''", name="ck_return_labels_shipment_number_not_empty"
        ),
        sa.CheckConstraint("weight_g BETWEEN 10 AND 31500", name="ck_return_labels_weight_range"),
        schema="sales",
    )
    op.create_index(
        "return_labels_order_idx",
        "return_labels",
        ["order_id", "created_at"],
        schema="sales",
    )


def downgrade() -> None:
    op.drop_index("return_labels_order_idx", table_name="return_labels", schema="sales")
    op.drop_table("return_labels", schema="sales")
