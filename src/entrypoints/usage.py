from fastapi import APIRouter

from src.schemas.usage_schema import UsageOut
from src.services.quota_service import QuotaService
from src.utils.dependencies import CurrentOwner

router = APIRouter()


@router.get("", response_model=UsageOut)
async def get_usage(owner: CurrentOwner):
    """How much the account uses, and how much it can."""
    return await QuotaService.usage(owner)
