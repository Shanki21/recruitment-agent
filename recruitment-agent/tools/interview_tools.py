
from typing import Any


def generate_interview_questions(
    candidate_id: str,
    ranked_candidates: list[dict[str, Any]],
    requirements: dict[str, Any],
    max_questions: int = 10
) -> dict[str, Any]:

    if hasattr(requirements, "model_dump"):
        requirements = requirements.model_dump()

    candidate = next(
        (
            item for item in ranked_candidates
            if item["candidate_id"] == candidate_id
        ),
        None
    )

    if candidate is None:
        raise ValueError(
            f"Candidate not found: {candidate_id}"
        )

    components = candidate.get(
        "component_scores", {}
    )

    questions = []

    def add_question(
        category: str,
        question: str,
        rationale: str,
        evidence: str | None = None
    ) -> None:

        if len(questions) >= max_questions:
            return

        questions.append({
            "question_number": len(questions) + 1,
            "category": category,
            "question": question,
            "reason": rationale,
            "resume_evidence": evidence
        })

    # 1. Questions about mandatory and preferred skills.
    for category in [
        "must_have_skills",
        "nice_to_have_skills"
    ]:

        evaluation = components.get(category, {})

        for item in evaluation.get("skills", []):

            skill = item["skill"]
            status = item["status"]

            evidence = item.get("evidence")
            related = item.get("related_evidence")

            if status == "evidenced":

                resume_line = evidence["text"]

                question = (
                    f"Your resume mentions {skill}: "
                    f"'{resume_line}'. Can you explain a real "
                    f"project where you used {skill}, your "
                    f"individual contribution, and the outcome?"
                )

                reason = (
                    "Validate practical experience behind "
                    "an explicitly stated resume skill."
                )

            elif status == "related_evidence":

                resume_line = related["text"]

                question = (
                    f"Your resume mentions related technology: "
                    f"'{resume_line}'. Can you explain your "
                    f"hands-on experience with {skill} and "
                    f"how you used it?"
                )

                reason = (
                    "Validate whether related technology "
                    "experience includes the required skill."
                )

            else:

                question = (
                    f"Your resume does not clearly document "
                    f"{skill}. Have you worked with it? "
                    f"Describe your practical experience, "
                    f"if applicable."
                )

                reason = (
                    "Verify a skill that is not established "
                    "by the current resume evidence."
                )

            add_question(
                category="Technical Skill",
                question=question,
                rationale=reason,
                evidence=(
                    evidence["text"] if evidence
                    else related["text"] if related
                    else None
                )
            )

    # 2. Experience question.
    experience = components.get("experience", {})

    if experience.get("active"):

        required = experience.get("required_years")

        claimed = experience.get("claimed_years")

        add_question(
            category="Professional Experience",
            question=(
                f"The position requires {required} years "
                f"of experience. Your resume indicates "
                f"{claimed if claimed is not None else 'no verified duration'} "
                f"years. Could you walk us through your relevant "
                f"professional experience and responsibilities?"
            ),
            rationale=(
                "Verify the experience duration, timeline "
                "and relevance to the role."
            )
        )

    # 3. Responsibilities questions.
    responsibility_evaluation = components.get(
        "responsibilities", {}
    )

    for item in responsibility_evaluation.get("items", []):

        responsibility = item["responsibility"]
        evidence = item.get("evidence")

        if evidence:

            question = (
                f"Your resume contains this evidence: "
                f"'{evidence['text']}'. Can you explain how "
                f"you handled the responsibility "
                f"'{responsibility}'?"
            )

        else:

            question = (
                f"Can you describe a project or professional "
                f"experience where you performed this responsibility: "
                f"'{responsibility}'?"
            )

        add_question(
            category="Job Responsibility",
            question=question,
            rationale=(
                "Assess practical experience relevant "
                "to the responsibilities in the JD."
            ),
            evidence=evidence["text"] if evidence else None
        )

    # 4. Fallback question.
    if not questions:

        add_question(
            category="General Technical",
            question=(
                "Could you walk us through your most relevant "
                "technical project and explain your contribution?"
            ),
            rationale=(
                "Collect relevant technical evidence "
                "when no specific screening questions are available."
            )
        )

    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate["candidate_name"],
        "questions": questions,
        "total_questions": len(questions)
    }
