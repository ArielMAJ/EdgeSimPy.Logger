from urllib.parse import unquote

from fastapi import APIRouter, Header

from src.schemas.usage_schema import AccountsOut
from src.services.quota_service import QuotaService
from src.utils.dependencies import CurrentOwner, Owner

router = APIRouter()


@router.get("", response_model=AccountsOut)
async def get_accounts(email: str = Header("", alias="X-OWNER-EMAIL")):
    """Whether there is room for one more account, or for the person with this email."""
    person = Owner(id=0, unlimited=False, email=unquote(email).strip().lower())
    return AccountsOut(full=await QuotaService.is_full(person))


@router.post("/me", status_code=204)
async def enter(owner: CurrentOwner) -> None:
    """
    Gives the account a place in the system. Can be repeated. Fails with 403 if there
    is no room.
    """
    await QuotaService.enter(owner)
