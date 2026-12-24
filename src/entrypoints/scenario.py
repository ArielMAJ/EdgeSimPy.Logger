from uuid import UUID

from fastapi import APIRouter, Query

from src.database.models.scenario_model import ScenarioModel
from src.entrypoints.sharing import add_sharing
from src.schemas.scenario_schema import ScenarioCreate, ScenarioOut, ScenarioUpdate
from src.schemas.sharing_schema import Scope
from src.services.scenario_service import ScenarioService
from src.services.sharing_service import SharingService
from src.utils.dependencies import CurrentOwner

router = APIRouter()
add_sharing(router, ScenarioModel)


@router.post("", response_model=ScenarioOut, status_code=201)
async def create_scenario(owner: CurrentOwner, data: ScenarioCreate):
    """Registers a scenario and decides where its file will be stored."""
    return await ScenarioService.create(owner, data)


@router.get("", response_model=list[ScenarioOut])
async def list_scenarios(
    owner: CurrentOwner,
    scope: Scope = Scope.MINE,
    search: str = Query("", max_length=255),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """The newest first. Unless asked otherwise, only the ones of the account."""
    return await SharingService.find(
        ScenarioModel,
        owner,
        scope,
        search,
        (ScenarioModel.name, ScenarioModel.description),
        limit,
        offset,
    )


@router.get("/{uuid}", response_model=ScenarioOut)
async def get_scenario(owner: CurrentOwner, uuid: UUID):
    return await SharingService.view(ScenarioModel, owner, uuid)


@router.patch("/{uuid}", response_model=ScenarioOut)
async def update_scenario(owner: CurrentOwner, uuid: UUID, data: ScenarioUpdate):
    return await ScenarioService.update(owner, uuid, data)


@router.delete("/{uuid}", status_code=204)
async def delete_scenario(owner: CurrentOwner, uuid: UUID) -> None:
    """Deletes the metadata. Runs made from the scenario are kept."""
    await ScenarioService.delete(owner, uuid)
