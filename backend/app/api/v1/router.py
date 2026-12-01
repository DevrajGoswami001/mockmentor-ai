"""All v1 routers wired together (S1)."""

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    answers,
    auth,
    health,
    interviews,
    reports,
    resumes,
    roles,
    transcribe,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(roles.router, tags=["roles"])
api_router.include_router(interviews.router, prefix="/interviews", tags=["interviews"])
api_router.include_router(answers.router, prefix="/interviews", tags=["answers"])
api_router.include_router(answers.retry_router, prefix="/answers", tags=["answers"])
api_router.include_router(transcribe.router, prefix="/transcribe", tags=["transcribe"])
api_router.include_router(resumes.router, prefix="/resumes", tags=["resumes"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
