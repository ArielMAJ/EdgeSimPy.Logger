from fastapi_async_sqlalchemy import db
from sqlalchemy import select

from src.config.env import Config
from src.database.models.grant_model import GrantModel
from src.database.models.limits_model import LimitsModel
from src.schemas.limits_schema import Limits, LimitsChange
from src.utils.dependencies import Owner


class LimitsService:
    """
    The limits in use. They are read every time, so a change applies to the next request
    of every instance.
    """

    @classmethod
    async def current(cls) -> Limits:
        changed = await cls.last_change()
        return cls.defaults().model_copy(update=cls._filled(changed))

    @classmethod
    async def of(cls, owner: Owner) -> Limits:
        """The ones for everyone, except what an admin gave to this person."""
        limits = await cls.current()
        grant = await cls.grant_of(owner)
        return limits.model_copy(update=cls._filled(grant))

    @staticmethod
    def _filled(line: LimitsModel | GrantModel | None) -> dict[str, int]:
        values = {name: getattr(line, name, None) for name in Limits.model_fields}
        return {name: value for name, value in values.items() if value is not None}

    @staticmethod
    async def grant_of(owner: Owner) -> GrantModel | None:
        return await GrantModel.get(email=owner.email) if owner.email else None

    @staticmethod
    async def last_change() -> LimitsModel | None:
        result = await db.session.execute(
            select(LimitsModel).order_by(LimitsModel.id.desc()).limit(1)
        )
        return result.scalars().first()

    @classmethod
    async def change(cls, admin_id: int, limits: LimitsChange) -> None:
        values = {
            **(await cls.current()).model_dump(),
            **limits.model_dump(exclude_none=True),
        }
        await LimitsModel.new(changed_by=admin_id, **values)

    @staticmethod
    def defaults() -> Limits:
        return Limits(
            **{name: getattr(Config, name.upper()) for name in Limits.model_fields}
        )
