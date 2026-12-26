
import re
from typing import Any


# --------------------------------------------------
# 1. SCORING WEIGHTS
# --------------------------------------------------

WEIGHTS = {
    "must_have_skills": 40.0,
    "experience": 25.0,
    "nice_to_have_skills": 15.0,
    "responsibilities": 15.0,
    "qualifications": 5.0,
}


# --------------------------------------------------
# 2. SKILL ALIASES
# --------------------------------------------------

SKILL_ALIASES = {
    "node js": ("node js", "nodejs"),
    "nodejs": ("node js", "nodejs"),
    "javascript": ("javascript",),
    "rest api": (
        "rest api",
        "rest apis",
        "restful api",
        "restful apis",
    ),
    "rest apis": (
        "rest api",
        "rest apis",
        "restful api",
        "restful apis",
    ),
    "rest api development": (
        "rest api development",
        "rest api",
        "rest apis",
        "restful api",
        "restful apis",
    ),
    "postgresql": ("postgresql", "postgres"),
    "postgres": ("postgresql", "postgres"),
}


# Related technologies are not treated as exact skill matches.
RELATED_SKILL_PATTERNS = {
    "sql": re.compile(
        r"\b(postgresql|postgres|mysql|mariadb|"
        r"sqlite|sql server)\b",
        re.IGNORECASE
    )
}


STOPWORDS = {
    "a", "an", "and", "the", "to", "of", "for",
    "with", "in", "on", "using", "used", "their",
    "is", "are", "be", "this", "that", "as"
}


# --------------------------------------------------
# 3. TEXT NORMALIZATION
# --------------------------------------------------

def normalize_phrase(text: str) -> str:
    """Normalize text for comparisons."""

    return " ".join(
        re.findall(r"[a-z0-9]+", text.lower())
    )


def normalize_token(token: str) -> str:
    """Apply basic suffix normalization."""

    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"

    if token.endswith("ing") and len(token) > 5:
        return token[:-3]

    if token.endswith("ed") and len(token) > 4:
        token = token[:-2]

        if token.endswith(("iz", "at")):
            token += "e"

        return token

    if token.endswith("s") and len(token) > 3:
        return token[:-1]

    return token


def meaningful_tokens(text: str) -> set[str]:
    """Extract meaningful words for responsibility matching."""

    tokens = {
        normalize_token(token)
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS and len(token) > 2
    }

    # PostgreSQL and other database technologies
    # provide related database evidence.
    database_keywords = {
        "postgresql",
        "postgres",
        "mysql",
        "mariadb",
        "sqlite",
        "sqlserver"
    }

    if tokens & database_keywords:
        tokens.add("database")

    return tokens


def contains_phrase(text: str, phrase: str) -> bool:
    """Check whether a normalized phrase occurs as a complete phrase."""

    normalized_text = f" {normalize_phrase(text)} "
    normalized_phrase = f" {normalize_phrase(phrase)} "

    return normalized_phrase in normalized_text


def skill_aliases(skill_name: str) -> list[str]:
    """Return accepted variations of a skill name."""

    normalized = normalize_phrase(skill_name)

    aliases = SKILL_ALIASES.get(
        normalized,
        (normalized,)
    )

    return list(dict.fromkeys([normalized, *aliases]))


# --------------------------------------------------
# 4. RESUME EVIDENCE
# --------------------------------------------------

def get_resume_chunks(
    profile: dict[str, Any]
) -> list[dict[str, Any]]:
    """Get individual resume chunks from a candidate profile."""

    return profile.get("evidence_chunks", [])


def get_skill_evidence(
    profile: dict[str, Any],
    skill_name: str
) -> dict[str, Any] | None:
    """Find explicit evidence for a skill in a resume."""

    aliases = skill_aliases(skill_name)

    for chunk in get_resume_chunks(profile):

        content = chunk.get("content", "")
        metadata = chunk.get("metadata", {})

        for line in content.splitlines():

            for alias in aliases:

                if contains_phrase(line, alias):

                    return {
                        "text": line.strip(),
                        "section": metadata.get(
                            "heading_path", "Overview"
                        ),
                        "source_file": metadata.get(
                            "source_file", ""
                        )
                    }

    # Fallback to combined resume text.
    resume_text = profile.get("resume_text", "")

    for line in resume_text.splitlines():

        for alias in aliases:

            if contains_phrase(line, alias):

                return {
                    "text": line.strip(),
                    "section": "Resume",
                    "source_file": ""
                }

    return None


