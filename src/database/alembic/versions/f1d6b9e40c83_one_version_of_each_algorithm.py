"""The algorithms that come with the system have only one version, with the last code

It deletes their earlier versions, and the simulations that were made with them. Nothing
can bring them back, so the downgrade changes nothing. That code is still in the history of
https://github.com/ArielMAJ/EdgeSimPy.Algorithms.GPL, and of EdgeSimPy.API for the
instant Ignis. The files of the simulations stay in the storage.

Revision ID: f1d6b9e40c83
Revises: e5a8c3d17f20
Create Date: 2026-12-29 02:10:00

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f1d6b9e40c83"
down_revision: Union[str, None] = "e5a8c3d17f20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # A run that is created meanwhile would point to a version that is gone
    op.execute(
        "LOCK TABLE algorithms, algorithm_versions, runs IN SHARE ROW EXCLUSIVE MODE"
    )
    # Without a version of an admin, and with something to change
    op.execute(
        """
        CREATE TEMPORARY TABLE renumbered ON COMMIT DROP AS
        SELECT id, uuid, name, standard, latest_version AS last
        FROM algorithms
        WHERE standard IN (
                'thea', 'argos', 'faticanti',
                'ignis_instant', 'thea_instant', 'argos_instant', 'faticanti_instant'
            )
            AND latest_version = standard_version
            AND latest_version > 1
            AND EXISTS (
                SELECT 1 FROM algorithm_versions
                WHERE algorithm_id = algorithms.id AND number = latest_version
            )
        """
    )

    # The simulations of the earlier versions, and with whom they were shared. The lines
    # of run_starts stay, as when a person deletes a run: they count the runs of a day
    op.execute(
        """
        DELETE FROM shares
        USING runs, renumbered
        WHERE shares.resource_uuid = runs.uuid
            AND runs.algorithm_uuid = renumbered.uuid
            AND runs.algorithm_version < renumbered.last
        """
    )
    op.execute(
        """
        DELETE FROM runs
        USING renumbered
        WHERE runs.algorithm_uuid = renumbered.uuid
            AND runs.algorithm_version < renumbered.last
        """
    )
    op.execute(
        """
        UPDATE runs
        SET algorithm_version = 1
        FROM renumbered
        WHERE runs.algorithm_uuid = renumbered.uuid
            AND runs.algorithm_version = renumbered.last
        """
    )

    # Copies of the last version are of version 1 now. The others keep their code, and
    # only say the name. It is the one of now, or the one before an admin changed it
    op.execute(
        """
        UPDATE algorithms
        SET based_on = origin.name || CASE WHEN number = last THEN ' v1' ELSE '' END
        FROM (
            SELECT name, last FROM renumbered
            UNION
            SELECT
                initcap(split_part(standard, '_', 1))
                    || CASE WHEN standard LIKE '%instant' THEN ' (instant)' ELSE '' END,
                last
            FROM renumbered
        ) AS origin, generate_series(1, origin.last) AS number
        WHERE algorithms.standard IS NULL
            AND algorithms.based_on = origin.name || ' v' || number
        """
    )

    # First the earlier ones, as two can't have the same number
    op.execute(
        """
        DELETE FROM algorithm_versions
        USING renumbered
        WHERE algorithm_id = renumbered.id AND number < renumbered.last
        """
    )
    op.execute(
        """
        UPDATE algorithm_versions
        SET number = 1
        FROM renumbered
        WHERE algorithm_id = renumbered.id AND number = renumbered.last
        """
    )
    op.execute(
        """
        UPDATE publications
        SET version = 1
        FROM renumbered
        WHERE algorithm_id = renumbered.id
        """
    )
    op.execute(
        """
        UPDATE algorithms
        SET latest_version = 1, standard_version = 1
        FROM renumbered
        WHERE algorithms.id = renumbered.id
        """
    )
    op.execute("DROP TABLE renumbered")


def downgrade() -> None:
    """What was deleted is gone, and version 1 works with the code before this too."""
