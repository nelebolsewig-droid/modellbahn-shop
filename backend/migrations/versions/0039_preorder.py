"""Pre-orders (ADR 0041): a variant can be sold as "Vorbestellen", maybe with a date.

Decals already in the catalogue become pre-orders: they are designed but still go to
print. Written by hand like the migrations before.

Revision ID: 0039
Revises: 0038
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0039"
down_revision: str | None = "0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "variants",
        sa.Column("preorder", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        schema="catalog",
    )
    op.add_column("variants", sa.Column("available_from", sa.Date()), schema="catalog")
    op.create_check_constraint(
        "ck_variants_preorder_only_made_again",
        "variants",
        "allow_backorder OR NOT preorder",
        schema="catalog",
    )
    op.create_check_constraint(
        "ck_variants_available_from_only_preorder",
        "variants",
        "preorder OR available_from IS NULL",
        schema="catalog",
    )
    op.execute(
        "UPDATE catalog.variants SET preorder = true "
        "WHERE finish_code = 'decal' AND allow_backorder"
    )


def downgrade() -> None:
    for name in ("available_from_only_preorder", "preorder_only_made_again"):
        op.drop_constraint(f"ck_variants_{name}", "variants", schema="catalog", type_="check")
    op.drop_column("variants", "available_from", schema="catalog")
    op.drop_column("variants", "preorder", schema="catalog")
