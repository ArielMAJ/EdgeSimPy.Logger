from fastapi.routing import APIRouter

from src.entrypoints import log, monitoring, run, scenario

router = APIRouter()
router.include_router(monitoring.router, tags=["Monitoring"])
router.include_router(log.router, prefix="/log", tags=["Logging"])
router.include_router(scenario.router, prefix="/scenarios", tags=["Scenarios"])
router.include_router(run.router, prefix="/runs", tags=["Runs"])

__all__ = ["router"]
