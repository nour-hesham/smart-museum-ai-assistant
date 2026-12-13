"""FastAPI application factory for the Smart Museum Assistant backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from core.errors import RequestIdMiddleware, register_error_handlers
from routes.directions import router as directions_router
from routes.interactions import router as interactions_router
from routes.items import router as items_router
from routes.map import router as map_router
from routes.query import router as query_router
from routes.speech import router as speech_router
from routes.system import router as system_router
from services import startup_service


@asynccontextmanager
async def application_lifespan(application: FastAPI):
    """Run non-fatal release hardening tasks once per backend process."""

    application.state.startup_report = startup_service.run_startup_tasks()
    yield


def create_app() -> FastAPI:
    """Create the application without opening a database connection at import time."""

    application = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Version 2.10.0 Mission 2.7 final integrated release with deployment readiness, "
            "terminal interaction lifecycles, safe errors, optional speech warm-up, "
            "persistent evaluation, controlled RAG, robust NLU, and precomputed navigation."
        ),
        version=settings.APP_VERSION,
        lifespan=application_lifespan,
    )

    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(application)

    @application.get("/favicon.ico", include_in_schema=False)
    def api_favicon() -> Response:
        return Response(status_code=204)

    application.include_router(system_router)
    application.include_router(items_router)
    application.include_router(map_router)
    application.include_router(directions_router)
    application.include_router(speech_router)
    application.include_router(query_router)
    application.include_router(interactions_router)

    return application


app = create_app()
