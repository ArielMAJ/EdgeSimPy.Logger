"""Algorithms of people, their versions, and what is shared with whom

Revision ID: e7b3a9d2c514
Revises: c41d7e90b2f6
Create Date: 2026-12-24 13:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7b3a9d2c514"
down_revision: Union[str, None] = "c41d7e90b2f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SHAREABLE = ("scenarios", "runs")


def base_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "algorithms",
        *base_columns(),
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("owner_name", sa.String(255), nullable=False),
        sa.Column("visibility", sa.String(20), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("latest_version", sa.Integer(), nullable=False),
        sa.Column("based_on", sa.String(200), nullable=True),
    )
    op.create_index("ix_algorithms_id", "algorithms", ["id"])
    op.create_index("ix_algorithms_uuid", "algorithms", ["uuid"], unique=True)
    op.create_index("ix_algorithms_owner_id", "algorithms", ["owner_id"])
    op.create_index("ix_algorithms_visibility", "algorithms", ["visibility"])

    op.create_table(
        "algorithm_versions",
        *base_columns(),
        sa.Column(
            "algorithm_id",
            sa.Integer(),
            sa.ForeignKey("algorithms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(200), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.UniqueConstraint("algorithm_id", "number"),
    )
    op.create_index("ix_algorithm_versions_id", "algorithm_versions", ["id"])
    op.create_index(
        "ix_algorithm_versions_algorithm_id", "algorithm_versions", ["algorithm_id"]
    )

    op.create_table(
        "shares",
        *base_columns(),
        sa.Column("resource_uuid", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.UniqueConstraint("resource_uuid", "email"),
    )
    op.create_index("ix_shares_id", "shares", ["id"])
    op.create_index("ix_shares_email", "shares", ["email"])

    for table in SHAREABLE:
        for column, size, value in (
            ("visibility", 20, "private"),
            ("owner_name", 255, ""),
        ):
            op.add_column(
                table,
                sa.Column(
                    column, sa.String(size), nullable=False, server_default=value
                ),
            )
        op.create_index(f"ix_{table}_visibility", table, ["visibility"])
        op.execute(
            f"UPDATE {table} SET owner_name = accounts.name FROM accounts "
            f"WHERE accounts.owner_id = {table}.owner_id"
        )

    op.add_column(
        "runs",
        sa.Column(
            "algorithm_version", sa.Integer(), nullable=False, server_default="1"
        ),
    )
    op.add_column("runs", sa.Column("algorithm_uuid", sa.UUID(), nullable=True))
    op.add_column("runs", sa.Column("algorithm_name", sa.String(120), nullable=True))
    op.create_index("ix_runs_algorithm_uuid", "runs", ["algorithm_uuid"])
    op.execute("UPDATE runs SET algorithm = 'ignis' WHERE algorithm = 'smms'")
    # The defaults of these columns stay in the database until the previous version of
    # this service, which doesn't know them, stops answering


def downgrade() -> None:
    op.execute("DELETE FROM runs WHERE algorithm = 'custom'")
    op.execute("UPDATE runs SET algorithm = 'smms' WHERE algorithm = 'ignis'")
    op.drop_index("ix_runs_algorithm_uuid", "runs")
    for column in ("algorithm_name", "algorithm_uuid", "algorithm_version"):
        op.drop_column("runs", column)
    for table in SHAREABLE:
        op.drop_index(f"ix_{table}_visibility", table)
        op.drop_column(table, "owner_name")
        op.drop_column(table, "visibility")
    op.drop_table("shares")
    op.drop_table("algorithm_versions")
    op.drop_table("algorithms")
