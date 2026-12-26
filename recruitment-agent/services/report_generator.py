
import re
from pathlib import Path
from typing import Any


def _find_candidate(
    candidate_id: str,
    ranked_candidates: list[dict[str, Any]]
) -> dict[str, Any]:

    for candidate in ranked_candidates:
        if candidate["candidate_id"] == candidate_id:
            return candidate

    raise ValueError(
        f"Candidate not found: {candidate_id}"
    )


def _find_profile(
    candidate_id: str,
    profiles: list[dict[str, Any]]
) -> dict[str, Any]:

    for profile in profiles:
        if profile["candidate_id"] == candidate_id:
            return profile

    raise ValueError(
        f"Candidate profile not found: {candidate_id}"
    )


def generate_improvement_suggestions(
    candidate: dict[str, Any]
) -> list[str]:

    suggestions = []

    for gap in candidate.get("areas_to_verify", []):

        if "not verified" in gap.lower():

            suggestions.append(
                f"If supported by actual experience, clarify this area "
                f"with a specific project, technology and responsibility: {gap}"
            )

        elif "confirm explicit" in gap.lower():

            suggestions.append(
                f"Provide a concrete example and technical details "
                f"to establish this experience: {gap}"
            )

        elif "below the requested" in gap.lower():

            suggestions.append(
                "Ask the candidate to clarify their employment dates, "
                "relevant experience and project history."
            )

    if not suggestions:

        suggestions.append(
            "No significant evidence gaps were identified by "
            "the current screening criteria. Verify claims during interview."
        )

    return list(dict.fromkeys(suggestions))


def generate_candidate_report(
    candidate_id: str,
    ranked_candidates: list[dict[str, Any]],
    candidate_profiles: list[dict[str, Any]],
    output_dir: str = "reports"
) -> dict[str, Any]:

    candidate = _find_candidate(
        candidate_id,
        ranked_candidates
    )

    profile = _find_profile(
        candidate_id,
        candidate_profiles
    )

    components = candidate.get(
        "component_scores", {}
    )

    suggestions = generate_improvement_suggestions(
        candidate
    )

    lines = [
        "# Candidate Match Report",
        "",
        f"**Candidate:** {candidate['candidate_name']}",
        f"**Candidate ID:** {candidate_id}",
        f"**Ranking:** #{candidate.get('rank', 'N/A')}",
        f"**Match Score:** {candidate['match_score']}/100",
        f"**Screening Signal:** {candidate['screening_signal']}",
        "",
        "---",
        "",
        "## Resume Information",
        "",
        f"- Source files: {', '.join(profile.get('source_files', []))}",
        f"- Resume chunks: {profile.get('chunk_count', 0)}",
        "",
        "## Score Breakdown",
        "",
        "| Evaluation | Earned Points | Available Points |",
        "|---|---:|---:|"
    ]

    for name, component in components.items():

        label = name.replace("_", " ").title()

        lines.append(
            f"| {label} | {component['earned_points']} "
            f"| {component['weight']} |"
        )

    lines.extend([
        "",
        "## Detailed Skill Analysis",
        ""
    ])

    for category in [
        "must_have_skills",
        "nice_to_have_skills"
    ]:

        evaluation = components.get(category)

        if not evaluation:
            continue

        lines.append(
            f"### {category.replace('_', ' ').title()}"
        )

        for item in evaluation.get("skills", []):

            lines.append(
                f"- **{item['skill']}** — {item['status']}"
            )

            evidence = item.get("evidence")
            related = item.get("related_evidence")

            if evidence:

                lines.append(
                    f"  - Evidence: {evidence['text']}"
                )

            elif related:

                lines.append(
                    f"  - Related evidence: {related['text']}"
                )

        lines.append("")

    experience = components.get("experience")

    if experience:

        lines.extend([
            "## Experience Analysis",
            "",
            f"- Claimed experience: {experience['claimed_years']}",
            f"- Required experience: {experience['required_years']}",
            f"- Status: {experience['status']}",
            ""
        ])

    responsibilities = components.get("responsibilities")

    if responsibilities:

        lines.extend([
            "## Responsibility Analysis",
            ""
        ])

        for item in responsibilities.get("items", []):

            lines.append(
                f"- **{item['responsibility']}** — {item['status']}"
            )

            evidence = item.get("evidence")

            if evidence:
                lines.append(
                    f"  - Resume evidence: {evidence['text']}"
                )

        lines.append("")

    lines.extend([
        "## Candidate Strengths",
        ""
    ])

    for strength in candidate.get("strengths", []):
        lines.append(f"- {strength}")

    lines.extend([
        "",
        "## Areas Requiring Verification",
        ""
    ])

    for gap in candidate.get("areas_to_verify", []):
        lines.append(f"- {gap}")

    lines.extend([
        "",
        "## Improvement Suggestions",
        ""
    ])

    for suggestion in suggestions:
        lines.append(f"- {suggestion}")

    lines.extend([
        "",
        "## Recruiter Recommendation",
        ""
    ])

    score = candidate["match_score"]

    if score >= 80:

        recommendation = (
            "Prioritize for a structured technical interview, "
            "subject to human review and verification."
        )

    elif score >= 60:

        recommendation = (
            "Borderline evidence match. Conduct targeted "
            "verification before deciding whether to advance."
        )

    else:

        recommendation = (
            "Limited evidence match against the current criteria. "
            "Review resume completeness and job requirements "
            "before making a decision."
        )

    lines.extend([
        recommendation,
        "",
        "**Important:** This report is decision support, "
        "not an automated hiring decision.",
        ""
    ])

    report_content = "\n".join(lines)

    # Save report.
    output_path = Path(output_dir)
    output_path.mkdir(
        parents=True,
        exist_ok=True
    )

    safe_id = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        candidate_id
    )

    report_file = (
        output_path / f"candidate_{safe_id}_report.md"
    )

    report_file.write_text(
        report_content,
        encoding="utf-8"
    )

    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate["candidate_name"],
        "match_score": score,
        "report_path": str(report_file),
        "report": report_content,
        "improvement_suggestions": suggestions
    }