def get_related_skill_evidence(
    profile: dict[str, Any],
    skill_name: str
) -> dict[str, Any] | None:
    """
    Find related technology evidence.

    Example:
    PostgreSQL is related evidence for SQL,
    but is not treated as an explicit SQL mention.
    """

    normalized = normalize_phrase(skill_name)

    pattern = RELATED_SKILL_PATTERNS.get(normalized)

    if pattern is None:
        return None

    for chunk in get_resume_chunks(profile):

        metadata = chunk.get("metadata", {})

        for line in chunk.get("content", "").splitlines():

            if pattern.search(line):

                return {
                    "text": line.strip(),
                    "section": metadata.get(
                        "heading_path", "Overview"
                    ),
                    "source_file": metadata.get(
                        "source_file", ""
                    )
                }

    # Fallback to combined resume text.
    for line in profile.get("resume_text", "").splitlines():

        if pattern.search(line):

            return {
                "text": line.strip(),
                "section": "Resume",
                "source_file": ""
            }

    return None


# --------------------------------------------------
# 5. SKILL EVALUATION
# --------------------------------------------------

def evaluate_skill_group(
    profile: dict[str, Any],
    skills: list[dict[str, Any]],
    weight: float
) -> dict[str, Any]:
    """
    Evaluate mandatory or preferred skills.

    Status:
    - evidenced
    - related_evidence
    - not_verified

    Related evidence receives partial credit.
    """

    evaluated = []

    full_matches = 0
    related_matches = 0

    earned_units = 0.0

    for skill in skills:

        name = skill["name"]

        evidence = get_skill_evidence(
            profile,
            name
        )

        related_evidence = None

        if evidence:

            status = "evidenced"

            full_matches += 1
            earned_units += 1.0

        else:

            related_evidence = get_related_skill_evidence(
                profile,
                name
            )

            if related_evidence:

                status = "related_evidence"

                related_matches += 1
                earned_units += 0.5

            else:

                status = "not_verified"

        evaluated.append({
            "skill": name,
            "status": status,
            "evidence": evidence,
            "related_evidence": related_evidence
        })

    total = len(skills)

    earned_points = (
        earned_units / total * weight
        if total else 0.0
    )

    return {
        "weight": weight,
        "earned_points": round(earned_points, 2),
        "matched_count": full_matches,
        "related_count": related_matches,
        "total_count": total,
        "skills": evaluated
    }


# --------------------------------------------------
# 6. RESPONSIBILITY EVALUATION
# --------------------------------------------------

def find_responsibility_evidence(
    profile: dict[str, Any],
    responsibility: str
) -> dict[str, Any] | None:
    """Find resume lines related to a job responsibility."""

    required_tokens = meaningful_tokens(responsibility)

    if not required_tokens:
        return None

    best_match = None
    best_coverage = 0.0

    chunks = get_resume_chunks(profile)

    # If no chunks exist, use combined resume text.
    if not chunks:
        chunks = [{
            "content": profile.get("resume_text", ""),
            "metadata": {}
        }]

    for chunk in chunks:

        metadata = chunk.get("metadata", {})

        for line in chunk.get("content", "").splitlines():

            candidate_tokens = meaningful_tokens(line)

            overlap = required_tokens & candidate_tokens

            coverage = (
                len(overlap) / len(required_tokens)
            )

            if coverage > best_coverage:

                best_coverage = coverage

                best_match = {
                    "text": line.strip(),
                    "section": metadata.get(
                        "heading_path", "Overview"
                    ),
                    "source_file": metadata.get(
                        "source_file", ""
                    ),
                    "coverage": round(coverage, 2)
                }

    if best_coverage >= 0.40:
        return best_match

    return None


def evaluate_responsibilities(
    profile: dict[str, Any],
    responsibilities: list[str],
    weight: float
) -> dict[str, Any]:

    evaluated = []
    matched_count = 0

    for responsibility in responsibilities:

        evidence = find_responsibility_evidence(
            profile,
            responsibility
        )

        status = (
            "evidenced"
            if evidence
            else "not_verified"
        )

        if evidence:
            matched_count += 1

        evaluated.append({
            "responsibility": responsibility,
            "status": status,
            "evidence": evidence
        })

    total = len(responsibilities)

    earned_points = (
        matched_count / total * weight
        if total else 0.0
    )

    return {
        "weight": weight,
        "earned_points": round(earned_points, 2),
        "matched_count": matched_count,
        "total_count": total,
        "items": evaluated
    }


# --------------------------------------------------
# 7. EXPERIENCE EVALUATION
# --------------------------------------------------

