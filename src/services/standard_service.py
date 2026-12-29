from fastapi_async_sqlalchemy import db
from sqlalchemy import func, select

from src.database.models.algorithm_model import AlgorithmModel, AlgorithmVersionModel
from src.database.models.share_model import NOBODY, PUBLIC
from src.schemas.algorithm_schema import StandardAlgorithm

ONE_AT_A_TIME = 651
"""Of the lock, as many instances can bring the same news together"""
ABOUT_THE_CODE = {"license", "source_url", "is_instant"}
"""What only the repository of the code knows, so an admin never writes it"""


class StandardService:
    """
    The algorithms that come with the system. Orch brings their code, and here they are
    like the ones of people: with a link, a paper and versions. Admins change what is said
    about them, but new versions only come from where their code is.
    """

    @classmethod
    async def keep(cls, algorithms: list[StandardAlgorithm]) -> None:
        """Adds what is new. What an admin wrote is never replaced."""
        await db.session.execute(select(func.pg_advisory_xact_lock(ONE_AT_A_TIME)))
        for algorithm in algorithms:
            known = await AlgorithmModel.get(standard=algorithm.id)
            if known is None:
                await cls._add(algorithm)
                continue
            # Also without another version. An older Orch doesn't send all of them, and
            # what it doesn't know stays as it is
            sent = algorithm.model_dump(
                include=ABOUT_THE_CODE & algorithm.model_fields_set
            )
            news = {
                name: value
                for name, value in sent.items()
                if getattr(known, name) != value
            }
            if news:
                await known.update(**news)
            if algorithm.version > known.latest_version == known.standard_version:
                last = await AlgorithmVersionModel.get(
                    algorithm_id=known.id, number=known.latest_version
                )
                # With another number, but nothing to see in it
                if last.code == algorithm.code:
                    continue
                await cls._add_version(known, algorithm)
                await known.update(
                    latest_version=algorithm.version,
                    standard_version=algorithm.version,
                )

    @classmethod
    async def _add(cls, algorithm: StandardAlgorithm) -> None:
        paper = algorithm.paper.model_dump() if algorithm.paper else {}
        added = await AlgorithmModel.new(
            owner_id=NOBODY,
            name=algorithm.name,
            description=algorithm.description,
            visibility=PUBLIC,
            standard=algorithm.id,
            standard_version=algorithm.version,
            latest_version=algorithm.version,
            license=algorithm.license,
            source_url=algorithm.source_url,
            is_instant=algorithm.is_instant,
            **{f"paper_{name}": value for name, value in paper.items()},
        )
        await cls._add_version(added, algorithm)

    @staticmethod
    async def _add_version(known: AlgorithmModel, algorithm: StandardAlgorithm) -> None:
        await AlgorithmVersionModel.new(
            algorithm_id=known.id, number=algorithm.version, code=algorithm.code
        )
