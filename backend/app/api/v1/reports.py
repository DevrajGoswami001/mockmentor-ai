"""User-scoped final interview report endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.report import ReportOut
from app.services.report_service import (
    ReportGenerationError,
    generate_report,
    regenerate_report,
)

router = APIRouter()


@router.get("/{session_id}", response_model=ReportOut)
def get_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportOut:
    """Return the user's cached report or generate it from the owned session."""
    try:
        return generate_report(db, session_id, current_user.id)
    except ReportGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.post("/{session_id}/regenerate", response_model=ReportOut)
def post_regenerate_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportOut:
    """Force a new narrative for the authenticated user's completed session."""
    try:
        return regenerate_report(db, session_id, current_user.id)
    except ReportGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
