"""Which algorithms are instant, which was only in their names

Revision ID: e5a8c3d17f20
Revises: d9e4b7a1c652
Create Date: 2026-12-29 02:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e5a8c3d17f20"
down_revision: Union[str, None] = "d9e4b7a1c652"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "algorithms",
        sa.Column(
            "is_instant", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.execute(
        """
        UPDATE algorithms
        SET is_instant = true
        WHERE standard IN (
            'ignis_instant', 'thea_instant', 'argos_instant', 'faticanti_instant'
        )
        """
    )
    # A copy says it as "Copy of Thea (instant)", or as "Thea (instant) v1". An admin may
    # have given another name to the one that it came from
    op.execute(
        """
        UPDATE algorithms
        SET is_instant = true
        WHERE standard IS NULL
            AND (
                strpos(lower(name), '(instant)') > 0
                OR strpos(lower(coalesce(based_on, '')), '(instant)') > 0
                OR EXISTS (
                    SELECT 1 FROM algorithms AS origin
                    WHERE origin.standard IS NOT NULL
                        AND origin.is_instant
                        AND (
                            algorithms.based_on = origin.name
                            OR starts_with(algorithms.based_on, origin.name || ' v')
                        )
                )
            )
        """
    )


def downgrade() -> None:
    op.drop_column("algorithms", "is_instant")
