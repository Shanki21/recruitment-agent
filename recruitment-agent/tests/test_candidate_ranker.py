from models.schemas import (
    JobRequirements,
    SkillRequirement
)

from services.candidate_ranker import (
    rank_candidates,
    score_candidate
)


def make_requirements():

    return JobRequirements(
        job_title="Backend Developer",
        seniority_level="not_specified",

        minimum_years_experience=3,
        experience_requirement="mandatory",

        must_have_skills=[
            SkillRequirement(
                name="Node.js",
                evidence="Node.js required"
            ),
            SkillRequirement(
                name="JavaScript",
                evidence="JavaScript required"
            ),
            SkillRequirement(
                name="SQL",
                evidence="SQL required"
            ),
            SkillRequirement(
                name="REST API development",
                evidence="REST APIs required"
            )
        ],

        nice_to_have_skills=[
            SkillRequirement(
                name="AWS",
                evidence="AWS preferred"
            ),
            SkillRequirement(
                name="Redis",
                evidence="Redis preferred"
            )
        ],

        required_qualifications=[],
        preferred_qualifications=[],

        responsibilities=[
            "Develop scalable backend services",
            "Optimize database performance"
        ],

        domain_experience=[],
        other_job_related_constraints=[],
        ambiguities=[]
    )


def make_candidate(
    candidate_id,
    resume_text
):

    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate_id,
        "resume_text": resume_text,

        "evidence_chunks": [
            {
                "content": resume_text,
                "metadata": {
                    "heading_path": "Resume",
                    "source_file": f"{candidate_id}.txt"
                }
            }
        ]
    }


def test_candidate_scoring():

    requirements = make_requirements()

    candidate = make_candidate(
        "candidate_001",
        """
        Backend Developer with 4 years of experience.

        Technical Skills:
        Node.js
        JavaScript
        SQL
        REST APIs
        AWS

        Experience:
        Developed scalable backend services.
        Optimized PostgreSQL queries.
        """
    )

    result = score_candidate(
        candidate,
        requirements
    )

    assert result["candidate_id"] == "candidate_001"

    assert result["match_score"] > 0

    assert result["screening_signal"] == (
        "strong_evidence_match"
    )

    assert result["evidence_based"] is True


def test_missing_skill_is_not_verified():

    requirements = make_requirements()

    candidate = make_candidate(
        "candidate_002",
        """
        Backend Developer with 2 years of experience.

        Skills:
        Node.js
        JavaScript
        SQL
        REST APIs
        """
    )

    result = score_candidate(
        candidate,
        requirements
    )

    preferred = result["component_scores"][
        "nice_to_have_skills"
    ]

    redis = next(
        item
        for item in preferred["skills"]
        if item["skill"] == "Redis"
    )

    assert redis["status"] == "not_verified"

    assert result["component_scores"][
        "experience"
    ]["status"] == "below_stated_requirement"


def test_candidates_are_ranked_by_match_score():

    requirements = make_requirements()

    candidate_1 = make_candidate(
        "candidate_001",
        """
        Backend Developer with 4 years of experience.
        Node.js JavaScript SQL REST APIs AWS Redis.
        Developed scalable backend services.
        """
    )

    candidate_2 = make_candidate(
        "candidate_002",
        """
        Backend Developer with 1 year of experience.
        Node.js.
        """
    )

    ranked = rank_candidates(
        [candidate_2, candidate_1],
        requirements
    )

    assert ranked[0]["candidate_id"] == "candidate_001"

    assert ranked[0]["rank"] == 1

    assert ranked[1]["rank"] == 2