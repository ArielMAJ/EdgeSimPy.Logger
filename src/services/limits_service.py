from fastapi_async_sqlalchemy import db
from sqlalchemy import select

from src.config.env import Config
from src.database.models.grant_model import GrantModel
from src.database.models.limits_model import LimitsModel
from src.schemas.limits_schema import Limits
from src.utils.dependencies import Owner


class LimitsService:
    """
    The limits in use. They are read every time, so a change applies to the next request
    of every instance.
    """

    @classmethod
    async def current(cls) -> Limits:
        changed = await cls.last_change()
        return Limits.model_validate(changed) if changed else cls.defaults()

    @classmethod
    async def of(cls, owner: Owner) -> Limits:
        """The ones for everyone, except what an admin gave to this person."""
        limits = await cls.current()
        grant = await cls.grant_of(owner)
        own = {
            name: getattr(grant, name)
            for name in Limits.model_fields
            if getattr(grant, name, None) is not None
        }
        return limits.model_copy(update=own)

    @staticmethod
    async def grant_of(owner: Owner) -> GrantModel | None:
        return await GrantModel.get(email=owner.email) if owner.email else None

    @staticmethod
    async def last_change() -> LimitsModel | None:
        result = await db.session.execute(
            select(LimitsModel).order_by(LimitsModel.id.desc()).limit(1)
        )
        return result.scalars().first()

    @staticmethod
    async def change(admin_id: int, limits: Limits) -> None:
        await LimitsModel.new(changed_by=admin_id, **limits.model_dump())

    @staticmethod
    def defaults() -> Limits:
        return Limits(
            **{name: getattr(Config, name.upper()) for name in Limits.model_fields}
        )
