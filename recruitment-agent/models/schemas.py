
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SkillRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    evidence: str = Field(min_length=1)

    @field_validator("name", "evidence")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Text field cannot be empty.")

        return value


class JobRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_title: str

    seniority_level: str

    minimum_years_experience: float | None

    experience_requirement: Literal[
        "mandatory",
        "preferred",
        "not_specified"
    ]

    must_have_skills: list[SkillRequirement]

    nice_to_have_skills: list[SkillRequirement]

    required_qualifications: list[str]

    preferred_qualifications: list[str]

    responsibilities: list[str]

    domain_experience: list[str]

    other_job_related_constraints: list[str]

    ambiguities: list[str]
