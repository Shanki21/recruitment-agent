
import json
import re
from typing import Any

import requests

from models.schemas import JobRequirements, SkillRequirement
from services.llm import get_openrouter_config


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

MAX_OUTPUT_TOKENS = 8192
REQUEST_TIMEOUT = 90


SYSTEM_PROMPT = """
You are a precise technical recruitment analyst.

Extract structured requirements from the supplied job description.

CLASSIFICATION RULES:

1. Extract the explicitly stated job title.

2. Extract minimum years of experience.

3. If minimum experience appears under Requirements,
   Must Have or Mandatory sections, classify it as mandatory.

4. If experience is explicitly described as preferred,
   classify it as preferred.

5. Do not infer seniority from experience years.

6. Separate skills into:
   - must_have_skills
   - nice_to_have_skills

7. A sentence such as:
   "Experience developing REST APIs is required"
   means REST API development is a must-have skill.

8. Technical skills are not formal qualifications.

9. Only degrees, licenses and certifications belong
   in qualification fields.

10. Extract job responsibilities separately.

11. Extract industry or domain experience only when stated.

12. Extract explicit constraints such as location,
    shifts and work arrangement.

13. Record genuine ambiguities only.

14. Preserve evidence from the original job description.

15. Never invent candidate requirements.

16. Ignore sensitive personal characteristics.

17. Return every field required by the JSON schema.
"""


# Explicit technology patterns for deterministic corrections.
KNOWN_SKILLS = [
    (
        "Node.js",
        re.compile(r"\bnode(?:\.|\s)?js\b|\bnodejs\b", re.I)
    ),
    (
        "JavaScript",
        re.compile(r"\bjavascript\b", re.I)
    ),
    (
        "SQL",
        re.compile(r"\bsql\b", re.I)
    ),
    (
        "REST API development",
        re.compile(r"\brest(?:ful)?\s+apis?\b", re.I)
    ),
    (
        "AWS",
        re.compile(r"\baws\b", re.I)
    ),
    (
        "Docker",
        re.compile(r"\bdocker\b", re.I)
    ),
    (
        "Redis",
        re.compile(r"\bredis\b", re.I)
    ),
]


PREFERRED_CUE = re.compile(
    r"\b(preferred|preferably|nice to have|"
    r"good to have|bonus|optional)\b",
    re.I
)

MANDATORY_CUE = re.compile(
    r"\b(required|mandatory|must have|"
    r"essential|minimum requirement)\b",
    re.I
)

EXPERIENCE_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b",
    re.I
)


def _normalize(text: str) -> str:
    """Normalize text for comparisons."""
    return " ".join(
        re.findall(r"[a-z0-9]+", text.lower())
    )


def _canonical_skill(name: str) -> str:
    """Map common skill-name variations to one canonical name."""

    normalized = _normalize(name)

    aliases = {
        "node js": "node.js",
        "nodejs": "node.js",
        "js": "javascript",
        "rest api": "rest api development",
        "rest apis": "rest api development",
        "restful api": "rest api development",
        "restful apis": "rest api development",
        "rest api development": "rest api development",
        "postgres": "postgresql",
    }

    return aliases.get(normalized, normalized)

def _clean_qualification_fields(
    data: dict[str, Any]
) -> dict[str, Any]:

    technical_skills = {
        _canonical_skill(name)
        for name, _ in KNOWN_SKILLS
    }

    for field in [
        "required_qualifications",
        "preferred_qualifications"
    ]:

        cleaned = []

        for qualification in data.get(field, []):

            if _canonical_skill(qualification) in technical_skills:
                continue

            cleaned.append(qualification)

        data[field] = cleaned

    return data

