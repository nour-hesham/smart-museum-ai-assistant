"""System liveness, capabilities, and deployment-readiness endpoints."""

from fastapi import APIRouter

from config import settings
from schemas.common import FeatureStatus
from schemas.system import CapabilitiesResponse, HealthResponse, ReadinessResponse
from services import readiness_service, speech_service

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health", response_model=HealthResponse)
def health_check():
    """Return process liveness without opening a database connection."""

    return {
        "status": "ok",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_configured": bool(settings.DATABASE_URL),
    }


@router.get("/readiness", response_model=ReadinessResponse)
def readiness_check():
    """Validate required data, RAG, speech, and optional operational services."""

    return readiness_service.get_readiness()


@router.get("/capabilities", response_model=CapabilitiesResponse)
def get_capabilities():
    """Expose which frozen contracts are safe to enable in the frontend."""

    speech_status = speech_service.get_speech_status()
    features = {
        "items": FeatureStatus(
            mode="live",
            ready=True,
            endpoint="GET /api/items",
            description="Museum item and QR document retrieval.",
        ),
        "navigation": FeatureStatus(
            mode="live",
            ready=True,
            endpoint="GET /api/directions/by-item",
            description="Stored precomputed route retrieval.",
        ),
        "speech": FeatureStatus(
            mode=settings.SPEECH_PIPELINE_MODE,
            ready=speech_status.ready,
            endpoint="POST /api/transcribe",
            target_mission=None if speech_status.ready else "speech configuration/model delivery",
            description=(
                "Real browser-audio transcription with a clean general-ASR fallback "
                "and confidence-gated accent adapters."
            ),
        ),
        "entity_resolution": FeatureStatus(
            mode="live",
            ready=True,
            endpoint="POST /api/query/resolve-entity",
            description="Deterministic museum-item and destination resolution.",
        ),
        "query_preview": FeatureStatus(
            mode=settings.QUERY_PIPELINE_MODE,
            ready=settings.QUERY_PIPELINE_MODE == "live",
            endpoint="POST /api/query/preview",
            target_mission=None if settings.QUERY_PIPELINE_MODE == "live" else "query configuration",
            description="Robust intent detection and database-driven entity resolution.",
        ),
        "controlled_rag": FeatureStatus(
            mode=settings.RAG_PIPELINE_MODE,
            ready=(
                settings.RAG_PIPELINE_MODE == "live"
                and bool(settings.GROQ_API_KEY.strip())
            ),
            endpoint="POST /api/query/information",
            target_mission=(
                None
                if settings.RAG_PIPELINE_MODE == "live"
                and bool(settings.GROQ_API_KEY.strip())
                else "RAG configuration"
            ),
            description=(
                "One-document controlled RAG through Groq JSON mode with "
                "schema and evidence validation."
            ),
        ),
        "interaction_logging": FeatureStatus(
            mode=settings.INTERACTION_LOGGING_MODE,
            ready=(
                settings.INTERACTION_LOGGING_MODE == "live"
                and bool(settings.DATABASE_URL)
            ),
            endpoint="GET /api/evaluation/summary",
            target_mission=(
                None
                if settings.INTERACTION_LOGGING_MODE == "live"
                and bool(settings.DATABASE_URL)
                else "logging configuration"
            ),
            description=(
                "Persistent anonymous interaction evaluation with terminal lifecycle states. "
                "No visitor rating UI or rating endpoint is exposed."
            ),
        ),
    }

    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "contract_version": settings.API_CONTRACT_VERSION,
        "features": features,
    }
