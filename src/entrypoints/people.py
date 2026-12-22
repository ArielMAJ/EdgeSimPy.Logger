from fastapi import APIRouter, Query

from src.schemas.person_schema import PersonOut
from src.services.people_service import PeopleService
from src.utils.dependencies import Admin

router = APIRouter()


@router.get("", response_model=list[PersonOut])
async def search_people(
    _: Admin,
    search: str = Query("", max_length=255),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Accounts by part of the name or email, or by number. The newest come first."""
    return await PeopleService.search(search, limit, offset)
