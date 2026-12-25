"""Papers of the algorithms, and asking an admin to make them public

Revision ID: f2a6b8c0d371
Revises: e7b3a9d2c514
Create Date: 2026-12-24 23:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f2a6b8c0d371"
down_revision: Union[str, None] = "e7b3a9d2c514"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def paper_columns() -> list[sa.Column]:
    # The defaults are for the previous version of this service, which doesn't know them
    return [
        sa.Column("paper_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("paper_title", sa.String(300), nullable=False, server_default=""),
        sa.Column("paper_authors", sa.String(1000), nullable=False, server_default=""),
        sa.Column("paper_abstract", sa.Text(), nullable=False, server_default=""),
    ]


def upgrade() -> None:
    for column in paper_columns():
        op.add_column("algorithms", column)
    op.create_table(
        "publications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("uuid", sa.UUID(), nullable=False),
        sa.Column(
            "algorithm_id",
            sa.Integer(),
            sa.ForeignKey("algorithms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("decided_by", sa.BigInteger(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        *paper_columns(),
    )
    op.create_index("ix_publications_id", "publications", ["id"])
    op.create_index("ix_publications_uuid", "publications", ["uuid"], unique=True)
    op.create_index("ix_publications_algorithm_id", "publications", ["algorithm_id"])
    op.create_index(
        "uq_publications_pending",
        "publications",
        ["algorithm_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("publications")
    for column in reversed(paper_columns()):
        op.drop_column("algorithms", column.name)
