"""Job role catalog model."""

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Role(Base):
    """A job role and the interview topics used for its question sets."""

    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSON, nullable=False)
