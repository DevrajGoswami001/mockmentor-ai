"""Role catalog API tests using an isolated SQLite database."""

import os
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Keep the application-level engine away from the developer's configured database.
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.api.deps import get_db
from app.db.base import Base
from app.main import app
from scripts.seed_roles import ROLE_CATALOG, seed_roles


def test_roles_api_returns_seeded_catalog() -> None:
    """The role list and role detail endpoints expose the seeded catalog."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, class_=Session)
    with test_session() as db:
        seed_roles(db)

    def override_get_db() -> Generator[Session, None, None]:
        with test_session() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/roles")
            assert response.status_code == 200
            roles = response.json()
            assert len(roles) == len(ROLE_CATALOG)

            python_role = client.get(
                "/api/v1/roles/python-backend-developer"
            )
            assert python_role.status_code == 200
            assert python_role.json()["topics"] == [
                "OOP",
                "APIs",
                "Databases",
                "Concurrency",
                "Testing",
                "System Design",
            ]
            assert client.get("/api/v1/roles/not-a-role").status_code == 404
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
