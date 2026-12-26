# Architecture and State Design

## State

`MatchingState` is a `TypedDict` stored by LangGraph. It includes message history, current recruiter query, JD text, extracted requirements, extraction source, RAG search results, candidate profiles, full rankings, top-10 shortlist, round results, ranking history, reports, comparisons, interview questions, feedback and workflow status.

The `messages` field uses LangGraph's `add_messages` reducer. The SQLite checkpointer uses `thread_id` to keep separate recruiter conversations persistent across Streamlit reruns.

## Graph nodes

| Node | Responsibility |
|---|---|
| classify | Identify search, refine, compare, explain, interview, accept or help intent |
| parse_jd | Set the current JD from the recruiter turn |
| extract_requirements | Extract and validate structured requirements (LLM with local fallback) |
| refine_requirements | Apply explicit criterion changes without losing the previous shortlist context |
| load_candidates | Ensure local ChromaDB is indexed, load all accessible profiles and save hybrid retrieval evidence |
| rank_candidates | Score every candidate with deterministic evidence rules |
| multi_round_screening | Create initial top 10, deep-analysis records and preliminary human-review recommendations |
| generate_report | Save a detailed Markdown report for the top-ranked candidate |
| compare_candidates | Build side-by-side comparison for selected/top candidates |
| explain_ranking | Explain ranking, score and evidence differences |
| generate_interview_questions | Produce questions tied to candidate evidence and JD requirements |
| respond | Return response, append assistant message and prompt for human feedback |

## Retrieval

Resume documents are loaded from `data/resumes/`, split into heading-aware chunks, embedded using `sentence-transformers/all-MiniLM-L6-v2`, and stored in this project's independent persistent ChromaDB at `data/chroma_db/`. Semantic retrieval and BM25-style keyword retrieval are merged with Reciprocal Rank Fusion.

For the initial top-10 screen, all accessible candidate profiles are scored so that retrieval top-k chunk limits do not silently exclude candidates. Hybrid search results are retained as retrieval trace data.

## Ranking and explainability

Default weights are defined in `services/candidate_ranker.py`: mandatory skills 40, experience 25, preferred skills 15, responsibilities 15 and formal qualifications 5. Scores are normalized over criteria present in the JD. Exact evidence, related evidence and unverified criteria are distinct statuses. These are configurable screening signals, not predictions of job performance.

## Multi-round screening

1. Round 1 ranks all accessible profiles and selects up to 10.
2. Round 2 preserves detailed component scores, evidence, strengths, gaps and source metadata for those candidates.
3. Round 3 emits preliminary HIRE / NO_HIRE / HUMAN_REVIEW recommendations, a rationale and `human_review_required=true`. It never performs an employment action.

## Human feedback

The graph ends each turn with a review prompt. The next recruiter message is processed on the same `thread_id`; explicit refinements update the stored criteria and re-run ranking. A different thread ID starts a separate recruiter conversation.
