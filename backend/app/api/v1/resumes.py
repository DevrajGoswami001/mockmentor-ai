"""Authenticated, user-scoped resume endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import ResumeOut
from app.services.resume_service import (
    ResumeParseError,
    ResumeStorageError,
    activate_resume,
    create_resume,
    delete_resume,
    get_resume_for_user,
    list_resumes,
)
from app.utils.resume_utils import MAX_RESUME_SIZE_BYTES, ResumeUploadError

router = APIRouter()


@router.post(
    "",
    response_model=ResumeOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResumeOut:
    """Upload, extract, and parse a resume without exposing its raw text."""
    try:
        content = await file.read(MAX_RESUME_SIZE_BYTES + 1)
        if len(content) > MAX_RESUME_SIZE_BYTES:
            raise ResumeUploadError("Resume files must be 5 MB or smaller.")
        resume = create_resume(db, current_user.id, file.filename or "", content)
    except ResumeUploadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except ResumeParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from None
    except ResumeStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from None
    finally:
        await file.close()
    return ResumeOut.model_validate(resume)


@router.get("", response_model=list[ResumeOut])
def get_resumes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Resume]:
    """List the authenticated user's resumes."""
    return list_resumes(db, current_user.id)


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Resume:
    """Return parsed profile metadata for one owned resume."""
    return get_resume_for_user(db, resume_id, current_user.id)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Delete one owned resume and its local file."""
    delete_resume(db, resume_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{resume_id}/activate", response_model=ResumeOut)
def set_active_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Resume:
    """Activate one parsed resume for future interview setup."""
    return activate_resume(db, resume_id, current_user.id)
