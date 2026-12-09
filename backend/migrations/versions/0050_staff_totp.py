"""Second login factor for staff accounts (ADR 0059): authenticator-app secret.

Revision ID: 0050
Revises: 0049
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0050"
down_revision: str | None = "0049"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("totp_secret", sa.Text(), nullable=True), schema="identity")
    op.add_column(
        "accounts", sa.Column("totp_last_step", sa.BigInteger(), nullable=True), schema="identity"
    )
    op.create_check_constraint(
        "ck_accounts_totp_only_for_staff",
        "accounts",
        "totp_secret IS NULL OR kind = 'staff'",
        schema="identity",
    )


def downgrade() -> None:
    op.drop_constraint("ck_accounts_totp_only_for_staff", "accounts", schema="identity")
    op.drop_column("accounts", "totp_last_step", schema="identity")
    op.drop_column("accounts", "totp_secret", schema="identity")
