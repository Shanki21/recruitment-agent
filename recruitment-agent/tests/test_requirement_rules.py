
from models.schemas import JobRequirements

from services.requirement_extractor import (
    _postprocess_requirements
)

from services.requirement_extractor import _get_section_lines

def test_technical_skills_are_not_formal_qualifications():

    requirements = make_requirements().model_copy(
        update={
            "preferred_qualifications": [
                "AWS",
                "Docker",
                "Redis"
            ]
        }
    )

    result = _postprocess_requirements(
        requirements,
        SAMPLE_JD
    )

    assert result.preferred_qualifications == []


def test_required_skills_remain_after_qualification_cleanup():

    result = _postprocess_requirements(
        make_requirements().model_copy(
            update={
                "preferred_qualifications": ["AWS"]
            }
        ),
        SAMPLE_JD
    )

    preferred_names = [
        skill.name
        for skill in result.nice_to_have_skills
    ]

    assert "AWS" in preferred_names

def test_experience_number_is_not_removed():

    lines = _get_section_lines(
        """
        Requirements:
        - 3+ years of professional experience.
        """
    )

    experience_line = lines[0]

    assert "3+ years" in experience_line[0]
    assert experience_line[1] == "required"

def make_requirements():

    return JobRequirements(
        job_title="Backend Developer",
        seniority_level="mid",

        minimum_years_experience=3,
        experience_requirement="not_specified",

        must_have_skills=[
            {
                "name": "Node.js",
                "evidence": "Strong knowledge of Node.js"
            },
            {
                "name": "JavaScript",
                "evidence": "JavaScript and SQL are mandatory"
            }
        ],

        nice_to_have_skills=[
            {
                "name": "AWS",
                "evidence": "AWS is preferred"
            }
        ],

        required_qualifications=[],
        preferred_qualifications=[],
        responsibilities=[],
        domain_experience=[],
        other_job_related_constraints=[],
        ambiguities=[
            "REST API requirement is unclear"
        ]
    )


SAMPLE_JD = """
We are hiring a Backend Developer.

Requirements:
- 3+ years of professional experience.
- Strong knowledge of Node.js.
- JavaScript and SQL are mandatory.
- Experience developing REST APIs is required.

Preferred:
- AWS
- Docker
- Redis

Responsibilities:
- Develop scalable backend services.
- Design and maintain REST APIs.
- Optimize database performance.
"""


def test_experience_is_correctly_classified():

    result = _postprocess_requirements(
        make_requirements(),
        SAMPLE_JD
    )

    assert result.minimum_years_experience == 3.0

    assert result.experience_requirement == "mandatory"


def test_rest_api_is_mandatory():

    result = _postprocess_requirements(
        make_requirements(),
        SAMPLE_JD
    )

    names = [
        skill.name
        for skill in result.must_have_skills
    ]

    assert "REST API development" in names


def test_preferred_skills_remain_optional():

    result = _postprocess_requirements(
        make_requirements(),
        SAMPLE_JD
    )

    nice_to_have = [
        skill.name
        for skill in result.nice_to_have_skills
    ]

    assert "AWS" in nice_to_have
    assert "Docker" in nice_to_have
    assert "Redis" in nice_to_have


def test_seniority_is_not_guessed():

    result = _postprocess_requirements(
        make_requirements(),
        SAMPLE_JD
    )

    assert result.seniority_level == "not_specified"


def test_false_rest_api_ambiguity_is_removed():

    result = _postprocess_requirements(
        make_requirements(),
        SAMPLE_JD
    )

    assert not any(
        "rest api" in ambiguity.lower()
        for ambiguity in result.ambiguities
    )
