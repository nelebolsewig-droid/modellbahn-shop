"""Projects (/projekte) kept in the Stellwerk instead of in the frontend's code.

Revision ID: 0041
Revises: 0040
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0041"
down_revision: str | None = "0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("scales", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("timing", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("name <> ''", name="ck_projects_name"),
        sa.CheckConstraint(
            "stage IN ('idee', 'konstruktion', 'probedruck', 'bald')", name="ck_projects_stage"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
        schema="site",
    )


def downgrade() -> None:
    op.drop_table("projects", schema="site")
