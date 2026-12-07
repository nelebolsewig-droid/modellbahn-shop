"""Staff role partner: keeps their own drafts, never publishes.

Revision ID: 0045
Revises: 0044
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0045"
down_revision: str | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_accounts_role", "accounts", schema="identity", type_="check")
    op.create_check_constraint(
        "ck_accounts_role",
        "accounts",
        "role IN ('owner', 'staff', 'packer', 'partner')",
        schema="identity",
    )


def downgrade() -> None:
    op.execute("UPDATE identity.accounts SET role = 'staff' WHERE role = 'partner'")
    op.drop_constraint("ck_accounts_role", "accounts", schema="identity", type_="check")
    op.create_check_constraint(
        "ck_accounts_role", "accounts", "role IN ('owner', 'staff', 'packer')", schema="identity"
    )
