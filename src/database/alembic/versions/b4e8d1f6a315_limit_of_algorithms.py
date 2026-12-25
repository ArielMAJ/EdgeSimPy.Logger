"""Limit of algorithms that admins can change, for everyone and for one person

Revision ID: b4e8d1f6a315
Revises: a7d3c5e9b204
Create Date: 2026-12-25 04:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4e8d1f6a315"
down_revision: Union[str, None] = "a7d3c5e9b204"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("limits", sa.Column("max_algorithms", sa.Integer(), nullable=True))
    op.add_column("grants", sa.Column("max_algorithms", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("grants", "max_algorithms")
    op.drop_column("limits", "max_algorithms")
