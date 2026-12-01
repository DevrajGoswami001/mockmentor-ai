"""Public job role catalog endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.role import Role
from app.schemas.role import RoleOut

router = APIRouter()


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db)) -> list[Role]:
    """Return all configured roles and their topics."""
    return list(db.scalars(select(Role).order_by(Role.name)).all())


@router.get("/roles/{role_id}", response_model=RoleOut)
def get_role(role_id: str, db: Session = Depends(get_db)) -> Role:
    """Return one role by its stable catalog identifier."""
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{role_id}' was not found",
        )
    return role
