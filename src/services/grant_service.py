from fastapi_async_sqlalchemy import db
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from src.database.models.grant_model import GrantModel
from src.exceptions.http_exceptions import NotFoundException
from src.schemas.limits_schema import GrantChange


class GrantService:
    @staticmethod
    async def list() -> list[GrantModel]:
        result = await db.session.execute(select(GrantModel).order_by(GrantModel.email))
        return list(result.scalars().all())

    @staticmethod
    async def save(data: GrantChange) -> GrantModel:
        """Creates it, or replaces the one of the same person."""
        values = data.model_dump()
        result = await db.session.execute(
            insert(GrantModel)
            .values(**values)
            .on_conflict_do_update(index_elements=["email"], set_=values)
            .returning(GrantModel)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one()

    @staticmethod
    async def delete(id: int) -> None:
        grant = await GrantModel.get_by_id(id)
        if grant is None:
            raise NotFoundException(GrantModel)
        await grant.delete()
