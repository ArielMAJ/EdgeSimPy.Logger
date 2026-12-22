from fastapi import APIRouter

from src.schemas.limits_schema import LimitsChange, LimitsOut
from src.services.limits_service import LimitsService
from src.services.quota_service import QuotaService
from src.utils.dependencies import Admin

router = APIRouter()


@router.get("", response_model=LimitsOut)
async def get_limits(_: Admin):
    """The limits, and how much of the ones for everyone is used."""
    change = await LimitsService.last_change()
    return LimitsOut(
        limits=await LimitsService.current(),
        defaults=LimitsService.defaults(),
        accounts=await QuotaService.accounts(),
        runs_today=await QuotaService.started_today(),
        changed_at=change.created_at if change else None,
        changed_by=change.changed_by if change else None,
    )


@router.put("", response_model=LimitsOut)
async def change_limits(admin: Admin, limits: LimitsChange):
    """Changes the limits for the next requests. Nothing that exists is deleted."""
    await LimitsService.change(admin.id, limits)
    return await get_limits(admin)
