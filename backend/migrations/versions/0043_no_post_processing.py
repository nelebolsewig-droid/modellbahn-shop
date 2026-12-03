"""Drop the post-processing step of a print job: a finished print is done.

Written by hand like the migrations before.

Nobody in the workshop reported the good parts of a plate after washing and curing, so
the plates piled up in „Nachbearbeitung“ and the morning digest asked for them every
day. A plate is now done as soon as its print is over, every part counted as good.

- Plates still in ``post_processing`` become ``done`` with every part good. Their parts
  are not booked into the part store: they were taken off long ago and most of them are
  used by now, so booking them now would show stock that is not there.
- The status leaves the check constraints and the index of open plates.

Revision ID: 0043
Revises: 0042
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: str | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "manufacturing"


def _constraints(statuses: str, printed: str) -> None:
    op.create_check_constraint(
        "ck_print_jobs_status", "print_jobs", f"status IN ({statuses})", schema=_SCHEMA
    )
    op.create_check_constraint(
        "ck_print_jobs_printed_at",
        "print_jobs",
        f"{printed} OR printed_at IS NOT NULL",
        schema=_SCHEMA,
    )


def _open_index(statuses: str) -> None:
    op.create_index(
        "print_jobs_open_idx",
        "print_jobs",
        ["printer_id", "created_at"],
        schema=_SCHEMA,
        postgresql_where=sa.text(f"status IN ({statuses})"),
    )


def _drop() -> None:
    op.drop_constraint("ck_print_jobs_status", "print_jobs", schema=_SCHEMA)
    op.drop_constraint("ck_print_jobs_printed_at", "print_jobs", schema=_SCHEMA)
    op.drop_index("print_jobs_open_idx", "print_jobs", schema=_SCHEMA)


def upgrade() -> None:
    op.execute(
        """
        UPDATE manufacturing.print_job_lines AS line
           SET good = line.quantity, failed = 0
          FROM manufacturing.print_jobs AS job
         WHERE job.id = line.job_id AND job.status = 'post_processing'
        """
    )
    op.execute(
        """
        UPDATE manufacturing.print_jobs
           SET status = 'done', finished_at = printed_at, updated_at = now()
         WHERE status = 'post_processing'
        """
    )
    _drop()
    _constraints("'queued', 'printing', 'done', 'failed', 'cancelled'", "status <> 'done'")
    _open_index("'queued', 'printing'")


def downgrade() -> None:
    _drop()
    _constraints(
        "'queued', 'printing', 'post_processing', 'done', 'failed', 'cancelled'",
        "status NOT IN ('post_processing', 'done')",
    )
    _open_index("'queued', 'printing', 'post_processing'")