def extract_claimed_experience(
    resume_text: str
) -> float | None:
    """Extract explicitly stated experience duration."""

    patterns = [
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)"
        r"\s*(?:of\s+)?(?:professional\s+|relevant\s+)?experience",

        r"experience\s*(?:of|:)?\s*"
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)"
    ]

    found = []

    for pattern in patterns:

        matches = re.findall(
            pattern,
            resume_text,
            flags=re.IGNORECASE
        )

        found.extend(
            float(value)
            for value in matches
        )

    if not found:
        return None

    return max(found)


def evaluate_experience(
    profile: dict[str, Any],
    requirements: dict[str, Any]
) -> dict[str, Any]:

    required_years = requirements.get(
        "minimum_years_experience"
    )

    experience_type = requirements.get(
        "experience_requirement",
        "not_specified"
    )

    resume_text = profile.get("resume_text", "")

    claimed_years = extract_claimed_experience(
        resume_text
    )

    if required_years is None or experience_type == "not_specified":

        return {
            "active": False,
            "status": "not_required",
            "claimed_years": claimed_years,
            "required_years": required_years,
            "earned_points": 0.0,
            "weight": 0.0
        }

    weight = (
        WEIGHTS["experience"]
        if experience_type == "mandatory"
        else 10.0
    )

    if claimed_years is None:

        status = "not_verified"
        earned_points = 0.0

    elif claimed_years >= required_years:

        status = "meets_stated_requirement"
        earned_points = weight

    else:

        status = "below_stated_requirement"

        earned_points = (
            claimed_years / required_years * weight
            if required_years > 0 else 0.0
        )

    return {
        "active": True,
        "status": status,
        "claimed_years": claimed_years,
        "required_years": required_years,
        "earned_points": round(earned_points, 2),
        "weight": weight
    }


# --------------------------------------------------
# 8. QUALIFICATION EVALUATION
# --------------------------------------------------

def evaluate_qualifications(
    profile: dict[str, Any],
    requirements: dict[str, Any],
    weight: float
) -> dict[str, Any]:

    qualifications = [
        {
            "name": name,
            "type": "required"
        }
        for name in requirements.get(
            "required_qualifications", []
        )
    ]

    qualifications.extend([
        {
            "name": name,
            "type": "preferred"
        }
        for name in requirements.get(
            "preferred_qualifications", []
        )
    ])

    evaluated = []
    matched_count = 0

    chunks = get_resume_chunks(profile)

    if not chunks:
        chunks = [{
            "content": profile.get("resume_text", ""),
            "metadata": {}
        }]

    for qualification in qualifications:

        name = qualification["name"]

        evidence = None
        required_tokens = meaningful_tokens(name)

        for chunk in chunks:

            metadata = chunk.get("metadata", {})

            for line in chunk.get("content", "").splitlines():

                candidate_tokens = meaningful_tokens(line)

                coverage = (
                    len(required_tokens & candidate_tokens)
                    / len(required_tokens)
                    if required_tokens else 0.0
                )

                if coverage >= 0.60:

                    evidence = {
                        "text": line.strip(),
                        "section": metadata.get(
                            "heading_path", "Overview"
                        ),
                        "source_file": metadata.get(
                            "source_file", ""
                        ),
                        "coverage": round(coverage, 2)
                    }

                    break

            if evidence:
                break

        if evidence:
            matched_count += 1

        evaluated.append({
            "qualification": name,
            "type": qualification["type"],
            "status": (
                "evidenced"
                if evidence
                else "not_verified"
            ),
            "evidence": evidence
        })

    total = len(qualifications)

    earned_points = (
        matched_count / total * weight
        if total else 0.0
    )

    return {
        "weight": weight,
        "earned_points": round(earned_points, 2),
        "matched_count": matched_count,
        "total_count": total,
        "items": evaluated
    }


# --------------------------------------------------
# 9. COMPLETE CANDIDATE SCORING
# --------------------------------------------------

