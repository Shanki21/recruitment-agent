
import re

from models.schemas import (
    JobRequirements,
    SkillRequirement
)


SKILLS = {
    "Node.js": r"\bnode(?:\.|\s)?js\b|\bnodejs\b",
    "JavaScript": r"\bjavascript\b",
    "TypeScript": r"\btypescript\b",
    "React": r"\breact(?:\.js)?\b",
    "Python": r"\bpython\b",
    "Java": r"\bjava\b",
    "Spring Boot": r"\bspring\s*boot\b",
    "SQL": r"\bsql\b",
    "REST API development": r"\brest(?:ful)?\s+apis?\b",
    "AWS": r"\baws\b",
    "Docker": r"\bdocker\b",
    "Redis": r"\bredis\b",
    "MongoDB": r"\bmongodb\b",
    "PostgreSQL": r"\bpostgres(?:ql)?\b",
    "Kafka": r"\bkafka\b",
    "Git": r"\bgit\b",
}


def extract_requirements_rule_based(
    jd: str
) -> JobRequirements:

    if not jd or not jd.strip():
        raise ValueError("JD cannot be empty.")

    lines = []
    current_section = "neutral"

    for raw_line in jd.splitlines():

        line = re.sub(
            r"^\s*(?:[-*•]\s*|\d+[.)]\s*)",
            "",
            raw_line
        ).strip()

        if not line:
            continue

        heading = line.rstrip(":").lower()

        if heading in {
            "requirements",
            "requirement",
            "must have",
            "mandatory",
            "required skills"
        }:
            current_section = "required"
            continue

        if heading in {
            "preferred",
            "nice to have",
            "nice-to-have",
            "bonus skills"
        }:
            current_section = "preferred"
            continue

        if heading in {
            "responsibilities",
            "duties",
            "what you will do"
        }:
            current_section = "responsibilities"
            continue

        if heading in {
            "qualifications",
            "education",
            "certifications"
        }:
            current_section = "qualifications"
            continue

        if re.search(
            r"\b(preferred|nice to have|optional|bonus)\b",
            line,
            re.I
        ):
            section = "preferred"

        elif re.search(
            r"\b(required|mandatory|must have|essential)\b",
            line,
            re.I
        ):
            section = "required"

        else:
            section = current_section

        lines.append((line, section))

    # Job title
    job_title = "Not specified"

    title_match = re.search(
        r"(?:hiring|looking for|seeking)\s+"
        r"(?:a|an)?\s*"
        r"([A-Za-z][A-Za-z0-9 .+#/-]{1,50}?)"
        r"(?:\s+(?:with|who|to)\b|[.,;:\n]|$)",
        jd,
        re.I
    )

    if title_match:
        job_title = title_match.group(1).strip()

    # Seniority
    seniority = "not_specified"

    seniority_patterns = {
        "junior": r"\bjunior\b",
        "mid": r"\bmid[- ]level\b",
        "senior": r"\bsenior\b",
        "lead": r"\blead\b",
        "principal": r"\bprincipal\b"
    }

    for level, pattern in seniority_patterns.items():

        if re.search(pattern, jd, re.I):
            seniority = level
            break

    # Experience
    years = None
    experience_type = "not_specified"

    for line, section in lines:

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*\+?\s*"
            r"(?:years?|yrs?)",
            line,
            re.I
        )

        if not match:
            continue

        detected_years = float(match.group(1))

        if section == "neutral":
            # A recruiter query such as "Find React candidates with 3+ years"
            # expresses a search constraint, so treat it as mandatory.
            section = "required"

        if section == "required":
            years = detected_years
            experience_type = "mandatory"
            break

        if section == "preferred" and years is None:
            years = detected_years
            experience_type = "preferred"

    # Skills
    must_have = []
    nice_to_have = []

    for line, section in lines:

        # In an unstructured conversational search, named skills are
        # treated as requested criteria unless marked as preferred.
        if section == "neutral":
            line_has_skill = any(
                re.search(pattern, line, re.I)
                for pattern in SKILLS.values()
            )
            if not line_has_skill:
                continue
            section = "required"

        if section not in {"required", "preferred"}:
            continue

        for skill_name, pattern in SKILLS.items():

            if re.search(pattern, line, re.I):

                target = (
                    must_have
                    if section == "required"
                    else nice_to_have
                )

                if not any(
                    item.name == skill_name
                    for item in target
                ):
                    target.append(
                        SkillRequirement(
                            name=skill_name,
                            evidence=line
                        )
                    )

    # Responsibilities
    responsibilities = [
        line
        for line, section in lines
        if section == "responsibilities"
    ]

    # Formal qualifications
    qualifications = [
        line
        for line, section in lines
        if section == "qualifications"
        and re.search(
            r"\b(degree|bachelor|master|"
            r"certification|certified|license)\b",
            line,
            re.I
        )
    ]

    return JobRequirements(
        job_title=job_title,
        seniority_level=seniority,
        minimum_years_experience=years,
        experience_requirement=experience_type,
        must_have_skills=must_have,
        nice_to_have_skills=nice_to_have,
        required_qualifications=qualifications,
        preferred_qualifications=[],
        responsibilities=responsibilities,
        domain_experience=[],
        other_job_related_constraints=[],
        ambiguities=[
            "Rule-based extraction used because the LLM "
            "provider was unavailable. Review the extracted "
            "requirements before ranking candidates."
        ]
    )


if __name__ == "__main__":

    sample_jd = """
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

    result = extract_requirements_rule_based(sample_jd)

    print(result.model_dump_json(indent=4))
