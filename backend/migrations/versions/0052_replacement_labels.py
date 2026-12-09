"""Labels of replacement parcels, e.g. after transport damage (ADR 0061).

Revision ID: 0052
Revises: 0051
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0052"
down_revision: str | None = "0051"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "replacement_labels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("from_stock", sa.Boolean(), nullable=False),
        sa.Column("carrier", sa.Text(), nullable=False),
        sa.Column("product", sa.Text(), nullable=False),
        sa.Column("shipment_number", sa.Text(), nullable=False),
        sa.Column("weight_g", sa.Integer(), nullable=False),
        sa.Column("print_format", sa.Text(), nullable=False),
        sa.Column("document", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_replacement_labels"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["sales.orders.id"],
            name="fk_replacement_labels_order_id_orders",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "reason IN ('transport_damage', 'lost', 'wrong_item', 'other')",
            name="ck_replacement_labels_reason",
        ),
        sa.CheckConstraint(
            "product IN ('V01PAK', 'V53WPAK')", name="ck_replacement_labels_product"
        ),
        sa.CheckConstraint(
            "shipment_number <> ''", name="ck_replacement_labels_shipment_number_not_empty"
        ),
        sa.CheckConstraint(
            "weight_g BETWEEN 10 AND 31500", name="ck_replacement_labels_weight_range"
        ),
        schema="sales",
    )
    op.create_index(
        "replacement_labels_order_idx",
        "replacement_labels",
        ["order_id", "created_at"],
        schema="sales",
    )


def downgrade() -> None:
    op.drop_index("replacement_labels_order_idx", table_name="replacement_labels", schema="sales")
    op.drop_table("replacement_labels", schema="sales")
