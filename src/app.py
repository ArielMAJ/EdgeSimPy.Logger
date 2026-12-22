from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi_async_sqlalchemy import SQLAlchemyMiddleware
from loguru import logger

from src.config.env import Config
from src.config.loguru import logger_config
from src.entrypoints import monitoring, router
from src.middleware.logger_middleware import LoggerMiddleware
from src.utils.dependencies import api_key_dependency
from src.utils.rate_limits import account_limit_dependency

logger.configure(**logger_config())

MIN_KEY_LENGTH = 32


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("starting up")
    if len(Config.API_KEY or "") < MIN_KEY_LENGTH:
        logger.error(f"API_KEY is missing or has less than {MIN_KEY_LENGTH} characters")
    yield
    logger.info("shutting down")


def get_app() -> FastAPI:
    """
    Get FastAPI application.

    This is the main constructor of an application.

    :return: application.
    """
    # Only other services call this one, never a browser, so it has no CORS headers.
    # The documentation is only for development.
    _app = FastAPI(
        openapi_url="/openapi.json" if Config.ENABLE_DOCS else None,
        title="EdgeSimPy.Logger",
        description="Keeps the scenarios and runs of each account.",
        lifespan=lifespan,
    )

    _app.add_middleware(
        SQLAlchemyMiddleware,
        db_url=Config.DATABASE.DB_URL,
        engine_args=Config.DATABASE.ENGINE_ARGS,
        commit_on_exit=True,
    )
    _app.add_middleware(
        LoggerMiddleware,
        logger=logger,
    )
    _app.include_router(monitoring.router, tags=["Monitoring"])
    _app.include_router(
        router=router,
        dependencies=[Depends(api_key_dependency), Depends(account_limit_dependency)],
    )

    return _app
