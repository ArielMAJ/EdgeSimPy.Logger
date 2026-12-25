from fastapi.routing import APIRouter

from src.entrypoints import (
    account,
    algorithm,
    grants,
    limits,
    log,
    people,
    publication,
    run,
    scenario,
    tips,
    usage,
)

router = APIRouter()
router.include_router(log.router, prefix="/log", tags=["Logging"])
router.include_router(scenario.router, prefix="/scenarios", tags=["Scenarios"])
router.include_router(algorithm.router, prefix="/algorithms", tags=["Algorithms"])
router.include_router(run.router, prefix="/runs", tags=["Runs"])
router.include_router(account.router, prefix="/accounts", tags=["Accounts"])
router.include_router(grants.router, prefix="/grants", tags=["Limits"])
router.include_router(limits.router, prefix="/limits", tags=["Limits"])
router.include_router(people.router, prefix="/people", tags=["Accounts"])
router.include_router(publication.router, prefix="/publications", tags=["Algorithms"])
router.include_router(tips.router, prefix="/closed-tips", tags=["Accounts"])
router.include_router(usage.router, prefix="/usage", tags=["Usage"])

__all__ = ["router"]