def _get_section_lines(jd: str) -> list[tuple[str, str]]:
    """
    Identify whether lines belong to required, preferred,
    responsibilities or neutral sections.

    Important:
    Preserve numbers such as 3+ years and 5 years.
    """

    current_section = "neutral"
    output = []

    for raw_line in jd.splitlines():

        line = raw_line.strip()

        if not line:
            continue

        # Remove bullet markers only.
        # Do not remove digits from experience requirements.
        clean_line = re.sub(
            r"^[-*•]\s*",
            "",
            line
        ).strip()

        # Remove numbered-list markers such as 1. or 2)
        # without removing values such as 3+ years.
        clean_line = re.sub(
            r"^\d+[.)]\s*",
            "",
            clean_line
        ).strip()

        heading = clean_line.rstrip(":").strip().lower()

        if re.fullmatch(
            r"(requirements?|must have|must-have|mandatory|"
            r"required skills|what you bring|what you need)",
            heading
        ):
            current_section = "required"
            continue

        if re.fullmatch(
            r"(preferred|nice to have|nice-to-have|"
            r"bonus skills|good to have)",
            heading
        ):
            current_section = "preferred"
            continue

        if re.fullmatch(
            r"(responsibilities|duties|what you will do|"
            r"what you'll do)",
            heading
        ):
            current_section = "responsibilities"
            continue

        if PREFERRED_CUE.search(clean_line):
            line_section = "preferred"

        elif MANDATORY_CUE.search(clean_line):
            line_section = "required"

        else:
            line_section = current_section

        output.append((clean_line, line_section))

    return output


def _add_skill(
    skills: list[dict[str, str]],
    name: str,
    evidence: str
) -> None:
    """Add a skill only once, using canonical names."""

    canonical = _canonical_skill(name)

    for existing in skills:

        if _canonical_skill(existing["name"]) == canonical:
            return

    skills.append({
        "name": name,
        "evidence": evidence.strip()
    })


def _apply_explicit_skill_rules(
    data: dict[str, Any],
    jd: str
) -> dict[str, Any]:
    """
    Correct explicit skill classifications using the
    wording and section headings of the original JD.
    """

    must_have = [
        item.model_dump()
        if isinstance(item, SkillRequirement)
        else dict(item)
        for item in data.get("must_have_skills", [])
    ]

    nice_to_have = [
        item.model_dump()
        if isinstance(item, SkillRequirement)
        else dict(item)
        for item in data.get("nice_to_have_skills", [])
    ]

    for line, section in _get_section_lines(jd):

        if section not in {"required", "preferred"}:
            continue

        for skill_name, pattern in KNOWN_SKILLS:

            if not pattern.search(line):
                continue

            if section == "required":

                _add_skill(
                    must_have,
                    skill_name,
                    line
                )

                nice_to_have = [
                    item
                    for item in nice_to_have
                    if _canonical_skill(item["name"])
                    != _canonical_skill(skill_name)
                ]

            else:

                already_required = any(
                    _canonical_skill(item["name"])
                    == _canonical_skill(skill_name)
                    for item in must_have
                )

                if not already_required:
                    _add_skill(
                        nice_to_have,
                        skill_name,
                        line
                    )

    data["must_have_skills"] = must_have
    data["nice_to_have_skills"] = nice_to_have

    return data


def _apply_experience_rules(
    data: dict[str, Any],
    jd: str
) -> dict[str, Any]:
    """
    Correct experience requirements using explicit
    section context and requirement language.
    """

    detected_years = []
    detected_requirement = None

    for line, section in _get_section_lines(jd):

        matches = EXPERIENCE_PATTERN.findall(line)

        if not matches:
            continue

        detected_years.extend(
            float(value) for value in matches
        )

        if section == "required":
            detected_requirement = "mandatory"

        elif section == "preferred":
            if detected_requirement != "mandatory":
                detected_requirement = "preferred"

    if detected_years and data.get(
        "minimum_years_experience"
    ) is None:

        data["minimum_years_experience"] = max(
            detected_years
        )

    if detected_requirement:
        data["experience_requirement"] = (
            detected_requirement
        )

    # Never infer seniority from experience alone.
    explicit_seniority = re.search(
        r"\b(junior|mid-level|mid level|middle-level|"
        r"senior|lead|principal|staff|entry-level|entry level)\b",
        jd,
        re.I
    )

    if not explicit_seniority:
        data["seniority_level"] = "not_specified"

    return data


def _clean_ambiguities(
    data: dict[str, Any]
) -> dict[str, Any]:
    """Remove false ambiguities for explicitly classified skills."""

    required_names = {
        _canonical_skill(item["name"])
        for item in data.get("must_have_skills", [])
    }

    cleaned = []

    for ambiguity in data.get("ambiguities", []):

        normalized = _normalize(ambiguity)

        if (
            "rest api" in normalized
            and "rest api development" in required_names
        ):
            continue

        cleaned.append(ambiguity)

    data["ambiguities"] = cleaned

    return data


