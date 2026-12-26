# 5–6 Minute Demo Video Script

## 0:00–0:35 — Introduction
"This is an AI Recruitment Matching Agent built with LangGraph. It accepts job descriptions and conversational recruiter requests, searches resume documents using local hybrid RAG, ranks candidate evidence, generates reports and questions, and retains recruiter feedback. It is a decision-support prototype; final employment decisions remain with a human recruiter."

## 0:35–1:15 — Architecture
Show `docs/state_machine.mmd` rendered in VS Code/Markdown preview. Point out the state, nodes, conditional intent routing, SQLite checkpointing and resume RAG.

## 1:15–2:00 — Resume ingestion and extraction
Show `data/resumes/`, run `python -m services.resume_rag`, then paste a job description into Streamlit. Show required/preferred criteria and note whether extraction used the LLM or local fallback.

## 2:00–2:50 — Initial top-10 screen
Show the shortlist table. Explain that the first round scores all indexed candidate profiles and keeps the top 10. Open the detailed candidate report in `reports/` and show exact evidence, related evidence and not-verified areas.

## 2:50–3:35 — Compare and interview
In the same chat thread, ask `Compare the top 3 matches`; show score and evidence table. Then ask `Generate interview questions for candidate_001` and show tailored questions.

## 3:35–4:30 — Iterative refinement
Ask `Make AWS mandatory and rerank`. Show that the requirement changes and the candidate order/score can change. Explain that the same thread retains requirements and ranking history.

## 4:30–5:15 — Three rounds and human feedback
Show the round-1 top 10, round-2 deep evidence records and round-3 preliminary HIRE / NO_HIRE / HUMAN_REVIEW signals. Emphasize `human_review_required=true` and that the app does not execute an employment decision. Type `Accept` to demonstrate the feedback path.

## 5:15–5:50 — Tests and conclusion
Run `pytest -q`; show the passing test summary. Mention that synthetic resumes are used for the demonstration, ChromaDB and embeddings run locally, and API rate limiting activates a clearly labelled local extractor fallback.
