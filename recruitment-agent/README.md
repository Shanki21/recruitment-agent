# AI Recruitment Matching Agent

A Python recruitment decision-support prototype built with **LangGraph**, **Streamlit**, **Pydantic**, **ChromaDB**, and local **Sentence Transformers** embeddings. It ingests resumes, retrieves resume chunks using semantic + BM25 hybrid search, ranks candidates against job requirements, explains evidence and gaps, compares candidates, creates interview questions, and supports iterative recruiter feedback.

> **Human-review requirement:** This is a prototype decision-support tool. It must not make, communicate, or execute final employment decisions. Scores and preliminary labels are screening signals only; a qualified recruiter must review the source resumes and independently make all decisions. Do not use protected or sensitive personal characteristics in criteria. Use synthetic/anonymized resumes during development.

## Deliverables mapped to the assignment

- **Part A — Agent architecture:** `matching_agent.py`, `state.py`, `services/requirement_extractor.py`, RAG and ranking services.
- **Part B — Interactive features:** `app.py`; same-thread conversational commands; requirement refinement; comparison and ranking explanations.
- **Part C — Advanced capabilities:** `services/candidate_analyzer.py` implements initial top-10 screening, deeper analysis and preliminary hire/no-hire signals flagged for human review.
- **State diagram:** `docs/state_machine.mmd` and `docs/architecture.md`.
- **Test scenarios:** `tests/test_conversations.py` and `docs/test_scenarios.md`.
- **Demo:** `docs/demo_script.md` (5–6 minute recording outline).

## 1. Requirements

- Windows 10/11, macOS or Linux
- Python 3.11 or 3.12 recommended
- 8 GB RAM recommended for local embeddings
- Internet required once to download `sentence-transformers/all-MiniLM-L6-v2`; after it is cached, embeddings run locally
- OpenRouter API key is optional for development: transient API errors and missing configuration fall back to the local rule-based extractor. Set `EXTRACTION_MODE=local` to avoid API calls.

## 2. Setup (Windows PowerShell)

```powershell
cd path\to\recruitment-agent
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and add your OpenRouter key if using LLM extraction. Never commit `.env` or real resumes.

For offline/local extraction:

```env
EXTRACTION_MODE=local
```

## 3. Add and index resumes

Copy `.pdf`, `.docx`, `.txt`, or `.md` resumes into `data/resumes/`. Optional sidecar metadata is supported, for example `candidate_a.pdf.json`:

```json
{
  "candidate_id": "candidate_a",
  "candidate_name": "Synthetic Candidate A",
  "allowed_roles": ["hr_recruiter", "admin"]
}
```

Generate 100 fictional resumes for a reproducible demo:

```powershell
python scripts/generate_demo_resumes.py
```

Index the local resumes into this project's own ChromaDB:

```powershell
python -m services.resume_rag
```

The database is stored under `data/chroma_db/`; it is independent of any other RAG project. Re-run the command after adding or changing resumes.

## 4. Run the application

```powershell
streamlit run app.py
```

Open the local Streamlit URL printed in the terminal. Upload resumes in the sidebar, click **Index / re-index resumes**, then paste a job description into the chat.

CLI alternative:

```powershell
python matching_agent.py
```

## 5. Example recruiter conversation

1. Paste a full JD or ask: `Find me candidates with React and 3+ years experience`.
2. `Compare the top 3 matches`.
3. `Why did candidate_001 rank higher than candidate_002?`.
4. `Generate interview questions for candidate_001`.
5. `Make AWS mandatory and rerank`.
6. `Make Redis preferred`.
7. `Accept`.

The graph keeps state per `thread_id` using SQLite checkpointing. A new conversation can be started from the sidebar.

## 6. Tests

```powershell
python -m compileall matching_agent.py state.py app.py services tools models tests
pytest -q
```

Tests use injected fake extraction/profile dependencies for graph smoke testing. They do not require a paid API call. Resume RAG integration tests use small in-memory objects where possible; the actual ChromaDB integration is exercised by the indexing/search commands above.

## 7. Screening rounds

- **Round 1:** score all accessible indexed candidate profiles and retain the top 10.
- **Round 2:** preserve detailed component scores, cited resume evidence, areas to verify and source metadata for the top 10.
- **Round 3:** issue preliminary `HIRE`, `NO_HIRE`, or `HUMAN_REVIEW` labels against explicit criteria. Every label includes a rationale and `human_review_required: true`. These are not final employment decisions.

## 8. Important implementation notes

- RAG similarity/RRF scores are not candidate match percentages.
- Candidate match scores are deterministic weighted evidence scores, normalized to the active JD criteria.
- `related_evidence` (e.g. PostgreSQL related to SQL) is not treated as explicit skill proof.
- Missing resume evidence is labelled `not_verified`; it is not proof that a person lacks the skill.
- The local fallback extractor is transparent and adds a recruiter-review ambiguity note. Always review extracted requirements before ranking.
- Ranking weights are configurable in `services/candidate_ranker.py`.

## 9. Project layout

```text
recruitment-agent/
├── app.py
├── matching_agent.py
├── state.py
├── services/
│   ├── candidate_analyzer.py
│   ├── candidate_profiles.py
│   ├── candidate_ranker.py
│   ├── llm.py
│   ├── report_generator.py
│   ├── requirement_extractor.py
│   ├── resume_rag.py
│   └── rule_based_extractor.py
├── tools/
│   ├── comparison_tools.py
│   ├── file_tools.py
│   └── interview_tools.py
├── models/schemas.py
├── data/resumes/
├── data/chroma_db/   # created at runtime
├── reports/          # generated at runtime
├── scripts/generate_demo_resumes.py
├── tests/
└── docs/
```
