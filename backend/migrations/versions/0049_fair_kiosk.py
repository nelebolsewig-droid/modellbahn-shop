"""The fair's iPad (ADR 0057): kiosk tokens, fair orders, payment at the stand, wishes.

Revision ID: 0049
Revises: 0048
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0049"
down_revision: str | None = "0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "kiosks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.CHAR(64), nullable=False),
        sa.Column("started_by", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("expires_at > started_at", name="ck_kiosks_expires_after_start"),
        sa.PrimaryKeyConstraint("id", name="pk_kiosks"),
        sa.UniqueConstraint("token_hash", name="uq_kiosks_token_hash"),
        schema="sales",
    )
    op.create_table(
        "fair_wishes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kiosk_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=False, server_default=""),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("text <> ''", name="ck_fair_wishes_text"),
        sa.ForeignKeyConstraint(
            ["kiosk_id"],
            ["sales.kiosks.id"],
            name="fk_fair_wishes_kiosk_id_kiosks",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_fair_wishes"),
        schema="sales",
    )
    op.create_index("fair_wishes_created_idx", "fair_wishes", ["created_at"], schema="sales")
    op.add_column(
        "orders",
        sa.Column("taken_at_fair", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="sales",
    )
    op.drop_constraint("ck_payments_checkout_url", "payments", schema="sales")
    op.create_check_constraint(
        "ck_payments_checkout_url",
        "payments",
        "(status = 'pending' AND provider NOT IN ('bank_transfer', 'stand')) "
        "= (checkout_url IS NOT NULL)",
        schema="sales",
    )


def downgrade() -> None:
    op.execute("DELETE FROM sales.payments WHERE provider = 'stand' AND status = 'pending'")
    op.drop_constraint("ck_payments_checkout_url", "payments", schema="sales")
    op.create_check_constraint(
        "ck_payments_checkout_url",
        "payments",
        "(status = 'pending' AND provider <> 'bank_transfer') = (checkout_url IS NOT NULL)",
        schema="sales",
    )
    op.drop_column("orders", "taken_at_fair", schema="sales")
    op.drop_index("fair_wishes_created_idx", "fair_wishes", schema="sales")
    op.drop_table("fair_wishes", schema="sales")
    op.drop_table("kiosks", schema="sales")
