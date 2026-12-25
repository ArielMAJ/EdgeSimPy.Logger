from uuid import UUID

from fastapi import APIRouter, Query

from src.database.models.algorithm_model import AlgorithmModel
from src.entrypoints.sharing import add_sharing
from src.schemas.algorithm_schema import (
    AlgorithmCreate,
    AlgorithmOut,
    AlgorithmUpdate,
    StandardAlgorithm,
    VersionCreate,
    VersionOut,
    VersionWithCodeOut,
)
from src.schemas.publication_schema import Paper, PublicationOut
from src.schemas.sharing_schema import Scope
from src.services.algorithm_service import AlgorithmService
from src.services.publication_service import PublicationService
from src.services.standard_service import StandardService
from src.services.sharing_service import SharingService
from src.utils.dependencies import CurrentOwner

router = APIRouter()
add_sharing(router, AlgorithmModel)


@router.post("", response_model=AlgorithmOut, status_code=201)
async def create_algorithm(owner: CurrentOwner, data: AlgorithmCreate):
    """Saves a new algorithm, private, with its first version."""
    return await AlgorithmService.create(owner, data)


@router.get("", response_model=list[AlgorithmOut])
async def list_algorithms(
    owner: CurrentOwner,
    scope: Scope = Scope.MINE,
    search: str = Query("", max_length=255),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """The newest first, without their code."""
    return await SharingService.find(
        AlgorithmModel,
        owner,
        scope,
        search,
        (AlgorithmModel.name, AlgorithmModel.description),
        limit,
        offset,
    )


@router.put("/standard", status_code=204)
async def keep_standard(algorithms: list[StandardAlgorithm]) -> None:
    """The ones that come with the system, whenever the simulator has news."""
    await StandardService.keep(algorithms)


@router.get("/{uuid}", response_model=AlgorithmOut)
async def get_algorithm(owner: CurrentOwner, uuid: UUID):
    return await PublicationService.open(owner, uuid)


@router.patch("/{uuid}", response_model=AlgorithmOut)
async def update_algorithm(owner: CurrentOwner, uuid: UUID, data: AlgorithmUpdate):
    """Changes the name and the description. The code changes with a new version."""
    return await AlgorithmService.update(owner, uuid, data)


@router.delete("/{uuid}", status_code=204)
async def delete_algorithm(owner: CurrentOwner, uuid: UUID) -> None:
    await AlgorithmService.delete(owner, uuid)


@router.get("/{uuid}/versions", response_model=list[VersionOut])
async def list_versions(owner: CurrentOwner, uuid: UUID):
    """The newest first, without their code."""
    return await AlgorithmService.versions(owner, uuid)


@router.post("/{uuid}/versions", response_model=AlgorithmOut, status_code=201)
async def save_version(owner: CurrentOwner, uuid: UUID, data: VersionCreate):
    """Without changes in the code, nothing is saved."""
    return await AlgorithmService.save_version(owner, uuid, data)


@router.get("/{uuid}/versions/{number}", response_model=VersionWithCodeOut)
async def get_version(owner: CurrentOwner, uuid: UUID, number: int):
    return (await AlgorithmService.version(owner, uuid, number))[1]


@router.get("/{uuid}/publication", response_model=PublicationOut | None)
async def get_publication(owner: CurrentOwner, uuid: UUID):
    """The last time that its owner asked to make it public, and the answer."""
    return await PublicationService.last(owner, uuid)


@router.put("/{uuid}/publication", response_model=PublicationOut)
async def ask_to_publish(owner: CurrentOwner, uuid: UUID, paper: Paper):
    """Asks an admin to show it to everyone, with its paper."""
    return await PublicationService.ask(owner, uuid, paper)


@router.delete("/{uuid}/publication", status_code=204)
async def give_up_publishing(owner: CurrentOwner, uuid: UUID) -> None:
    await PublicationService.give_up(owner, uuid)
