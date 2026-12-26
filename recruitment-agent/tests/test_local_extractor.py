from services.rule_based_extractor import extract_requirements_rule_based


def test_local_extractor_handles_sample_jd():
    jd = """We are hiring a Backend Developer.
Requirements:
- 3+ years of professional experience.
- Node.js and SQL are mandatory.
- Experience developing REST APIs is required.
Preferred:
- AWS
- Docker
Responsibilities:
- Develop backend services.
"""
    result = extract_requirements_rule_based(jd)
    assert result.minimum_years_experience == 3.0
    assert result.experience_requirement == "mandatory"
    must = {x.name for x in result.must_have_skills}
    nice = {x.name for x in result.nice_to_have_skills}
    assert "Node.js" in must
    assert "SQL" in must
    assert "REST API development" in must
    assert "AWS" in nice
    assert "Docker" in nice


def test_local_extractor_handles_natural_language_search():
    result = extract_requirements_rule_based(
        "Find me candidates with React and 3+ years experience"
    )
    assert result.minimum_years_experience == 3.0
    assert result.experience_requirement == "mandatory"
    assert any(item.name == "React" for item in result.must_have_skills)
