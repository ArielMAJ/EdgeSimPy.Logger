from fastapi import APIRouter

from src.schemas.usage_schema import AccountsOut
from src.services.quota_service import QuotaService
from src.utils.dependencies import CurrentOwner

router = APIRouter()


@router.get("", response_model=AccountsOut)
async def get_accounts():
    """Whether there is room for one more account."""
    return AccountsOut(full=await QuotaService.is_full())


@router.post("/me", status_code=204)
async def enter(owner: CurrentOwner) -> None:
    """
    Gives the account a place in the system. Can be repeated. Fails with 403 if there
    is no room.
    """
    await QuotaService.enter(owner)
