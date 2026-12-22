from fastapi_async_sqlalchemy import db
from sqlalchemy import func, or_, select

from src.database.models.account_model import AccountModel
from src.database.models.run_model import RunModel
from src.database.models.run_start_model import RunStartModel
from src.database.models.scenario_model import ScenarioModel
from src.schemas.person_schema import PersonOut

HIGHEST_ID_LENGTH = 18


class PeopleService:
    """The accounts of this system, for admins."""

    @staticmethod
    async def search(text: str, limit: int, offset: int) -> list[PersonOut]:
        """By part of the name or email, or by the number of the account."""

        def count(model):
            return (
                select(func.count(model.id))
                .where(model.owner_id == AccountModel.owner_id)
                .correlate(AccountModel)
                .scalar_subquery()
            )

        query = select(
            AccountModel.owner_id.label("id"),
            AccountModel.name,
            AccountModel.email,
            AccountModel.created_at.label("joined_at"),
            count(ScenarioModel).label("scenarios"),
            count(RunModel).label("saved_runs"),
            count(RunStartModel).label("runs_started"),
        )
        text = text.strip()
        if text:
            found = [
                AccountModel.name.icontains(text, autoescape=True),
                AccountModel.email.icontains(text, autoescape=True),
            ]
            if text.isascii() and text.isdigit() and len(text) <= HIGHEST_ID_LENGTH:
                found.append(AccountModel.owner_id == int(text))
            query = query.where(or_(*found))
        result = await db.session.execute(
            query.order_by(AccountModel.id.desc()).limit(limit).offset(offset)
        )
        return [PersonOut(**row) for row in result.mappings()]
