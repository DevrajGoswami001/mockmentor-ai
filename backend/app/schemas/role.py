"""Pydantic schemas for the public job role catalog."""

from pydantic import BaseModel, ConfigDict


class RoleOut(BaseModel):
    """Role with its interview topics."""

    id: str
    name: str
    topics: list[str]

    model_config = ConfigDict(from_attributes=True)
