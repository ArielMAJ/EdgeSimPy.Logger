"""License of the algorithms that come from the code of others

Revision ID: c7f1a2e4b530
Revises: b4e8d1f6a315
Create Date: 2026-12-25 04:30:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7f1a2e4b530"
down_revision: Union[str, None] = "b4e8d1f6a315"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("algorithms", sa.Column("license", sa.String(40), nullable=True))
    op.add_column("algorithms", sa.Column("source_url", sa.String(300), nullable=True))


def downgrade() -> None:
    op.drop_column("algorithms", "source_url")
    op.drop_column("algorithms", "license")
