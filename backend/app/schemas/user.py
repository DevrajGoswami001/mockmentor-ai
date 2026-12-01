"""Pydantic schemas for users."""

from pydantic import BaseModel, Field

from app.schemas.common import UTCDateTime


class UserCreate(BaseModel):
    """Signup body."""

    email: str
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1)


class UserLogin(BaseModel):
    """Login body."""

    email: str
    password: str


class UserOut(BaseModel):
    """Public user. Never includes hashed_password."""

    id: int
    email: str
    full_name: str
    created_at: UTCDateTime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    """JWT returned after a successful login."""

    access_token: str
    token_type: str = "bearer"
