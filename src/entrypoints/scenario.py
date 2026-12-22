from uuid import UUID

from fastapi import APIRouter, Query

from src.schemas.scenario_schema import ScenarioCreate, ScenarioOut, ScenarioUpdate
from src.services.scenario_service import ScenarioService
from src.utils.dependencies import CurrentOwner, OwnerId

router = APIRouter()


@router.post("", response_model=ScenarioOut, status_code=201)
async def create_scenario(owner: CurrentOwner, data: ScenarioCreate):
    """Registers a scenario and decides where its file will be stored."""
    return await ScenarioService.create(owner, data)


@router.get("", response_model=list[ScenarioOut])
async def list_scenarios(
    owner_id: OwnerId,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Scenarios of the account, newest first."""
    return await ScenarioService.list(owner_id, limit, offset)


@router.get("/{uuid}", response_model=ScenarioOut)
async def get_scenario(owner_id: OwnerId, uuid: UUID):
    return await ScenarioService.get(owner_id, uuid)


@router.patch("/{uuid}", response_model=ScenarioOut)
async def update_scenario(owner_id: OwnerId, uuid: UUID, data: ScenarioUpdate):
    return await ScenarioService.update(owner_id, uuid, data)


@router.delete("/{uuid}", status_code=204)
async def delete_scenario(owner_id: OwnerId, uuid: UUID) -> None:
    """Deletes the metadata. Runs made from the scenario are kept."""
    await ScenarioService.delete(owner_id, uuid)
