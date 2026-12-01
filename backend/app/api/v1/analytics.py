"""Authenticated performance analytics endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverview,
    ScoreTrendPoint,
    SkillBreakdown,
    TopicStatOut,
)
from app.services import analytics_service

router = APIRouter()


@router.get("/overview", response_model=AnalyticsOverview)
def get_analytics_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    """Return summary metrics for the authenticated user's history."""
    return analytics_service.get_overview(db, current_user.id)


@router.get("/trend", response_model=list[ScoreTrendPoint])
def get_analytics_trend(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, object]]:
    """Return one average score per evaluated session for the current user."""
    return analytics_service.get_score_trend(db, current_user.id)


@router.get("/weak-topics", response_model=list[TopicStatOut])
def get_weak_topics(
    threshold: float = Query(default=6.0, ge=0, le=10),
    min_attempts: int = Query(default=2, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TopicStatOut]:
    """Return practiced topics whose running average is below the threshold."""
    return analytics_service.get_weak_topics(
        db,
        current_user.id,
        threshold,
        min_attempts,
    )


@router.get("/skills", response_model=SkillBreakdown)
def get_analytics_skills(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, float]:
    """Return the authenticated user's average rubric scores."""
    return analytics_service.get_skill_breakdown(db, current_user.id)
