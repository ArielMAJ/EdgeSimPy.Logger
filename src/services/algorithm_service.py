from uuid import UUID

from fastapi_async_sqlalchemy import db
from sqlalchemy import select

from src.config.env import Config
from src.database.models.algorithm_model import AlgorithmModel, AlgorithmVersionModel
from src.exceptions.http_exceptions import (
    LimitReachedException,
    NewerVersionException,
    NotFoundException,
    StandardAlgorithmException,
    StandardVersionException,
)
from src.schemas.algorithm_schema import (
    AlgorithmCreate,
    AlgorithmUpdate,
    VersionCreate,
)
from src.services.quota_service import QuotaService
from src.services.sharing_service import SharingService
from src.utils.dependencies import Owner


class AlgorithmService:
    @classmethod
    async def create(cls, owner: Owner, data: AlgorithmCreate) -> AlgorithmModel:
        await QuotaService.reserve_algorithm(owner)
        algorithm = await AlgorithmModel.new(
            owner_id=owner.id,
            owner_name=owner.name[:255],
            is_instant=await cls._is_instant(owner, data.based_on_uuid),
            **data.model_dump(exclude={"code", "note", "based_on_uuid"}),
        )
        await AlgorithmVersionModel.new(
            algorithm_id=algorithm.id, number=1, code=data.code, note=data.note
        )
        return (await SharingService.seen_by(owner, [algorithm]))[0]

    @staticmethod
    async def _is_instant(owner: Owner, origin: UUID | None) -> bool:
        """Like the one it is a copy of, if it is still there for this person."""
        if origin is None:
            return False
        try:
            return (await SharingService.view(AlgorithmModel, owner, origin)).is_instant
        except NotFoundException:
            return False

    @classmethod
    async def update(
        cls, owner: Owner, uuid: UUID, data: AlgorithmUpdate
    ) -> AlgorithmModel:
        algorithm = await cls.own_locked(owner, uuid)
        await algorithm.update(**data.model_dump(exclude_none=True))
        return await cls._saved(owner, algorithm)

    @classmethod
    async def delete(cls, owner: Owner, uuid: UUID) -> None:
        """With its versions. Runs that used it stay, with its name."""
        algorithm = await cls.own_locked(owner, uuid)
        if algorithm.standard is not None:
            raise StandardAlgorithmException()
        await algorithm.delete()
        await SharingService.forget(uuid)

    @staticmethod
    async def versions(owner: Owner, uuid: UUID) -> list[AlgorithmVersionModel]:
        algorithm = await SharingService.view(AlgorithmModel, owner, uuid)
        result = await db.session.execute(
            select(
                AlgorithmVersionModel.number,
                AlgorithmVersionModel.note,
                AlgorithmVersionModel.created_at,
            )
            .where(AlgorithmVersionModel.algorithm_id == algorithm.id)
            .order_by(AlgorithmVersionModel.number.desc())
        )
        return list(result.all())

    @staticmethod
    async def version(
        owner: Owner, uuid: UUID, number: int
    ) -> tuple[AlgorithmModel, AlgorithmVersionModel]:
        algorithm = await SharingService.view(AlgorithmModel, owner, uuid)
        version = await AlgorithmVersionModel.get(
            algorithm_id=algorithm.id, number=number
        )
        if version is None:
            raise NotFoundException(AlgorithmVersionModel)
        return algorithm, version

    @classmethod
    async def save_version(
        cls, owner: Owner, uuid: UUID, data: VersionCreate
    ) -> AlgorithmModel:
        algorithm = await cls.own_locked(owner, uuid)
        if algorithm.standard is not None:
            raise StandardVersionException()
        if data.based_on_version != algorithm.latest_version:
            raise NewerVersionException()
        last = await AlgorithmVersionModel.get(
            algorithm_id=algorithm.id, number=algorithm.latest_version
        )
        if last.code == data.code:
            return await cls._saved(owner, algorithm)
        if last.number >= Config.MAX_ALGORITHM_VERSIONS:
            raise LimitReachedException(
                f"An algorithm can have up to {Config.MAX_ALGORITHM_VERSIONS} versions. "
                "Copy it to a new one to go on."
            )
        await AlgorithmVersionModel.new(
            algorithm_id=algorithm.id,
            number=last.number + 1,
            code=data.code,
            note=data.note,
        )
        await algorithm.update(latest_version=last.number + 1)
        return await cls._saved(owner, algorithm)

    @staticmethod
    async def own_locked(owner: Owner, uuid: UUID) -> AlgorithmModel:
        """Two saves at the same time would give the same number to two versions."""
        result = await db.session.execute(
            select(AlgorithmModel).filter_by(uuid=uuid).with_for_update()
        )
        algorithm = result.scalars().first()
        if algorithm is None or not algorithm.is_changed_by(owner):
            raise NotFoundException(AlgorithmModel)
        return algorithm

    @staticmethod
    async def _saved(owner: Owner, algorithm: AlgorithmModel) -> AlgorithmModel:
        await db.session.flush()
        await db.session.refresh(algorithm)
        return (await SharingService.seen_by(owner, [algorithm]))[0]
