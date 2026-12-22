from fastapi import APIRouter

from src.schemas.limits_schema import GrantChange, GrantOut
from src.services.grant_service import GrantService
from src.utils.dependencies import Admin

router = APIRouter()


@router.get("", response_model=list[GrantOut])
async def list_grants(_: Admin):
    """People with a guaranteed place or limits of their own."""
    return await GrantService.list()


@router.post("", response_model=GrantOut)
async def save_grant(_: Admin, data: GrantChange):
    """Gives it to a person, or replaces what they had."""
    return await GrantService.save(data)


@router.delete("/{id}", status_code=204)
async def delete_grant(_: Admin, id: int) -> None:
    """They go back to the limits of everyone, and keep their account."""
    await GrantService.delete(id)
