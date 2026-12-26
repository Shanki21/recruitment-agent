from models.schemas import JobRequirements, SkillRequirement
from matching_agent import build_graph, invoke_agent


def _requirements(_jd):
    return JobRequirements(
        job_title="Backend Developer",
        seniority_level="not_specified",
        minimum_years_experience=3,
        experience_requirement="mandatory",
        must_have_skills=[SkillRequirement(name="Node.js", evidence="Node.js required")],
        nice_to_have_skills=[SkillRequirement(name="AWS", evidence="AWS preferred")],
        required_qualifications=[],
        preferred_qualifications=[],
        responsibilities=["Develop backend services"],
        domain_experience=[],
        other_job_related_constraints=[],
        ambiguities=[],
    )


def _profiles():
    first = "Backend Developer with 4 years of professional experience. Node.js. AWS. Developed backend services."
    second = "Backend Developer with 2 years of professional experience. Node.js."
    return [
        {
            "candidate_id": "candidate_001",
            "candidate_name": "Synthetic Candidate 001",
            "source_files": ["candidate_001.txt"],
            "chunk_count": 1,
            "resume_text": first,
            "evidence_chunks": [{
                "chunk_id": "candidate_001:0", "content": first,
                "metadata": {"candidate_id": "candidate_001", "heading_path": "Summary", "source_file": "candidate_001.txt"}
            }],
        },
        {
            "candidate_id": "candidate_002",
            "candidate_name": "Synthetic Candidate 002",
            "source_files": ["candidate_002.txt"],
            "chunk_count": 1,
            "resume_text": second,
            "evidence_chunks": [{
                "chunk_id": "candidate_002:0", "content": second,
                "metadata": {"candidate_id": "candidate_002", "heading_path": "Summary", "source_file": "candidate_002.txt"}
            }],
        },
    ]


def test_recruitment_graph_runs_with_injected_dependencies(tmp_path):
    agent, connection = build_graph(
        db_path=tmp_path / "test_checkpoints.sqlite",
        requirement_extractor=_requirements,
        profile_loader=_profiles,
        reports_dir=tmp_path / "reports",
    )
    thread = "smoke-test-thread"
    try:
        result = invoke_agent(
            agent,
            "Find Backend Developer candidates with Node.js and 3+ years",
            thread,
        )
        assert result["workflow_status"] == "awaiting_human_feedback"
        assert result["requirements"]["job_title"] == "Backend Developer"
        assert len(result["candidate_shortlist"]) == 2
        assert "Candidate shortlist" in result["response"]
        assert result["report_path"]

        compared = invoke_agent(agent, "Compare the top 2 candidates", thread)
        assert "Candidate Comparison" in compared["response"]

        refined = invoke_agent(agent, "Make AWS mandatory and rerank", thread)
        assert any(x["name"] == "AWS" for x in refined["requirements"]["must_have_skills"])

        questions = invoke_agent(agent, "Generate interview questions for candidate_001", thread)
        assert questions["interview_questions"]["total_questions"] > 0

        explanation = invoke_agent(agent, "Why did candidate_001 rank higher than candidate_002?", thread)
        assert "Ranking explanation" in explanation["response"]

        accepted = invoke_agent(agent, "Accept", thread)
        assert accepted["recruiter_feedback"] == "accepted_current_shortlist"
    finally:
        connection.close()
