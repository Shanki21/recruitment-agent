
from typing import Any


def compare_candidates(
    candidate_ids: list[str],
    ranked_candidates: list[dict[str, Any]]
) -> dict[str, Any]:

    if len(candidate_ids) < 2:
        raise ValueError(
            "At least two candidates are required for comparison."
        )

    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError(
            "Duplicate candidate IDs are not allowed."
        )

    candidate_lookup = {
        item["candidate_id"]: item
        for item in ranked_candidates
    }

    selected = []

    for candidate_id in candidate_ids:

        candidate = candidate_lookup.get(candidate_id)

        if candidate is None:
            raise ValueError(
                f"Candidate not found: {candidate_id}"
            )

        selected.append(candidate)

    # Order candidates by their actual ranking.
    selected.sort(
        key=lambda item: item.get("rank", 999)
    )

    comparison = []

    for candidate in selected:

        components = candidate.get(
            "component_scores", {}
        )

        skill_evidence = {}

        for category in [
            "must_have_skills",
            "nice_to_have_skills"
        ]:

            evaluation = components.get(category, {})

            for item in evaluation.get("skills", []):

                skill_evidence[item["skill"]] = {
                    "status": item["status"],
                    "evidence": item.get("evidence"),
                    "related_evidence": item.get(
                        "related_evidence"
                    )
                }

        experience = components.get(
            "experience", {}
        )

        comparison.append({
            "candidate_id": candidate["candidate_id"],
            "candidate_name": candidate["candidate_name"],
            "rank": candidate.get("rank"),
            "match_score": candidate["match_score"],
            "screening_signal": candidate["screening_signal"],
            "skill_evidence": skill_evidence,
            "experience_status": experience.get(
                "status", "not_specified"
            ),
            "claimed_years": experience.get(
                "claimed_years"
            ),
            "strengths": candidate.get("strengths", []),
            "areas_to_verify": candidate.get(
                "areas_to_verify", []
            )
        })

    # Generate side-by-side Markdown.
    lines = [
        "# Candidate Comparison",
        "",
        "| Metric | " + " | ".join(
            item["candidate_name"]
            for item in comparison
        ) + " |",
        "|---|" + "|".join(
            "---:" for _ in comparison
        ) + "|"
    ]

    metrics = [
        ("Rank", "rank"),
        ("Match Score", "match_score"),
        ("Screening Signal", "screening_signal"),
        ("Experience Status", "experience_status"),
        ("Claimed Experience", "claimed_years")
    ]

    for label, key in metrics:

        values = [
            str(item.get(key, "N/A"))
            for item in comparison
        ]

        lines.append(
            f"| {label} | " + " | ".join(values) + " |"
        )

    all_skills = sorted({
        skill
        for candidate in comparison
        for skill in candidate["skill_evidence"]
    })

    lines.extend([
        "",
        "## Skill Evidence Comparison",
        ""
    ])

    lines.append(
        "| Skill | " + " | ".join(
            item["candidate_name"]
            for item in comparison
        ) + " |"
    )

    lines.append(
        "|---|" + "|".join("---" for _ in comparison) + "|"
    )

    for skill in all_skills:

        values = []

        for candidate in comparison:

            evidence = candidate["skill_evidence"].get(
                skill
            )

            values.append(
                evidence["status"]
                if evidence
                else "not_verified"
            )

        lines.append(
            f"| {skill} | " + " | ".join(values) + " |"
        )

    lines.extend([
        "",
        "## Ranking Explanation",
        ""
    ])

    if comparison:

        highest = comparison[0]

        for candidate in comparison[1:]:

            difference = round(
                highest["match_score"]
                - candidate["match_score"],
                2
            )

            lines.append(
                f"- {highest['candidate_name']} ranks above "
                f"{candidate['candidate_name']} by "
                f"{difference} points in the current scoring model."
            )

            if candidate["areas_to_verify"]:

                lines.append(
                    f"  Areas requiring verification for "
                    f"{candidate['candidate_name']}: "
                    + "; ".join(
                        candidate["areas_to_verify"][:3]
                    )
                )

    lines.extend([
        "",
        "**Note:** Rankings reflect resume evidence against "
        "the configured criteria. They are not definitive "
        "measures of candidate ability or hiring suitability.",
        ""
    ])

    return {
        "candidates": comparison,
        "comparison_report": "\n".join(lines)
    }
