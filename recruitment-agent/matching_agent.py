"""LangGraph-based conversational recruitment agent.

Each recruiter session is persisted by thread_id using SQLite checkpointing.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Callable

from langchain_core.messages import AIMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from state import MatchingState
from services.candidate_analyzer import run_multi_round_screening
from services.candidate_ranker import rank_candidates as score_candidates
from services.report_generator import generate_candidate_report
from services.requirement_extractor import extract_job_requirements
from tools.comparison_tools import compare_candidates
from tools.interview_tools import generate_interview_questions

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB = PROJECT_ROOT / "checkpoints.sqlite"


def classify_intent(query: str, has_requirements: bool = False) -> str:
    """Simple deterministic intent routing for common recruiter requests."""
    text = (query or "").strip().lower()
    if not text:
        return "help"
    if any(k in text for k in ("list resume files", "show resume files", "list files", "available resumes", "read resume file", "open resume file", "search resume files")):
        return "file_ops"
    if any(k in text for k in ("compare", "side by side", "side-by-side")):
        return "compare"
    if any(k in text for k in ("interview question", "screening question", "generate questions")):
        return "interview"
    if any(k in text for k in ("why did", "why is", "explain the ranking", "explain why", "why rank")):
        return "explain"
    if has_requirements and any(k in text for k in (
        "make ", "change ", "remove ", "add ", "instead", "at least", "minimum of",
        "mandatory", "required", "optional", "preferred", "rerank", "re-rank", "re-rank"
    )):
        return "refine"
    if text in {"accept", "accept criteria", "looks good", "done", "finish"} or text.startswith("accept "):
        return "accept"
    if any(k in text for k in ("help", "what can you do", "commands")):
        return "help"
    return "search"


def apply_requirement_refinement(requirements: dict[str, Any], instruction: str) -> dict[str, Any]:
    """Apply explicit conversational changes without another LLM call."""
    updated = dict(requirements)
    must = [dict(x) for x in updated.get("must_have_skills", [])]
    nice = [dict(x) for x in updated.get("nice_to_have_skills", [])]
    text = instruction.lower()

    skill_names = [
        "Node.js", "JavaScript", "TypeScript", "React", "Python", "Java",
        "Spring Boot", "SQL", "REST API development", "AWS", "Docker",
        "Redis", "MongoDB", "PostgreSQL", "Kafka", "Git", "Express.js",
    ]
    matched = [name for name in skill_names if name.lower() in text or (name == "Node.js" and "nodejs" in text)]

    make_mandatory = any(x in text for x in ("mandatory", "must have", "required", "make .* mandatory"))
    make_preferred = any(x in text for x in ("optional", "preferred", "nice to have"))
    remove = "remove " in text or "drop " in text or "exclude " in text

    for skill in matched:
        key = skill.lower()
        must = [x for x in must if x.get("name", "").lower() != key]
        nice = [x for x in nice if x.get("name", "").lower() != key]
        entry = {"name": skill, "evidence": f"Recruiter refinement: {instruction.strip()}"}
        if remove:
            continue
        if make_mandatory:
            must.append(entry)
        elif make_preferred:
            nice.append(entry)
        else:
            # A named criterion without a clear classification is made mandatory
            # only when the user explicitly says required/must-have/mandatory.
            nice.append(entry)

    updated["must_have_skills"] = must
    updated["nice_to_have_skills"] = nice

    years_match = re.search(r"(?:at least|minimum(?: of)?|minimum experience(?: of)?|experience of)?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", text)
    if years_match:
        updated["minimum_years_experience"] = float(years_match.group(1))
        if any(term in text for term in ("mandatory", "required", "at least", "minimum")):
            updated["experience_requirement"] = "mandatory"
        elif any(term in text for term in ("preferred", "optional")):
            updated["experience_requirement"] = "preferred"

    return updated


def _candidate_ids_from_text(query: str, ranked: list[dict[str, Any]], default_top: int = 3) -> list[str]:
    ids = re.findall(r"candidate[_ -]?0*\d+", query, flags=re.I)
    existing = {x["candidate_id"] for x in ranked}
    selected = []
    for raw_id in ids:
        digits = re.search(r"\d+", raw_id)
        if not digits:
            continue
        number = int(digits.group(0))
        candidates = [f"candidate_{number:03d}", f"candidate_{number}"]
        selected.extend(candidate_id for candidate_id in candidates if candidate_id in existing)
    # Also accept candidate names, e.g. "Compare John Doe and Jane Doe".
    lowered = query.lower()
    for item in ranked:
        name = str(item.get("candidate_name", "")).strip().lower()
        if name and name != "unknown" and name in lowered:
            selected.append(item["candidate_id"])
    if selected:
        return list(dict.fromkeys(selected))
    return [x["candidate_id"] for x in ranked[:default_top]]


def _format_shortlist(shortlist: list[dict[str, Any]]) -> str:
    if not shortlist:
        return "No candidate profiles were found. Add resumes under data/resumes and run indexing."
    lines = ["## Candidate shortlist", "", "| Rank | Candidate | Match score | Signal |", "|---:|---|---:|---|"]
    for item in shortlist:
        lines.append(
            f"| {item.get('rank')} | {item.get('candidate_name')} "
            f"({item.get('candidate_id')}) | {item.get('match_score')}/100 | {item.get('screening_signal')} |"
        )
    lines.extend(["", "Scores are evidence-based screening signals, not probabilities of job performance."])
    return "\n".join(lines)


def build_graph(
    db_path: str | Path = DEFAULT_DB,
    requirement_extractor: Callable[[str], Any] | None = None,
    profile_loader: Callable[[], list[dict[str, Any]]] | None = None,
    resume_indexer: Callable[[], Any] | None = None,
    reports_dir: str | Path = PROJECT_ROOT / "reports",
):
    """Compile the full workflow. Dependencies are injectable for tests."""
    extractor = requirement_extractor or extract_job_requirements
    if profile_loader is None:
        from services.candidate_profiles import get_all_candidate_profiles
        loader = get_all_candidate_profiles
    else:
        loader = profile_loader
    if resume_indexer is None and profile_loader is None:
        from services.resume_rag import index_resume_folder
        indexer = index_resume_folder
    else:
        indexer = resume_indexer

    connection = sqlite3.connect(str(db_path), check_same_thread=False)
    checkpointer = SqliteSaver(connection)
    checkpointer.setup()

    def classify_node(state: MatchingState) -> dict[str, Any]:
        query = state.get("user_query", "")
        intent = classify_intent(query, bool(state.get("requirements")))
        return {"intent": intent, "workflow_status": f"intent:{intent}"}

    def parse_jd_node(state: MatchingState) -> dict[str, Any]:
        query = state.get("user_query", "").strip()
        jd = query or state.get("jd_text", "")
        if not jd:
            raise ValueError("Provide a job description or natural-language search request.")
        return {"jd_text": jd, "workflow_status": "jd_parsed"}

    def extract_node(state: MatchingState) -> dict[str, Any]:
        requirements = extractor(state["jd_text"])
        if hasattr(requirements, "model_dump"):
            requirements = requirements.model_dump()
        source = "local_fallback" if any("rule-based" in str(x).lower() for x in requirements.get("ambiguities", [])) else "llm_or_validated_extractor"
        return {"requirements": requirements, "extraction_source": source, "workflow_status": "requirements_extracted"}

    def refine_node(state: MatchingState) -> dict[str, Any]:
        if not state.get("requirements"):
            raise ValueError("There are no existing requirements to refine. Submit a job description first.")
        updated = apply_requirement_refinement(state["requirements"], state.get("user_query", ""))
        old_history = list(state.get("ranking_history", []))
        old_history.append({"requirements_before": state["requirements"], "refinement": state.get("user_query", "")})
        return {"requirements": updated, "ranking_history": old_history, "recruiter_feedback": state.get("user_query", ""), "workflow_status": "requirements_refined"}

    def load_node(state: MatchingState) -> dict[str, Any]:
        # Injected profile loaders keep graph tests independent of ChromaDB.
        if profile_loader is None:
            from services.resume_rag import get_collection, hybrid_search
            collection = get_collection()
            if collection.count() == 0:
                index_summary = indexer()
                if index_summary.get("failures"):
                    print(f"Resume indexing issues: {index_summary['failures']}")
            profiles = loader()
            query = state.get("jd_text") or state.get("user_query", "")
            retrieved = hybrid_search(
                query,
                user_role="hr_recruiter",
                top_k=min(200, max(10, collection.count()))
            ) if collection.count() else []
        else:
            profiles = loader()
            retrieved = []

        if not profiles:
            return {"candidate_profiles": [], "resume_search_results": [], "workflow_status": "no_candidates"}
        return {"candidate_profiles": profiles, "resume_search_results": retrieved, "workflow_status": "resumes_loaded"}

    def rank_node(state: MatchingState) -> dict[str, Any]:
        profiles = state.get("candidate_profiles", [])
        if not profiles:
            return {"ranked_candidates": [], "candidate_shortlist": [], "workflow_status": "no_candidates"}
        ranked = score_candidates(profiles, state["requirements"])
        return {"ranked_candidates": ranked, "candidate_shortlist": ranked[:10], "workflow_status": "candidates_ranked"}

    def screening_node(state: MatchingState) -> dict[str, Any]:
        result = run_multi_round_screening(
            state.get("candidate_profiles", []), state.get("requirements", {}), top_k=10
        )
        return {"screening_results": result, "candidate_shortlist": result["round_1"]["shortlist"], "ranked_candidates": result["round_1"]["ranked_candidates"], "workflow_status": "three_round_screening_complete"}

    def report_node(state: MatchingState) -> dict[str, Any]:
        ranked = state.get("ranked_candidates", [])
        profiles = state.get("candidate_profiles", [])
        if not ranked:
            report = "No candidates were found. Add resume files to data/resumes and index them."
            return {"report": report, "report_path": "", "workflow_status": "report_generated"}
        result = generate_candidate_report(
            ranked[0]["candidate_id"], ranked, profiles,
            output_dir=str(reports_dir)
        )
        report = result["report"]
        summary = _format_shortlist(state.get("candidate_shortlist", []))
        report = summary + "\n\n" + report
        return {"report": report, "report_path": result["report_path"], "workflow_status": "report_generated"}

    def file_ops_node(state: MatchingState) -> dict[str, Any]:
        from tools.file_tools import list_resume_files, read_resume_file, search_resume_files
        query = state.get("user_query", "")
        lowered = query.lower()
        if "list" in lowered or "show" in lowered or "available" in lowered:
            files = list_resume_files()
            body = "## Indexed resume files\n\n" + ("\n".join(f"- {item['relative_path']} ({item['size_bytes']} bytes)" for item in files) if files else "No resume files found in data/resumes.")
            return {"file_results": files, "response": body}
        if "read" in lowered or "open" in lowered:
            files = list_resume_files()
            selected = next((item for item in files if Path(item["relative_path"]).name.lower() in lowered), None)
            if not selected:
                return {"response": "Mention the exact resume filename, for example: read resume file candidate_001.txt"}
            content = read_resume_file(selected["relative_path"])
            return {"response": f"## {selected['relative_path']}\n\n```text\n{content[:12000]}\n```", "file_results": [selected]}
        query_terms = re.sub(r"(?i)search resume files|search files for|search files", "", query).strip()
        results = search_resume_files(query_terms or query)
        body = "## Resume file search\n\n" + ("\n".join(f"- **{item['candidate_file']}** — {item['preview']}" for item in results) if results else "No matching resume files found.")
        return {"file_results": results, "response": body}

    def compare_node(state: MatchingState) -> dict[str, Any]:
        ranked = state.get("ranked_candidates", [])
        if len(ranked) < 2:
            message = "At least two ranked candidates are required. Add more resumes, then run a search."
            return {"comparison_report": message, "response": message}
        ids = _candidate_ids_from_text(state.get("user_query", ""), ranked, 3)
        if len(ids) < 2:
            ids = [x["candidate_id"] for x in ranked[:min(3, len(ranked))]]
        result = compare_candidates(ids, ranked)
        return {"comparison_report": result["comparison_report"], "response": result["comparison_report"]}

    def explain_node(state: MatchingState) -> dict[str, Any]:
        ranked = state.get("ranked_candidates", [])
        if not ranked:
            return {"response": "Run a candidate search first so I can explain the rankings."}
        ids = _candidate_ids_from_text(state.get("user_query", ""), ranked, 2)
        selected = [x for x in ranked if x["candidate_id"] in ids]
        lines = ["## Ranking explanation", ""]
        for candidate in selected:
            lines.append(f"### {candidate['candidate_name']} — {candidate['match_score']}/100 (rank #{candidate.get('rank')})")
            lines.append("**Strengths:** " + ("; ".join(candidate.get("strengths", [])[:5]) or "None identified"))
            lines.append("**Areas to verify:** " + ("; ".join(candidate.get("areas_to_verify", [])[:5]) or "None identified"))
            lines.append("")
        if len(selected) >= 2:
            lines.append(f"Score difference: {round(selected[0]['match_score'] - selected[1]['match_score'], 2)} points. The difference reflects the configured criteria and resume evidence, not a definitive assessment of ability.")
        return {"response": "\n".join(lines)}

    def interview_node(state: MatchingState) -> dict[str, Any]:
        ranked = state.get("ranked_candidates", [])
        if not ranked:
            return {"response": "Run a candidate search first to generate candidate-specific questions."}
        ids = _candidate_ids_from_text(state.get("user_query", ""), ranked, 1)
        candidate_id = ids[0]
        result = generate_interview_questions(candidate_id, ranked, state.get("requirements", {}), max_questions=10)
        lines = [f"## Interview questions: {result['candidate_name']}", ""]
        for item in result["questions"]:
            lines.append(f"{item['question_number']}. **{item['category']}** — {item['question']}")
            lines.append(f"   Reason: {item['reason']}")
        return {"interview_questions": result, "response": "\n".join(lines)}

    def accept_node(state: MatchingState) -> dict[str, Any]:
        return {
            "response": "Criteria and current shortlist accepted for this review. No hiring decision has been executed; the recruiter remains responsible for all decisions.",
            "recruiter_feedback": "accepted_current_shortlist",
        }

    def help_node(state: MatchingState) -> dict[str, Any]:
        return {"response": (
            "I can search candidates from a pasted job description, refine criteria, compare candidates, explain rankings, generate interview questions, and list/read/search resume files. "
            "Examples: 'Find candidates with Node.js and 3+ years'; 'Make AWS mandatory'; 'Compare the top 3'; "
            "'Why did candidate_001 rank higher than candidate_002?'; 'Generate interview questions for candidate_001'; 'List resume files'."
        )}

    def respond_node(state: MatchingState) -> dict[str, Any]:
        intent = state.get("intent")
        if intent in {"search", "refine"}:
            response = state.get("report", "")
            if not response:
                response = _format_shortlist(state.get("candidate_shortlist", []))
            screening = state.get("screening_results", {})
            recommendations = screening.get("round_3", {}).get("recommendations", [])
            if recommendations:
                response += "\n\n## Round 3 — Preliminary recommendations (human review required)\n"
                for item in recommendations[:10]:
                    response += f"\n- **{item['candidate_name']}**: {item['preliminary_hire_no_hire']} — {item['rationale']}"
            response += "\n\nYou can refine criteria, compare candidates, ask for ranking explanations, or generate interview questions. All recommendations require human review."
        else:
            response = state.get("response") or state.get("comparison_report") or "Done."
        return {"response": response, "messages": [AIMessage(content=response)], "workflow_status": "response_generated"}

    def human_feedback_node(state: MatchingState) -> dict[str, Any]:
        return {
            "feedback_prompt": "Review the shortlist and report. You can accept the current criteria, compare candidates, ask for an explanation, or refine requirements in your next message.",
            "workflow_status": "awaiting_human_feedback",
        }

    workflow = StateGraph(MatchingState)
    workflow.add_node("classify", classify_node)
    workflow.add_node("parse_jd", parse_jd_node)
    workflow.add_node("extract_requirements", extract_node)
    workflow.add_node("refine_requirements", refine_node)
    workflow.add_node("load_candidates", load_node)
    workflow.add_node("rank_candidates", rank_node)
    workflow.add_node("multi_round_screening", screening_node)
    workflow.add_node("generate_report", report_node)
    workflow.add_node("compare_candidates", compare_node)
    workflow.add_node("file_operations", file_ops_node)
    workflow.add_node("explain_ranking", explain_node)
    workflow.add_node("generate_interview_questions", interview_node)
    workflow.add_node("accept", accept_node)
    workflow.add_node("help", help_node)
    workflow.add_node("respond", respond_node)
    workflow.add_node("human_feedback", human_feedback_node)

    workflow.add_edge(START, "classify")
    workflow.add_conditional_edges(
        "classify",
        lambda state: state.get("intent", "help"),
        {
            "search": "parse_jd",
            "refine": "refine_requirements",
            "compare": "compare_candidates",
            "file_ops": "file_operations",
            "explain": "explain_ranking",
            "interview": "generate_interview_questions",
            "accept": "accept",
            "help": "help",
        },
    )
    workflow.add_edge("parse_jd", "extract_requirements")
    workflow.add_edge("extract_requirements", "load_candidates")
    workflow.add_edge("load_candidates", "rank_candidates")
    workflow.add_edge("rank_candidates", "multi_round_screening")
    workflow.add_edge("multi_round_screening", "generate_report")
    workflow.add_edge("generate_report", "respond")
    workflow.add_edge("refine_requirements", "rank_candidates")
    workflow.add_edge("compare_candidates", "respond")
    workflow.add_edge("file_operations", "respond")
    workflow.add_edge("explain_ranking", "respond")
    workflow.add_edge("generate_interview_questions", "respond")
    workflow.add_edge("accept", "respond")
    workflow.add_edge("help", "respond")
    workflow.add_edge("respond", "human_feedback")
    workflow.add_edge("human_feedback", END)

    graph = workflow.compile(checkpointer=checkpointer)
    return graph, connection


def invoke_agent(agent, user_query: str, thread_id: str = "recruiter-default") -> dict[str, Any]:
    """Invoke one conversational turn while retaining the thread checkpoint."""
    from langchain_core.messages import HumanMessage
    return agent.invoke(
        {"user_query": user_query, "messages": [HumanMessage(content=user_query)]},
        config={"configurable": {"thread_id": thread_id}},
    )


if __name__ == "__main__":
    print("Recruitment Agent CLI. Type 'quit' to exit.")
    agent, connection = build_graph()
    thread = "cli-recruiter-session"
    try:
        while True:
            query = input("\nRecruiter> ").strip()
            if query.lower() in {"quit", "exit"}:
                break
            try:
                result = invoke_agent(agent, query, thread)
                print("\nAgent>\n")
                print(result.get("response", "No response"))
            except Exception as exc:
                print(f"\nAgent error: {exc}")
    finally:
        connection.close()
