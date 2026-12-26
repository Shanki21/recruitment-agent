
from services.report_generator import generate_candidate_report
from tools.comparison_tools import compare_candidates
from tools.interview_tools import generate_interview_questions


def make_candidate(
    candidate_id,
    name,
    score,
    rank
):

    return {
        "candidate_id": candidate_id,
        "candidate_name": name,
        "match_score": score,
        "rank": rank,
        "screening_signal": "strong_evidence_match",

        "strengths": [
            "Node.js evidence found."
        ],

        "areas_to_verify": [
            "SQL is not verified in the resume."
        ],

        "component_scores": {
            "must_have_skills": {
                "weight": 40,
                "earned_points": 30,
                "skills": [
                    {
                        "skill": "Node.js",
                        "status": "evidenced",
                        "evidence": {
                            "text": "Used Node.js."
                        },
                        "related_evidence": None
                    }
                ]
            },
            "experience": {
                "active": True,
                "weight": 25,
                "earned_points": 25,
                "status": "meets_stated_requirement",
                "claimed_years": 4,
                "required_years": 3
            }
        }
    }


def make_profile(candidate_id):

    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate_id,
        "source_files": [f"{candidate_id}.txt"],
        "chunk_count": 1,
        "resume_text": "Backend Developer with Node.js.",
        "evidence_chunks": []
    }


def test_candidate_report_generation(tmp_path):

    candidate = make_candidate(
        "candidate_001",
        "Candidate 001",
        85,
        1
    )

    profile = make_profile("candidate_001")

    result = generate_candidate_report(
        "candidate_001",
        [candidate],
        [profile],
        output_dir=str(tmp_path)
    )

    assert result["match_score"] == 85

    assert "Candidate Match Report" in result["report"]

    assert "Candidate Strengths" in result["report"]

    assert tmp_path.joinpath(
        "candidate_candidate_001_report.md"
    ).exists()


def test_candidate_comparison():

    candidates = [
        make_candidate(
            "candidate_001",
            "Candidate 001",
            85,
            1
        ),
        make_candidate(
            "candidate_002",
            "Candidate 002",
            65,
            2
        )
    ]

    result = compare_candidates(
        ["candidate_001", "candidate_002"],
        candidates
    )

    assert len(result["candidates"]) == 2

    assert result["candidates"][0]["rank"] == 1

    assert "85" in result["comparison_report"]

    assert "65" in result["comparison_report"]


def test_interview_question_generation():

    candidate = make_candidate(
        "candidate_001",
        "Candidate 001",
        85,
        1
    )

    requirements = {
        "minimum_years_experience": 3,
        "must_have_skills": [
            {"name": "Node.js"},
            {"name": "SQL"}
        ],
        "nice_to_have_skills": [],
        "responsibilities": [],
        "required_qualifications": [],
        "preferred_qualifications": []
    }

    result = generate_interview_questions(
        "candidate_001",
        [candidate],
        requirements,
        max_questions=5
    )

    assert result["candidate_id"] == "candidate_001"

    assert result["total_questions"] > 0

    assert result["total_questions"] <= 5

    assert all(
        "question" in item
        for item in result["questions"]
    )
