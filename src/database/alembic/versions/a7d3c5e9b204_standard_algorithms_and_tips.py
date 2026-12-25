"""Algorithms that come with the system, and the tips that each person closed

Revision ID: a7d3c5e9b204
Revises: f2a6b8c0d371
Create Date: 2026-12-25 03:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7d3c5e9b204"
down_revision: Union[str, None] = "f2a6b8c0d371"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("algorithms", sa.Column("standard", sa.String(40), nullable=True))
    op.add_column("algorithms", sa.Column("standard_version", sa.Integer()))
    op.create_unique_constraint("uq_algorithms_standard", "algorithms", ["standard"])
    op.create_table(
        "closed_tips",
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("tip", sa.String(60), nullable=False),
        sa.PrimaryKeyConstraint("owner_id", "tip"),
    )


def downgrade() -> None:
    op.drop_table("closed_tips")
    op.execute("DELETE FROM algorithms WHERE standard IS NOT NULL")
    op.drop_constraint("uq_algorithms_standard", "algorithms")
    op.drop_column("algorithms", "standard_version")
    op.drop_column("algorithms", "standard")
