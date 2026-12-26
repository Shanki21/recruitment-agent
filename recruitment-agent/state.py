from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class MatchingState(TypedDict, total=False):
    """Shared, checkpointed state for one recruiter conversation thread."""

    messages: Annotated[list[AnyMessage], add_messages]
    user_query: str
    intent: str
    jd_text: str
    requirements: dict[str, Any]
    extraction_source: str
    resume_search_results: list[dict[str, Any]]
    file_results: list[dict[str, Any]]
    candidate_profiles: list[dict[str, Any]]
    ranked_candidates: list[dict[str, Any]]
    candidate_shortlist: list[dict[str, Any]]
    screening_results: dict[str, Any]
    ranking_history: list[dict[str, Any]]
    report: str
    report_path: str
    comparison_report: str
    interview_questions: dict[str, Any]
    recruiter_feedback: str
    feedback_prompt: str
    response: str
    workflow_status: str
    error: str
