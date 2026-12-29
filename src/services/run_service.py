from datetime import datetime, timedelta
from uuid import UUID, uuid4

from fastapi_async_sqlalchemy import db
from sqlalchemy import delete, select, true, update

from src.config.env import Config
from src.database.models.algorithm_model import AlgorithmModel, AlgorithmVersionModel
from src.database.models.run_model import RunModel
from src.database.models.scenario_model import ScenarioModel
from src.exceptions.http_exceptions import (
    NotFoundException,
    RunAlreadyFinishedException,
    RunAlreadyStartedException,
    RunInProgressException,
)
from src.schemas.run_schema import CUSTOM, RunCreate, RunUpdate
from src.schemas.sharing_schema import Scope
from src.services.algorithm_service import AlgorithmService
from src.services.quota_service import IN_PROGRESS, QuotaService
from src.services.sharing_service import SharingService
from src.utils.dependencies import Owner

FINISHED = ("succeeded", "failed")


class RunService:
    @classmethod
    async def create(cls, owner: Owner, data: RunCreate) -> RunModel:
        await QuotaService.reserve_run(owner)
        scenario = await SharingService.view(ScenarioModel, owner, data.scenario_uuid)
        uuid = uuid4()
        run = await RunModel.new(
            uuid=uuid,
            owner_id=owner.id,
            owner_name=owner.name[:255],
            scenario_name=scenario.name,
            trace_path=f"runs/{uuid}/trace.json.gz",
            metrics_path=f"runs/{uuid}/metrics.json.gz",
            **{**data.model_dump(), **await cls._algorithm_of(owner, data)},
        )
        return (await SharingService.seen_by(owner, [run]))[0]

    @staticmethod
    async def _algorithm_of(owner: Owner, data: RunCreate) -> dict:
        """What the run says about its algorithm, whatever happens to it later."""
        if data.algorithm_uuid is None:
            return {"algorithm_version": data.algorithm_version or 1}
        algorithm = await SharingService.view(
            AlgorithmModel, owner, data.algorithm_uuid
        )
        number = data.algorithm_version or algorithm.latest_version
        await AlgorithmService.version(owner, algorithm.uuid, number)
        return {
            "algorithm": CUSTOM,
            "algorithm_version": number,
            "algorithm_name": algorithm.name,
        }

    @classmethod
    async def algorithm(
        cls, owner: Owner, uuid: UUID
    ) -> tuple[AlgorithmModel, AlgorithmVersionModel]:
        """The code of a run, if its owner can still see it."""
        run = await RunModel.get(uuid=uuid, owner_id=owner.id)
        if run is None:
            raise NotFoundException(AlgorithmModel)
        algorithm_uuid = run.algorithm_uuid
        if algorithm_uuid is None:
            standard = await AlgorithmModel.get(standard=run.algorithm)
            if standard is None:
                raise NotFoundException(AlgorithmModel)
            algorithm_uuid = standard.uuid
        return await AlgorithmService.version(
            owner, algorithm_uuid, run.algorithm_version
        )

    @classmethod
    async def list(
        cls,
        owner: Owner,
        scope: Scope,
        search: str,
        limit: int,
        offset: int,
        **filters: UUID | None,
    ) -> list[RunModel]:
        await cls._fail_abandoned(owner.id if scope is Scope.MINE else None)
        return await SharingService.find(
            RunModel,
            owner,
            scope,
            search,
            (RunModel.scenario_name, RunModel.algorithm_name, RunModel.algorithm),
            limit,
            offset,
            **{key: value for key, value in filters.items() if value},
        )

    @classmethod
    async def get(cls, owner: Owner, uuid: UUID) -> RunModel:
        """For anyone who can see it."""
        await cls._fail_abandoned(None)
        return await SharingService.view(RunModel, owner, uuid)

    @classmethod
    async def claim(cls, owner: Owner, uuid: UUID) -> RunModel:
        """Moves a run from created to queued. Only one caller can win."""
        await cls._fail_abandoned(owner.id)
        run = await cls._get_locked(owner.id, uuid)
        if run.status != "created":
            raise RunAlreadyStartedException()
        await QuotaService.reserve_start(owner, uuid)
        return await cls._save(owner, run, status="queued")

    @classmethod
    async def update(cls, owner: Owner, uuid: UUID, data: RunUpdate) -> RunModel:
        await cls._fail_abandoned(owner.id)
        run = await cls._get_locked(owner.id, uuid)
        if run.status in FINISHED:
            raise RunAlreadyFinishedException()
        changes = data.model_dump(exclude_none=True)
        now = datetime.utcnow()
        if data.status == "running":
            changes["started_at"] = run.started_at or now
        else:
            changes["finished_at"] = now
        return await cls._save(owner, run, **changes)

    @classmethod
    async def delete(cls, owner: Owner, uuid: UUID) -> None:
        # A deleted run would go on in the simulator without counting for the limits
        result = await db.session.execute(
            delete(RunModel).where(
                RunModel.uuid == uuid,
                RunModel.owner_id == owner.id,
                RunModel.status.not_in(IN_PROGRESS),
            )
        )
        if result.rowcount == 0:
            await cls._get_locked(owner.id, uuid)
            raise RunInProgressException()
        await SharingService.forget(uuid)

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
    async def _save(owner: Owner, run: RunModel, **changes) -> RunModel:
        # Always a new date, as a silent run is given up on
        await run.update(**changes, updated_at=datetime.utcnow())
        await db.session.flush()
        await db.session.refresh(run)
        return (await SharingService.seen_by(owner, [run]))[0]

    @staticmethod
    async def _fail_abandoned(owner_id: int | None) -> None:
        """A killed simulator can't report back, so silence is read as a failure."""
        now = datetime.utcnow()
        await db.session.execute(
            update(RunModel)
            .where(
                RunModel.owner_id == owner_id if owner_id is not None else true(),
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
