"""Accounts with a place in the system, and started runs, to limit both

Revision ID: 8d2f4b61c7e0
Revises: 5c1e0a7d9b42
Create Date: 2026-12-21 23:20:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8d2f4b61c7e0"
down_revision: Union[str, None] = "5c1e0a7d9b42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_accounts_id", "accounts", ["id"])
    op.create_index("ix_accounts_owner_id", "accounts", ["owner_id"], unique=True)
    op.create_table(
        "run_starts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("run_uuid", sa.UUID(), nullable=False),
        sa.Column("limited", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_run_starts_id", "run_starts", ["id"])
    op.create_index("ix_run_starts_created_at", "run_starts", ["created_at"])
    op.create_index(
        "ix_run_starts_owner_id_created_at", "run_starts", ["owner_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("run_starts")
    op.drop_table("accounts")
