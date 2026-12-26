"""Run a one-shot JD extraction and candidate ranking demo."""
from services.requirement_extractor import extract_job_requirements
from services.candidate_profiles import get_all_candidate_profiles
from services.candidate_ranker import rank_candidates

JD_PATH = "examples/backend_developer_jd.txt"


def main():
    with open(JD_PATH, "r", encoding="utf-8") as handle:
        jd = handle.read()
    print("Extracting job requirements...")
    requirements = extract_job_requirements(jd)
    print("Loading candidate profiles...")
    profiles = get_all_candidate_profiles()
    if not profiles:
        print("No candidates found. Add resumes to data/resumes and run python -m services.resume_rag")
        return
    ranked = rank_candidates(profiles, requirements, top_k=10)
    print("\n========== CANDIDATE RANKINGS ==========")
    for item in ranked:
        print(f"\nRank: {item['rank']}\nCandidate: {item['candidate_name']}\nID: {item['candidate_id']}\nScore: {item['match_score']}\nSignal: {item['screening_signal']}")
        print("\nStrengths:")
        for value in item["strengths"]:
            print("-", value)
        print("\nAreas to verify:")
        for value in item["areas_to_verify"]:
            print("-", value)


if __name__ == "__main__":
    main()
