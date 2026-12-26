"""Run the end-to-end candidate analysis demo without the chat UI."""
from pathlib import Path

from services.requirement_extractor import extract_job_requirements
from services.candidate_profiles import get_all_candidate_profiles
from services.candidate_analyzer import run_multi_round_screening
from services.report_generator import generate_candidate_report
from tools.comparison_tools import compare_candidates
from tools.interview_tools import generate_interview_questions

ROOT = Path(__file__).resolve().parent
JD_PATH = ROOT / "examples" / "backend_developer_jd.txt"


def main():
    print("Extracting job requirements...")
    requirements = extract_job_requirements(JD_PATH.read_text(encoding="utf-8"))
    print("Loading candidate profiles...")
    profiles = get_all_candidate_profiles()
    if not profiles:
        print("No candidate profiles found. Add resumes to data/resumes and index them with python -m services.resume_rag")
        return

    print("Candidates found:", len(profiles))
    print("Running three-round screening...")
    screening = run_multi_round_screening(profiles, requirements, top_k=10)
    ranked = screening["round_1"]["ranked_candidates"]
    shortlist = screening["round_1"]["shortlist"]

    print("\n========== CANDIDATE SHORTLIST ==========")
    for item in shortlist:
        print(item["rank"], item["candidate_name"], item["match_score"])

    top_id = shortlist[0]["candidate_id"]
    report = generate_candidate_report(top_id, ranked, profiles)
    print("\nDetailed report saved:", report["report_path"])

    questions = generate_interview_questions(top_id, ranked, requirements, max_questions=10)
    print("\n========== INTERVIEW QUESTIONS ==========")
    for item in questions["questions"]:
        print(f"Q{item['question_number']}: {item['question']}")

    if len(shortlist) >= 2:
        ids = [item["candidate_id"] for item in shortlist[:3]]
        comparison = compare_candidates(ids, ranked)
        comparison_path = ROOT / "reports" / "candidate_comparison.md"
        comparison_path.parent.mkdir(parents=True, exist_ok=True)
        comparison_path.write_text(comparison["comparison_report"], encoding="utf-8")
        print("\nComparison saved:", comparison_path)
    else:
        print("\nOnly one candidate is indexed. Add at least two resumes to test comparison.")

    print("\n========== ROUND 3 RECOMMENDATIONS ==========")
    for item in screening["round_3"]["recommendations"]:
        print(item["candidate_name"], item["preliminary_hire_no_hire"], "Human review required:", item["human_review_required"])


if __name__ == "__main__":
    main()
