"""Thea is version 1. It got the number 2 when it moved to its own repository, and there
was no other version of that code

Revision ID: d9e4b7a1c652
Revises: c7f1a2e4b530
Create Date: 2026-12-25 16:00:00

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d9e4b7a1c652"
down_revision: Union[str, None] = "c7f1a2e4b530"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def renumber(before: int, after: int) -> None:
    """Only while it is the only version there is."""
    op.execute(
        f"""
        WITH thea AS (
            UPDATE algorithms
            SET latest_version = {after}, standard_version = {after}
            WHERE standard = 'thea'
                AND latest_version = {before}
                AND standard_version = {before}
                AND (
                    SELECT count(*) FROM algorithm_versions
                    WHERE algorithm_id = algorithms.id
                ) = 1
            RETURNING id, uuid, name
        ), versions AS (
            UPDATE algorithm_versions
            SET number = {after}
            FROM thea
            WHERE algorithm_id = thea.id AND number = {before}
        ), used AS (
            UPDATE runs
            SET algorithm_version = {after}
            FROM thea
            WHERE algorithm_uuid = thea.uuid AND algorithm_version = {before}
        )
        UPDATE algorithms
        SET based_on = thea.name || ' v{after}'
        FROM thea
        WHERE based_on = thea.name || ' v{before}'
        """
    )


def upgrade() -> None:
    renumber(2, 1)


def downgrade() -> None:
    renumber(1, 2)
