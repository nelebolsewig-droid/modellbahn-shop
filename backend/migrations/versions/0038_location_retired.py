"""Locations can be given up (aufgelöst): ``retired_at`` instead of deleting them.

A place that held goods once stays for the history of the units and parts, but leaves the
tree; its code and path become free for a new place. So code and path are unique only
among the places in use. Written by hand like the migrations before.

Revision ID: 0038
Revises: 0037
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0038"
down_revision: str | None = "0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "locations",
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        schema="inventory",
    )
    op.drop_constraint("uq_locations_code", "locations", schema="inventory", type_="unique")
    op.drop_constraint("uq_locations_path", "locations", schema="inventory", type_="unique")
    for column in ("code", "path"):
        op.create_index(
            f"locations_{column}_key",
            "locations",
            [column],
            unique=True,
            schema="inventory",
            postgresql_where=sa.text("retired_at IS NULL"),
        )


def downgrade() -> None:
    # Fails while a retired place shares its code with one in use; that is wanted.
    for column in ("code", "path"):
        op.drop_index(f"locations_{column}_key", "locations", schema="inventory")
    op.create_unique_constraint("uq_locations_path", "locations", ["path"], schema="inventory")
    op.create_unique_constraint("uq_locations_code", "locations", ["code"], schema="inventory")
    op.drop_column("locations", "retired_at", schema="inventory")