def score_candidate(
    profile: dict[str, Any],
    requirements: Any
) -> dict[str, Any]:
    """
    Calculate candidate match score and generate
    evidence-backed strengths and areas to verify.
    """

    # Accept either a Pydantic model or a dictionary.
    if hasattr(requirements, "model_dump"):
        requirements = requirements.model_dump()

    evaluations = {}

    active_weight = 0.0
    earned_total = 0.0

    must_have = requirements.get(
        "must_have_skills", []
    )

    nice_to_have = requirements.get(
        "nice_to_have_skills", []
    )

    responsibilities = requirements.get(
        "responsibilities", []
    )

    qualifications = (
        requirements.get("required_qualifications", [])
        + requirements.get("preferred_qualifications", [])
    )

    # 1. Mandatory skills.
    if must_have:

        evaluations["must_have_skills"] = (
            evaluate_skill_group(
                profile,
                must_have,
                WEIGHTS["must_have_skills"]
            )
        )

    # 2. Preferred skills.
    if nice_to_have:

        evaluations["nice_to_have_skills"] = (
            evaluate_skill_group(
                profile,
                nice_to_have,
                WEIGHTS["nice_to_have_skills"]
            )
        )

    # 3. Experience.
    experience = evaluate_experience(
        profile,
        requirements
    )

    if experience["active"]:
        evaluations["experience"] = experience

    # 4. Responsibilities.
    if responsibilities:

        evaluations["responsibilities"] = (
            evaluate_responsibilities(
                profile,
                responsibilities,
                WEIGHTS["responsibilities"]
            )
        )

    # 5. Qualifications.
    if qualifications:

        evaluations["qualifications"] = (
            evaluate_qualifications(
                profile,
                requirements,
                WEIGHTS["qualifications"]
            )
        )

    # Calculate total earned points and active weights.
    for component in evaluations.values():

        active_weight += component["weight"]

        earned_total += component["earned_points"]

    # Normalize only across criteria actually specified in the JD.
    overall_score = (
        earned_total / active_weight * 100
        if active_weight else 0.0
    )

    overall_score = round(overall_score, 2)

    # --------------------------------------------------
    # STRENGTHS AND AREAS TO VERIFY
    # --------------------------------------------------

    strengths = []
    areas_to_verify = []

    for category, evaluation in evaluations.items():

        # Updated skill evidence handling.
        if category in {
            "must_have_skills",
            "nice_to_have_skills"
        }:

            for item in evaluation["skills"]:

                if item["status"] == "evidenced":

                    strengths.append(
                        f"Explicit resume evidence found for "
                        f"{item['skill']}."
                    )

                elif item["status"] == "related_evidence":

                    related = item["related_evidence"]

                    strengths.append(
                        f"Related evidence for {item['skill']}: "
                        f"{related['text']}"
                    )

                    areas_to_verify.append(
                        f"Confirm explicit {item['skill']} experience."
                    )

                else:

                    areas_to_verify.append(
                        f"{item['skill']} is not verified in the resume."
                    )

        # Experience evidence handling.
        elif category == "experience":

            if experience["status"] == "meets_stated_requirement":

                strengths.append(
                    f"Resume explicitly claims "
                    f"{experience['claimed_years']} years of experience."
                )

            elif experience["status"] == "below_stated_requirement":

                areas_to_verify.append(
                    f"Resume claims {experience['claimed_years']} years, "
                    f"below the requested "
                    f"{experience['required_years']} years."
                )

            else:

                areas_to_verify.append(
                    "Required experience duration is not verified "
                    "in the resume."
                )

        # Responsibility and qualification evidence handling.
        else:

            for item in evaluation.get("items", []):

                description = item.get(
                    "responsibility",
                    item.get("qualification", "")
                )

                if item["status"] == "evidenced":

                    strengths.append(
                        f"Evidence found for: {description}."
                    )

                else:

                    areas_to_verify.append(
                        f"Not verified: {description}."
                    )

    # Remove duplicate messages while preserving order.
    strengths = list(dict.fromkeys(strengths))

    areas_to_verify = list(
        dict.fromkeys(areas_to_verify)
    )

    # --------------------------------------------------
    # SCREENING SIGNAL
    # --------------------------------------------------

    if overall_score >= 80:
        signal = "strong_evidence_match"

    elif overall_score >= 60:
        signal = "moderate_evidence_match"

    else:
        signal = "limited_evidence_match"

    return {
        "candidate_id": profile["candidate_id"],

        "candidate_name": profile.get(
            "candidate_name", "Unknown"
        ),

        "match_score": overall_score,

        "screening_signal": signal,

        "component_scores": evaluations,

        "strengths": strengths,

        "areas_to_verify": areas_to_verify,

        "active_scoring_weight": round(
            active_weight, 2
        ),

        "evidence_based": True
    }


# --------------------------------------------------
# 10. RANK ALL CANDIDATES
# --------------------------------------------------

def rank_candidates(
    candidate_profiles: list[dict[str, Any]],
    requirements: Any,
    top_k: int | None = None
) -> list[dict[str, Any]]:
    """
    Rank candidate profiles by their evidence-based
    match scores.
    """

    ranked = [
        score_candidate(profile, requirements)
        for profile in candidate_profiles
    ]

    ranked.sort(
        key=lambda candidate: (
            -candidate["match_score"],
            candidate["candidate_id"]
        )
    )

    for index, candidate in enumerate(
        ranked,
        start=1
    ):

        candidate["rank"] = index

    return ranked[:top_k] if top_k else ranked
