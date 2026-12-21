"""Expenses for the profit share of the two partners (ADR 0063).

Revision ID: 0054
Revises: 0053
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0054"
down_revision: str | None = "0053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "expenses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("spent_on", sa.Date(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("gross_cents", sa.Integer(), nullable=False),
        sa.Column("vat_percent", sa.SmallInteger(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_expenses"),
        sa.CheckConstraint("gross_cents > 0", name="ck_expenses_gross_positive"),
        sa.CheckConstraint("vat_percent IN (0, 7, 19)", name="ck_expenses_vat_percent"),
        sa.CheckConstraint(
            "category IN ('material', 'shipping', 'fees', 'software', 'fair', "
            "'equipment', 'other')",
            name="ck_expenses_category",
        ),
        schema="sales",
    )
    op.create_index("expenses_spent_on_idx", "expenses", ["spent_on"], schema="sales")


def downgrade() -> None:
    op.drop_index("expenses_spent_on_idx", table_name="expenses", schema="sales")
    op.drop_table("expenses", schema="sales")
