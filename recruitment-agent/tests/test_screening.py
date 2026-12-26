from services.candidate_analyzer import run_multi_round_screening


def _profile(candidate_id, years, has_node=True):
    skills = "Node.js" if has_node else "Python"
    resume = f"Backend Developer with {years} years of professional experience. {skills}."
    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate_id,
        "resume_text": resume,
        "source_files": [candidate_id + ".txt"],
        "chunk_count": 1,
        "evidence_chunks": [{
            "content": resume,
            "metadata": {"heading_path": "Resume", "source_file": candidate_id + ".txt"}
        }],
    }


def test_three_round_screening_returns_top_ten_and_decisions():
    req = {
        "must_have_skills": [{"name": "Node.js", "evidence": "required"}],
        "nice_to_have_skills": [],
        "minimum_years_experience": 3,
        "experience_requirement": "mandatory",
        "responsibilities": [],
        "required_qualifications": [],
        "preferred_qualifications": [],
    }
    profiles = [_profile(f"candidate_{i:03d}", 4 + (i % 3), i % 2 == 0) for i in range(1, 13)]
    result = run_multi_round_screening(profiles, req, top_k=10)
    assert result["round_1"]["total_candidates"] == 12
    assert result["round_1"]["shortlist_size"] == 10
    assert len(result["round_2"]["analyzed_candidates"]) == 10
    assert len(result["round_3"]["recommendations"]) == 10
    assert result["round_3"]["human_review_required"] is True
