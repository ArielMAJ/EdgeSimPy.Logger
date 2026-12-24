from uuid import UUID

from fastapi import APIRouter, Query

from src.database.models.run_model import RunModel
from src.entrypoints.sharing import add_sharing
from src.schemas.run_schema import RunAlgorithmOut, RunCreate, RunOut, RunUpdate
from src.schemas.sharing_schema import Scope
from src.services.run_service import RunService
from src.utils.dependencies import CurrentOwner

router = APIRouter()
add_sharing(router, RunModel)


@router.post("", response_model=RunOut, status_code=201)
async def create_run(owner: CurrentOwner, data: RunCreate):
    """Registers a run and decides where its result files will be stored."""
    return await RunService.create(owner, data)


@router.get("", response_model=list[RunOut])
async def list_runs(
    owner: CurrentOwner,
    scope: Scope = Scope.MINE,
    search: str = Query("", max_length=255),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    scenario_uuid: UUID | None = None,
    algorithm_uuid: UUID | None = None,
):
    """The newest first. Unless asked otherwise, only the ones of the account."""
    return await RunService.list(
        owner,
        scope,
        search,
        limit,
        offset,
        scenario_uuid=scenario_uuid,
        algorithm_uuid=algorithm_uuid,
    )


@router.get("/{uuid}", response_model=RunOut)
async def get_run(owner: CurrentOwner, uuid: UUID):
    return await RunService.get(owner, uuid)


@router.get("/{uuid}/algorithm", response_model=RunAlgorithmOut)
async def get_run_algorithm(owner: CurrentOwner, uuid: UUID):
    """The code of a run of someone's algorithm. Only for the owner of the run."""
    algorithm, version = await RunService.algorithm(owner, uuid)
    return RunAlgorithmOut(
        name=algorithm.name, version=version.number, code=version.code
    )


@router.post("/{uuid}/claim", response_model=RunOut)
async def claim_run(owner: CurrentOwner, uuid: UUID):
    """Marks a run as queued. Fails if it was already started or is over a limit."""
    return await RunService.claim(owner, uuid)


@router.patch("/{uuid}", response_model=RunOut)
async def update_run(owner: CurrentOwner, uuid: UUID, data: RunUpdate):
    """Progress reported by the simulator."""
    return await RunService.update(owner, uuid, data)


@router.delete("/{uuid}", status_code=204)
async def delete_run(owner: CurrentOwner, uuid: UUID) -> None:
    await RunService.delete(owner, uuid)
