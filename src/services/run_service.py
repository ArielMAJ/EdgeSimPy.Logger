from datetime import datetime, timedelta
from uuid import UUID, uuid4

from fastapi_async_sqlalchemy import db
from sqlalchemy import select, update

from src.config.env import Config
from src.database.models.run_model import RunModel
from src.exceptions.http_exceptions import (
    NotFoundException,
    RunAlreadyFinishedException,
    RunAlreadyStartedException,
)
from src.schemas.run_schema import RunCreate, RunUpdate
from src.services.scenario_service import ScenarioService

IN_PROGRESS = ("queued", "running")
FINISHED = ("succeeded", "failed")


class RunService:
    @staticmethod
    async def create(owner_id: int, data: RunCreate) -> RunModel:
        scenario = await ScenarioService.get(owner_id, data.scenario_uuid)
        uuid = uuid4()
        folder = f"accounts/{owner_id}/runs/{uuid}"
        return await RunModel.new(
            uuid=uuid,
            owner_id=owner_id,
            scenario_name=scenario.name,
            trace_path=f"{folder}/trace.json.gz",
            metrics_path=f"{folder}/metrics.json.gz",
            **data.model_dump(),
        )

    @classmethod
    async def list(
        cls, owner_id: int, limit: int, offset: int, scenario_uuid: UUID | None
    ) -> list[RunModel]:
        await cls._fail_abandoned(owner_id)
        query = select(RunModel).filter_by(owner_id=owner_id)
        if scenario_uuid:
            query = query.filter_by(scenario_uuid=scenario_uuid)
        result = await db.session.execute(
            query.order_by(RunModel.id.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    @classmethod
    async def get(cls, owner_id: int, uuid: UUID) -> RunModel:
        await cls._fail_abandoned(owner_id)
        run = await RunModel.get(uuid=uuid, owner_id=owner_id)
        if run is None:
            raise NotFoundException(RunModel)
        return run

    @classmethod
    async def claim(cls, owner_id: int, uuid: UUID) -> RunModel:
        """Moves a run from created to queued. Only one caller can win."""
        result = await db.session.execute(
            update(RunModel)
            .where(
                RunModel.uuid == uuid,
                RunModel.owner_id == owner_id,
                RunModel.status == "created",
            )
            .values(status="queued", updated_at=datetime.utcnow())
        )
        run = await cls.get(owner_id, uuid)
        if result.rowcount == 0:
            raise RunAlreadyStartedException()
        return run

    @classmethod
    async def update(cls, owner_id: int, uuid: UUID, data: RunUpdate) -> RunModel:
        run = await cls.get(owner_id, uuid)
        if run.status in FINISHED:
            raise RunAlreadyFinishedException()
        changes = data.model_dump(exclude_none=True)
        now = datetime.utcnow()
        if data.status == "running":
            changes["started_at"] = now
        else:
            changes["finished_at"] = now
        await run.update(**changes)
        await db.session.flush()
        await db.session.refresh(run)
        return run

    @classmethod
    async def delete(cls, owner_id: int, uuid: UUID) -> None:
        await (await cls.get(owner_id, uuid)).delete()

    @staticmethod
    async def _fail_abandoned(owner_id: int) -> None:
        """A killed simulator can't report back, so silence is read as a failure."""
        now = datetime.utcnow()
        await db.session.execute(
            update(RunModel)
            .where(
                RunModel.owner_id == owner_id,
                RunModel.status.in_(IN_PROGRESS),
                RunModel.updated_at
                < now - timedelta(seconds=Config.RUN_TIMEOUT_SECONDS),
            )
            .values(
                status="failed",
                error="The simulator stopped responding before finishing.",
                finished_at=now,
                updated_at=now,
            )
        )
