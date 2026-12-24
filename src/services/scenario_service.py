from uuid import UUID, uuid4

from fastapi_async_sqlalchemy import db

from src.database.models.scenario_model import ScenarioModel
from src.exceptions.http_exceptions import NotFoundException
from src.schemas.scenario_schema import ScenarioCreate, ScenarioUpdate
from src.services.quota_service import QuotaService
from src.services.sharing_service import SharingService
from src.utils.dependencies import Owner


class ScenarioService:
    @staticmethod
    async def create(owner: Owner, data: ScenarioCreate) -> ScenarioModel:
        await QuotaService.reserve_scenario(owner)
        uuid = uuid4()
        scenario = await ScenarioModel.new(
            uuid=uuid,
            owner_id=owner.id,
            owner_name=owner.name[:255],
            # Whoever opens the file sees this address, so it says nothing about who
            file_path=f"scenarios/{uuid}.json",
            **data.model_dump(),
        )
        return (await SharingService.seen_by(owner, [scenario]))[0]

    @staticmethod
    async def _own(owner: Owner, uuid: UUID) -> ScenarioModel:
        scenario = await ScenarioModel.get(uuid=uuid, owner_id=owner.id)
        if scenario is None:
            raise NotFoundException(ScenarioModel)
        return scenario

    @classmethod
    async def update(
        cls, owner: Owner, uuid: UUID, data: ScenarioUpdate
    ) -> ScenarioModel:
        scenario = await cls._own(owner, uuid)
        await scenario.update(**data.model_dump(exclude_none=True))
        await db.session.flush()
        await db.session.refresh(scenario)
        return (await SharingService.seen_by(owner, [scenario]))[0]

    @classmethod
    async def delete(cls, owner: Owner, uuid: UUID) -> None:
        await (await cls._own(owner, uuid)).delete()
        await SharingService.forget(uuid)
