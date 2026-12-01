"""Schemas for private resume profiles and API responses."""

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.common import UTCDateTime


def _validate_non_empty_string(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("Text must not be empty")
    return normalized


def _trim_string(value: str) -> str:
    return value.strip()


def _validate_string_list(values: list[str]) -> list[str]:
    normalized = [_validate_non_empty_string(value) for value in values]
    return normalized


class ResumeProject(BaseModel):
    """A project extracted from a resume."""

    name: str
    description: str
    tech_stack: list[str]

    _name_not_empty = field_validator("name")(_validate_non_empty_string)
    _description_trimmed = field_validator("description")(_trim_string)
    _tech_stack_not_empty = field_validator("tech_stack")(_validate_string_list)


class ResumeExperience(BaseModel):
    """A work experience entry extracted from a resume."""

    company: str
    role: str
    duration: str
    highlights: list[str]

    _company_trimmed = field_validator("company")(_trim_string)
    _role_trimmed = field_validator("role")(_trim_string)
    _duration_trimmed = field_validator("duration")(_trim_string)
    _highlights_not_empty = field_validator("highlights")(_validate_string_list)


class ResumeProfile(BaseModel):
    """Validated, structured profile generated from extracted resume text."""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str
    summary: str
    skills: list[str]
    projects: list[ResumeProject]
    experience: list[ResumeExperience]
    education: list[str]

    _name_trimmed = field_validator("name")(_trim_string)
    _summary_trimmed = field_validator("summary")(_trim_string)
    _skills_not_empty = field_validator("skills")(_validate_string_list)
    _education_not_empty = field_validator("education")(_validate_string_list)


class ResumeOut(BaseModel):
    """Public resume metadata and parsed profile; never exposes file or raw text."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    parsed_profile: ResumeProfile | None
    is_active: bool
    created_at: UTCDateTime
