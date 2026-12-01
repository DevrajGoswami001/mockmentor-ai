"""Health check (S1)."""

from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe used by local checks and later by Docker."""
    settings = get_settings()
    return {
        "status": "ok",
        "env": settings.ENV,
        "version": settings.APP_VERSION,
    }
