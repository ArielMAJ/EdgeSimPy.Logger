from uuid import UUID, uuid4

from fastapi_async_sqlalchemy import db
from sqlalchemy import select

from src.database.models.scenario_model import ScenarioModel
from src.exceptions.http_exceptions import NotFoundException
from src.schemas.scenario_schema import ScenarioCreate, ScenarioUpdate
from src.services.quota_service import QuotaService
from src.utils.dependencies import Owner


class ScenarioService:
    @staticmethod
    async def create(owner: Owner, data: ScenarioCreate) -> ScenarioModel:
        await QuotaService.reserve_scenario(owner)
        uuid = uuid4()
        return await ScenarioModel.new(
            uuid=uuid,
            owner_id=owner.id,
            file_path=f"accounts/{owner.id}/scenarios/{uuid}.json",
            **data.model_dump(),
        )

    @staticmethod
    async def list(owner_id: int, limit: int, offset: int) -> list[ScenarioModel]:
        result = await db.session.execute(
            select(ScenarioModel)
            .filter_by(owner_id=owner_id)
            .order_by(ScenarioModel.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get(owner_id: int, uuid: UUID) -> ScenarioModel:
        scenario = await ScenarioModel.get(uuid=uuid, owner_id=owner_id)
        if scenario is None:
            raise NotFoundException(ScenarioModel)
        return scenario

    @classmethod
    async def update(
        cls, owner_id: int, uuid: UUID, data: ScenarioUpdate
    ) -> ScenarioModel:
        scenario = await cls.get(owner_id, uuid)
        await scenario.update(**data.model_dump(exclude_none=True))
        await db.session.flush()
        await db.session.refresh(scenario)
        return scenario

    @classmethod
    async def delete(cls, owner_id: int, uuid: UUID) -> None:
        await (await cls.get(owner_id, uuid)).delete()
