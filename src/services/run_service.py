from datetime import datetime, timedelta
from uuid import UUID, uuid4

from fastapi_async_sqlalchemy import db
from sqlalchemy import delete, select, update

from src.config.env import Config
from src.database.models.run_model import RunModel
from src.exceptions.http_exceptions import (
    NotFoundException,
    RunAlreadyFinishedException,
    RunAlreadyStartedException,
    RunInProgressException,
)
from src.schemas.run_schema import RunCreate, RunUpdate
from src.services.quota_service import IN_PROGRESS, QuotaService
from src.services.scenario_service import ScenarioService
from src.utils.dependencies import Owner

FINISHED = ("succeeded", "failed")


class RunService:
    @staticmethod
    async def create(owner: Owner, data: RunCreate) -> RunModel:
        await QuotaService.reserve_run(owner)
        scenario = await ScenarioService.get(owner.id, data.scenario_uuid)
        uuid = uuid4()
        folder = f"accounts/{owner.id}/runs/{uuid}"
        return await RunModel.new(
            uuid=uuid,
            owner_id=owner.id,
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
    async def claim(cls, owner: Owner, uuid: UUID) -> RunModel:
        """Moves a run from created to queued. Only one caller can win."""
        await cls._fail_abandoned(owner.id)
        run = await cls._get_locked(owner.id, uuid)
        if run.status != "created":
            raise RunAlreadyStartedException()
        await QuotaService.reserve_start(owner, uuid)
        return await cls._save(run, status="queued")

    @classmethod
    async def update(cls, owner_id: int, uuid: UUID, data: RunUpdate) -> RunModel:
        await cls._fail_abandoned(owner_id)
        run = await cls._get_locked(owner_id, uuid)
        if run.status in FINISHED:
            raise RunAlreadyFinishedException()
        changes = data.model_dump(exclude_none=True)
        now = datetime.utcnow()
        if data.status == "running":
            changes["started_at"] = run.started_at or now
        else:
            changes["finished_at"] = now
        return await cls._save(run, **changes)

    @classmethod
    async def delete(cls, owner_id: int, uuid: UUID) -> None:
        # A deleted run would go on in the simulator without counting for the limits
        result = await db.session.execute(
            delete(RunModel).where(
                RunModel.uuid == uuid,
                RunModel.owner_id == owner_id,
                RunModel.status.not_in(IN_PROGRESS),
            )
        )
        if result.rowcount == 0:
            await cls.get(owner_id, uuid)
            raise RunInProgressException()

    @staticmethod
    async def _get_locked(owner_id: int, uuid: UUID) -> RunModel:
        """Nobody else can change it until this transaction ends."""
        result = await db.session.execute(
            select(RunModel).filter_by(uuid=uuid, owner_id=owner_id).with_for_update()
        )
        run = result.scalars().first()
        if run is None:
            raise NotFoundException(RunModel)
        return run

    @staticmethod
    async def _save(run: RunModel, **changes) -> RunModel:
        # Always a new date, as a silent run is given up on
        await run.update(**changes, updated_at=datetime.utcnow())
        await db.session.flush()
        await db.session.refresh(run)
        return run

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