def _content_to_text(content: Any) -> str:
    """Handle string or block-based message content."""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):

        parts = []

        for block in content:

            if isinstance(block, dict):
                if block.get("type") == "text":
                    parts.append(block.get("text", ""))

        return "\n".join(parts).strip()

    return ""


def _parse_json_content(content: str) -> dict[str, Any]:

    if not content:
        raise ValueError("The model returned empty content.")

    cleaned = content.strip()

    # Remove optional Markdown JSON fences.
    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.I
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned
    )

    # Allow surrounding explanatory text.
    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError(
            "No complete JSON object was found in the response."
        )

    return json.loads(cleaned[start:end + 1])


def _postprocess_requirements(
    requirements: JobRequirements,
    jd: str
) -> JobRequirements:
    """Apply deterministic corrections and validate again."""

    data = requirements.model_dump()

    data = _apply_explicit_skill_rules(data, jd)

    data = _apply_experience_rules(data, jd)

    data = _clean_ambiguities(data)

    data = _clean_qualification_fields(data)

    return JobRequirements.model_validate(data)


def extract_job_requirements(jd: str) -> JobRequirements:
    """Extract a JD with OpenRouter; use a transparent local fallback on outages."""
    if not jd or not jd.strip():
        raise ValueError("Job description cannot be empty.")

    from services.rule_based_extractor import extract_requirements_rule_based

    # Explicit local mode is useful for tests, demos and offline environments.
    if __import__("os").getenv("EXTRACTION_MODE", "llm").lower() == "local":
        result = extract_requirements_rule_based(jd)
        return _postprocess_requirements(result, jd)

    def local_fallback(reason: str) -> JobRequirements:
        print(f"\n[WARNING] {reason}")
        print("[FALLBACK] Using local rule-based requirement extraction.")
        result = extract_requirements_rule_based(jd)
        return _postprocess_requirements(result, jd)

    try:
        config = get_openrouter_config()
    except Exception as exc:
        return local_fallback(f"OpenRouter configuration unavailable: {exc}")

    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config["model"],
        "temperature": 0,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "reasoning": {"effort": "minimal"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Extract requirements from this job description:\n\n" + jd,
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "job_requirements",
                "strict": True,
                "schema": JobRequirements.model_json_schema(),
            },
        },
    }

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        return local_fallback(f"OpenRouter request failed: {exc}")

    if not response.ok:
        if response.status_code in {402, 408, 429, 500, 502, 503, 504}:
            return local_fallback(
                f"OpenRouter returned HTTP {response.status_code}; provider may be busy."
            )
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except ValueError:
            detail = response.text
        raise RuntimeError(f"OpenRouter HTTP {response.status_code}: {detail}")

    try:
        api_result = response.json()
        choices = api_result.get("choices", [])
        if not choices:
            return local_fallback("OpenRouter returned no completion choices.")

        choice = choices[0]
        message = choice.get("message", {})
        finish_reason = choice.get("finish_reason")
        response_model = api_result.get("model", config["model"])

        usage = api_result.get("usage", {})
        print("\n========== MODEL DIAGNOSTICS ==========")
        print("Selected model:", response_model)
        print("Finish reason:", finish_reason)
        if usage:
            print("Completion tokens:", usage.get("completion_tokens"))
            details = usage.get("completion_tokens_details", {})
            if details.get("reasoning_tokens") is not None:
                print("Reasoning tokens:", details["reasoning_tokens"])

        content = _content_to_text(message.get("content"))
        data = _parse_json_content(content)
        requirements = JobRequirements.model_validate(data)
        final_requirements = _postprocess_requirements(requirements, jd)

        if finish_reason == "length":
            print("[WARNING] Provider reported finish_reason=length, but complete JSON passed validation.")

        return final_requirements

    except (ValueError, TypeError, KeyError) as exc:
        return local_fallback(
            f"LLM response could not be parsed or validated ({exc})."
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
    requirements = extract_job_requirements(sample_jd)
    print("\n========== FINAL EXTRACTED REQUIREMENTS ==========")
    print(requirements.model_dump_json(indent=4))
