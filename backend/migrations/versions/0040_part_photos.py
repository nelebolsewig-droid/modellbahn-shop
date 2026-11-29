"""A photo per part, rendered from its STL in the Stellwerk: the shop shows a kit's parts.

Written by hand like the migrations before.

Revision ID: 0040
Revises: 0039
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0040"
down_revision: str | None = "0039"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("parts", sa.Column("photo_asset_id", sa.Uuid()), schema="manufacturing")
    op.create_foreign_key(
        "fk_parts_photo_asset_id_assets",
        "parts",
        "assets",
        ["photo_asset_id"],
        ["id"],
        source_schema="manufacturing",
        referent_schema="media",
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_parts_photo_asset_id_assets", "parts", schema="manufacturing", type_="foreignkey"
    )
    op.drop_column("parts", "photo_asset_id", schema="manufacturing")
