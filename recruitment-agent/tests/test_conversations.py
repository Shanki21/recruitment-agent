from matching_agent import classify_intent, apply_requirement_refinement


def _requirements():
    return {
        "job_title": "Backend Developer",
        "minimum_years_experience": 3.0,
        "experience_requirement": "mandatory",
        "must_have_skills": [{"name": "Node.js", "evidence": "required"}],
        "nice_to_have_skills": [{"name": "AWS", "evidence": "preferred"}],
        "required_qualifications": [],
        "preferred_qualifications": [],
        "responsibilities": [],
        "domain_experience": [],
        "other_job_related_constraints": [],
        "ambiguities": [],
    }


def test_flow_new_search():
    assert classify_intent("Find React developers with 3 years") == "search"


def test_flow_compare_top_three():
    assert classify_intent("Compare the top 3 matches", True) == "compare"


def test_flow_explain_ranking():
    assert classify_intent("Why did candidate_001 rank higher?", True) == "explain"


def test_flow_generate_interview_questions():
    assert classify_intent("Generate interview questions for candidate_001", True) == "interview"


def test_flow_refine_requirements():
    assert classify_intent("Make AWS mandatory and rerank", True) == "refine"


def test_refinement_moves_preferred_skill_to_mandatory():
    updated = apply_requirement_refinement(_requirements(), "Make AWS mandatory")
    assert any(item["name"] == "AWS" for item in updated["must_have_skills"])
    assert not any(item["name"] == "AWS" for item in updated["nice_to_have_skills"])


def test_refinement_updates_experience():
    updated = apply_requirement_refinement(_requirements(), "Set minimum 5 years of experience")
    assert updated["minimum_years_experience"] == 5.0
    assert updated["experience_requirement"] == "mandatory"
