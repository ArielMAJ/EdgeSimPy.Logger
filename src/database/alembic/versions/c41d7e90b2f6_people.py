"""Name and email of each account. Credits replace the runs per day of each one

Revision ID: c41d7e90b2f6
Revises: a3c97e10d5b8
Create Date: 2026-12-22 09:30:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c41d7e90b2f6"
down_revision: Union[str, None] = "a3c97e10d5b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for column in ("name", "email"):
        op.add_column(
            "accounts",
            sa.Column(column, sa.String(255), nullable=False, server_default=""),
        )
        op.alter_column("accounts", column, server_default=None)
    op.drop_column("limits", "max_runs_per_day")
    op.drop_column("grants", "max_runs_per_day")


def downgrade() -> None:
    op.add_column("grants", sa.Column("max_runs_per_day", sa.Integer(), nullable=True))
    op.add_column(
        "limits",
        sa.Column("max_runs_per_day", sa.Integer(), nullable=False, server_default="30"),
    )
    op.alter_column("limits", "max_runs_per_day", server_default=None)
    op.drop_column("accounts", "email")
    op.drop_column("accounts", "name")
