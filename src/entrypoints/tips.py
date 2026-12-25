"""The tips that a person closed, so that they don't come back in another browser."""

from typing import Annotated

from fastapi import APIRouter
from fastapi_async_sqlalchemy import db
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from src.database.models.tip_model import closed_tips
from src.utils.dependencies import OwnerId

router = APIRouter()

MOST = 200
"""Far more than there are, so that nobody fills the database with them"""


class Tip(BaseModel):
    tip: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,59}$")]


@router.get("", response_model=list[str])
async def list_closed(owner_id: OwnerId):
    result = await db.session.execute(
        select(closed_tips.c.tip)
        .where(closed_tips.c.owner_id == owner_id)
        .order_by(closed_tips.c.tip)
    )
    return result.scalars().all()


@router.post("", status_code=204)
async def close(owner_id: OwnerId, closed: Tip) -> None:
    amount = await db.session.scalar(
        select(func.count())
        .select_from(closed_tips)
        .where(closed_tips.c.owner_id == owner_id)
    )
    if amount < MOST:
        await db.session.execute(
            insert(closed_tips)
            .values(owner_id=owner_id, tip=closed.tip)
            .on_conflict_do_nothing()
        )


@router.delete("", status_code=204)
async def show_all_again(owner_id: OwnerId) -> None:
    await db.session.execute(
        delete(closed_tips).where(closed_tips.c.owner_id == owner_id)
    )
