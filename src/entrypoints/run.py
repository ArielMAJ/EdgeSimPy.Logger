from uuid import UUID

from fastapi import APIRouter, Query

from src.schemas.run_schema import RunCreate, RunOut, RunUpdate
from src.services.run_service import RunService
from src.utils.dependencies import CurrentOwner, OwnerId

router = APIRouter()


@router.post("", response_model=RunOut, status_code=201)
async def create_run(owner: CurrentOwner, data: RunCreate):
    """Registers a run and decides where its result files will be stored."""
    return await RunService.create(owner, data)


@router.get("", response_model=list[RunOut])
async def list_runs(
    owner_id: OwnerId,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    scenario_uuid: UUID | None = None,
):
    """Runs of the account, newest first."""
    return await RunService.list(owner_id, limit, offset, scenario_uuid)


@router.get("/{uuid}", response_model=RunOut)
async def get_run(owner_id: OwnerId, uuid: UUID):
    return await RunService.get(owner_id, uuid)


@router.post("/{uuid}/claim", response_model=RunOut)
async def claim_run(owner: CurrentOwner, uuid: UUID):
    """Marks a run as queued. Fails if it was already started or is over a limit."""
    return await RunService.claim(owner, uuid)


@router.patch("/{uuid}", response_model=RunOut)
async def update_run(owner_id: OwnerId, uuid: UUID, data: RunUpdate):
    """Progress reported by the simulator."""
    return await RunService.update(owner_id, uuid, data)


@router.delete("/{uuid}", status_code=204)
async def delete_run(owner_id: OwnerId, uuid: UUID) -> None:
    await RunService.delete(owner_id, uuid)
