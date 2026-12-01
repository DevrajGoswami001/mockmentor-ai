"""Seed the role catalog with the supported interview tracks."""

import sys
from pathlib import Path
from typing import TypedDict

from sqlalchemy.orm import Session

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.models.role import Role

class RoleSeed(TypedDict):
    """Fields required to seed one role."""

    id: str
    name: str
    topics: list[str]


ROLE_CATALOG: tuple[RoleSeed, ...] = (
    {
        "id": "python-backend-developer",
        "name": "Python Backend Developer",
        "topics": [
            "OOP",
            "APIs",
            "Databases",
            "Concurrency",
            "Testing",
            "System Design",
        ],
    },
    {
        "id": "frontend-react-developer",
        "name": "Frontend (React) Developer",
        "topics": [
            "JavaScript",
            "React",
            "State Management",
            "Web Performance",
            "Accessibility",
            "Testing",
        ],
    },
    {
        "id": "data-analyst",
        "name": "Data Analyst",
        "topics": [
            "SQL",
            "Statistics",
            "Data Cleaning",
            "Data Visualization",
            "Experimentation",
            "Business Communication",
        ],
    },
    {
        "id": "data-scientist-ml-engineer",
        "name": "Data Scientist/ML Engineer",
        "topics": [
            "Statistics",
            "Feature Engineering",
            "Machine Learning",
            "Model Evaluation",
            "Deployment",
            "Data Pipelines",
        ],
    },
    {
        "id": "devops-engineer",
        "name": "DevOps Engineer",
        "topics": [
            "Linux",
            "Networking",
            "Containers",
            "CI/CD",
            "Cloud Infrastructure",
            "Monitoring",
        ],
    },
    {
        "id": "java-developer",
        "name": "Java Developer",
        "topics": [
            "Core Java",
            "Object-Oriented Design",
            "Collections",
            "Concurrency",
            "Spring",
            "Testing",
        ],
    },
)


def seed_roles(db: Session) -> None:
    """Insert or update the seeded roles, then commit the transaction."""
    for role_data in ROLE_CATALOG:
        role_id = role_data["id"]
        role = db.get(Role, role_id)
        if role is None:
            role = Role(
                id=role_id,
                name=role_data["name"],
                topics=role_data["topics"],
            )
            db.add(role)
        else:
            role.name = role_data["name"]
            role.topics = role_data["topics"]
    db.commit()


def main() -> None:
    """Seed roles into the database configured by application settings."""
    with SessionLocal() as db:
        seed_roles(db)


if __name__ == "__main__":
    main()
