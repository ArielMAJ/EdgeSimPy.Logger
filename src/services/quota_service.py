from datetime import datetime, timedelta
from uuid import UUID

from fastapi_async_sqlalchemy import db
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from src.database.models.account_model import AccountModel
from src.database.models.algorithm_model import AlgorithmModel
from src.database.models.run_model import RunModel
from src.database.models.run_start_model import RunStartModel
from src.database.models.scenario_model import ScenarioModel
from src.exceptions.http_exceptions import (
    AccountsFullException,
    LimitReachedException,
    TooBusyException,
)
from src.schemas.usage_schema import Usage, UsageOut
from src.services.limits_service import LimitsService
from src.utils.dependencies import Owner

IN_PROGRESS = ("queued", "running")
DAY = timedelta(days=1)


class QuotaService:
    """
    Decides if an account can have one more of something.

    Requests of the same account are decided one at a time: each one holds a lock until
    its line is saved, so it is already counted when the next one is decided. Without
    it, a thousand requests at once would all count the same number and all pass.
    """

    @classmethod
    async def enter(cls, owner: Owner) -> None:
        """Gives the account a place in the system, unless it has one."""
        if account := await AccountModel.get(owner_id=owner.id):
            await cls._remember_person(account, owner)
            return
        if owner.unlimited:
            return
        await cls._lock("new accounts")
        # It may have got its place while this request waited
        if await AccountModel.get(owner_id=owner.id):
            return
        if await cls.is_full(owner):
            raise AccountsFullException()
        await AccountModel.new(
            owner_id=owner.id, name=owner.name[:255], email=owner.email[:255]
        )

    @staticmethod
    async def _remember_person(account: AccountModel, owner: Owner) -> None:
        changes = {
            key: value[:255]
            for key, value in (("name", owner.name), ("email", owner.email))
            if value and value[:255] != getattr(account, key)
        }
        if changes:
            await account.update(**changes)

    @staticmethod
    async def is_full(owner: Owner) -> bool:
        """Whether there is no room for this person."""
        if await LimitsService.grant_of(owner):
            return False
        limits = await LimitsService.current()
        return await _count(AccountModel) >= limits.max_accounts

    @staticmethod
    async def accounts() -> int:
        return await _count(AccountModel)

    @classmethod
    async def reserve_scenario(cls, owner: Owner) -> None:
        """Call in the same transaction that saves the scenario."""
        if owner.unlimited:
            return
        await cls._lock(f"account:{owner.id}")
        limits = await LimitsService.of(owner)
        if await cls._scenarios(owner.id) >= limits.max_scenarios:
            raise LimitReachedException(
                f"You can save up to {limits.max_scenarios} scenarios. "
                "Delete one to make room."
            )

    @classmethod
    async def reserve_algorithm(cls, owner: Owner) -> None:
        """Call in the same transaction that saves the algorithm."""
        if owner.unlimited:
            return
        await cls._lock(f"account:{owner.id}")
        limits = await LimitsService.of(owner)
        if await cls._algorithms(owner.id) >= limits.max_algorithms:
            raise LimitReachedException(
                f"You can save up to {limits.max_algorithms} algorithms. "
                "Delete one to make room."
            )

    @classmethod
    async def reserve_run(cls, owner: Owner) -> None:
        """Call in the same transaction that saves the run."""
        if owner.unlimited:
            return
        await cls._lock(f"account:{owner.id}")
        limits = await LimitsService.of(owner)
        if await cls._saved_runs(owner.id) >= limits.max_saved_runs:
            raise LimitReachedException(
                f"You can keep up to {limits.max_saved_runs} simulations. "
                "Delete one to make room."
            )

    @classmethod
    async def reserve_start(cls, owner: Owner, run_uuid: UUID) -> None:
        """Call in the same transaction that marks the run as started."""
        if not owner.unlimited:
            await cls._lock(f"account:{owner.id}")
            limits = await LimitsService.of(owner)
            if await cls._running(owner.id) >= limits.max_runs_at_once:
                raise LimitReachedException(
                    f"You can have {limits.max_runs_at_once} simulations going at "
                    "the same time. Wait for one to finish."
                )
            # Always after the lock of the account, so two requests can't wait for
            # each other
            await cls._lock("all accounts")
            if await cls.started_today() >= limits.max_runs_per_day_overall:
                raise LimitReachedException(
                    "The simulator reached its limit for today. Try again tomorrow."
                )
        await RunStartModel.new(
            owner_id=owner.id, run_uuid=run_uuid, limited=not owner.unlimited
        )

    @classmethod
    async def usage(cls, owner: Owner) -> UsageOut:
        def of(used: int, limit: int) -> Usage:
            return Usage(used=used, limit=None if owner.unlimited else limit)

        limits = await LimitsService.of(owner)
        return UsageOut(
            scenarios=of(await cls._scenarios(owner.id), limits.max_scenarios),
            algorithms=of(await cls._algorithms(owner.id), limits.max_algorithms),
            saved_runs=of(await cls._saved_runs(owner.id), limits.max_saved_runs),
            runs_at_once=of(await cls._running(owner.id), limits.max_runs_at_once),
        )

    @staticmethod
    async def _lock(name: str) -> None:
        """Waits for its turn. The lock ends with the transaction."""
        try:
            await db.session.execute(text("SET LOCAL lock_timeout = '5s'"))
            await db.session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
                {"name": name},
            )
        except DBAPIError as error:
            raise TooBusyException() from error

    @staticmethod
    async def _scenarios(owner_id: int) -> int:
        return await _count(ScenarioModel, ScenarioModel.owner_id == owner_id)

    @staticmethod
    async def _algorithms(owner_id: int) -> int:
        return await _count(AlgorithmModel, AlgorithmModel.owner_id == owner_id)

    @staticmethod
    async def _saved_runs(owner_id: int) -> int:
        return await _count(RunModel, RunModel.owner_id == owner_id)

    @staticmethod
    async def _running(owner_id: int) -> int:
        return await _count(
            RunModel, RunModel.owner_id == owner_id, RunModel.status.in_(IN_PROGRESS)
        )

    @staticmethod
    async def started_today() -> int:
        """By all the accounts that have limits."""
        return await _count(
            RunStartModel,
            RunStartModel.created_at > datetime.utcnow() - DAY,
            RunStartModel.limited.is_(True),
        )


async def _count(model, *conditions) -> int:
    result = await db.session.execute(
        select(func.count()).select_from(model).where(*conditions)
    )
    return result.scalar_one()
