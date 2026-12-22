"""Limits that admins can change, for everyone and for one person

Revision ID: a3c97e10d5b8
Revises: 8d2f4b61c7e0
Create Date: 2026-12-21 23:50:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3c97e10d5b8"
down_revision: Union[str, None] = "8d2f4b61c7e0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "limits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("changed_by", sa.BigInteger(), nullable=False),
        sa.Column("max_accounts", sa.Integer(), nullable=False),
        sa.Column("max_scenarios", sa.Integer(), nullable=False),
        sa.Column("max_saved_runs", sa.Integer(), nullable=False),
        sa.Column("max_runs_per_day", sa.Integer(), nullable=False),
        sa.Column("max_runs_at_once", sa.Integer(), nullable=False),
        sa.Column("max_runs_per_day_overall", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_limits_id", "limits", ["id"])
    op.create_table(
        "grants",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("max_scenarios", sa.Integer(), nullable=True),
        sa.Column("max_saved_runs", sa.Integer(), nullable=True),
        sa.Column("max_runs_per_day", sa.Integer(), nullable=True),
        sa.Column("max_runs_at_once", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grants_id", "grants", ["id"])
    op.create_index("ix_grants_email", "grants", ["email"], unique=True)


def downgrade() -> None:
    op.drop_table("grants")
    op.drop_table("limits")
