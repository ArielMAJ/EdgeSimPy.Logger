"""Metadata of scenarios and runs

Revision ID: 5c1e0a7d9b42
Revises: 0d64bcb24b19
Create Date: 2026-12-21 22:30:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5c1e0a7d9b42"
down_revision: Union[str, None] = "0d64bcb24b19"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _base_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    ]


def upgrade() -> None:
    op.create_table(
        "scenarios",
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("counts", sa.JSON(), nullable=False),
        *_base_columns(),
    )
    op.create_index("ix_scenarios_id", "scenarios", ["id"])
    op.create_index("ix_scenarios_uuid", "scenarios", ["uuid"], unique=True)
    op.create_index("ix_scenarios_owner_id", "scenarios", ["owner_id"])

    op.create_table(
        "runs",
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("scenario_uuid", sa.UUID(), nullable=False),
        sa.Column("scenario_name", sa.String(length=120), nullable=False),
        sa.Column("algorithm", sa.String(length=50), nullable=False),
        sa.Column("max_steps", sa.Integer(), nullable=False),
        sa.Column("seed", sa.BigInteger(), nullable=False),
        sa.Column("stop_when_placed", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("trace_path", sa.String(length=512), nullable=False),
        sa.Column("metrics_path", sa.String(length=512), nullable=False),
        sa.Column("trace_bytes", sa.BigInteger(), nullable=True),
        sa.Column("metrics_bytes", sa.BigInteger(), nullable=True),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        *_base_columns(),
    )
    op.create_index("ix_runs_id", "runs", ["id"])
    op.create_index("ix_runs_uuid", "runs", ["uuid"], unique=True)
    op.create_index("ix_runs_owner_id", "runs", ["owner_id"])
    op.create_index("ix_runs_scenario_uuid", "runs", ["scenario_uuid"])


def downgrade() -> None:
    op.drop_table("runs")
    op.drop_table("scenarios")
