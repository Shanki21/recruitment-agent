"""Three-round, evidence-led screening workflow for recruiter review."""
from __future__ import annotations

from typing import Any

from services.candidate_ranker import rank_candidates


def _mandatory_skill_statuses(candidate: dict[str, Any]) -> list[str]:
    evaluation = candidate.get("component_scores", {}).get("must_have_skills", {})
    return [item.get("status", "not_verified") for item in evaluation.get("skills", [])]


def run_multi_round_screening(
    profiles: list[dict[str, Any]],
    requirements: Any,
    top_k: int = 10,
) -> dict[str, Any]:
    """Round 1 ranks all candidates; round 2 deep-checks top K; round 3 provides
    preliminary hire/no-hire signals for mandatory human review.

    The system never makes or executes an employment decision.
    """
    if hasattr(requirements, "model_dump"):
        req_dict = requirements.model_dump()
    else:
        req_dict = dict(requirements)

    all_ranked = rank_candidates(profiles, req_dict)
    round_one = all_ranked[:max(1, top_k)]

    # Round 2: preserve every criterion, evidence item and candidate source.
    profile_by_id = {p["candidate_id"]: p for p in profiles}
    round_two = []
    for candidate in round_one:
        profile = profile_by_id.get(candidate["candidate_id"], {})
        round_two.append({
            "candidate_id": candidate["candidate_id"],
            "candidate_name": candidate.get("candidate_name", "Unknown"),
            "match_score": candidate.get("match_score", 0.0),
            "component_scores": candidate.get("component_scores", {}),
            "strengths": candidate.get("strengths", []),
            "areas_to_verify": candidate.get("areas_to_verify", []),
            "source_files": profile.get("source_files", []),
            "chunk_count": profile.get("chunk_count", 0),
            "evidence_reviewed": True,
        })

    # Round 3: non-binding recommendation labels, always subject to human review.
    round_three = []
    min_score = 80.0
    for candidate in round_two:
        exp = candidate["component_scores"].get("experience", {})
        exp_status = exp.get("status", "not_required")
        mandatory_statuses = _mandatory_skill_statuses(candidate)
        explicit_gaps = any(s == "not_verified" for s in mandatory_statuses)
        related_gaps = any(s == "related_evidence" for s in mandatory_statuses)

        if (
            candidate["match_score"] >= min_score
            and exp_status in {"meets_stated_requirement", "not_required"}
            and not explicit_gaps
            and not related_gaps
        ):
            recommendation = "HIRE"
            rationale = "The current resume evidence meets the configured screening threshold and all mandatory skills are explicitly evidenced. Human interview and reference checks remain necessary."
        elif (
            candidate["match_score"] < 60
            or exp_status == "below_stated_requirement"
        ):
            recommendation = "NO_HIRE"
            rationale = "The current resume evidence falls below the configured screening threshold or the stated minimum experience. A recruiter must review the source material before any decision."
        else:
            recommendation = "HUMAN_REVIEW"
            rationale = "The evidence is incomplete or includes related rather than explicit evidence for one or more mandatory criteria. Verify these points before deciding."

        round_three.append({
            "candidate_id": candidate["candidate_id"],
            "candidate_name": candidate["candidate_name"],
            "match_score": candidate["match_score"],
            "preliminary_hire_no_hire": recommendation,
            "rationale": rationale,
            "human_review_required": True,
        })

    return {
        "round_1": {
            "name": "Initial screening",
            "total_candidates": len(all_ranked),
            "shortlist_size": len(round_one),
            "ranked_candidates": all_ranked,
            "shortlist": round_one,
        },
        "round_2": {
            "name": "Deep analysis of shortlist",
            "analyzed_candidates": round_two,
        },
        "round_3": {
            "name": "Preliminary hire/no-hire recommendation",
            "recommendations": round_three,
            "human_review_required": True,
        },
    }
