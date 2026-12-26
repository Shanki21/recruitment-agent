# Assignment Deliverable Mapping

| Brief item | Project location / demonstration |
|---|---|
| LangGraph-based agent implementation | `matching_agent.py` |
| Agent state: conversation, requirements, shortlist, reasoning | `state.py` |
| Parse JD and extract must-have vs nice-to-have | `services/requirement_extractor.py`, `models/schemas.py` |
| Search resumes with RAG | `services/resume_rag.py`, `services/candidate_profiles.py` |
| Rank candidates | `services/candidate_ranker.py` |
| Generate report | `services/report_generator.py` |
| Human feedback loop | `human_feedback` graph node + persistent `thread_id` |
| File-system tools | `tools/file_tools.py` |
| Candidate comparison | `tools/comparison_tools.py` |
| Interview questions | `tools/interview_tools.py` |
| Natural-language chat | `app.py` + `classify_intent()` |
| Iterative refinement and re-ranking | `apply_requirement_refinement()` + graph `refine_requirements` node |
| Round 1: top 10 from 100 | `services/candidate_analyzer.py` round_1 |
| Round 2: deep analysis of top 10 | `services/candidate_analyzer.py` round_2 |
| Round 3: preliminary hire/no-hire recommendation | `services/candidate_analyzer.py` round_3 (always human review) |
| Explainability | Candidate ranker, report generator, compare and explain nodes |
| State machine diagram | `docs/state_machine.svg`, `.png`, `.mmd`, `.dot` |
| Chat interface | `app.py` (Streamlit) |
| Five+ conversation-flow tests | `tests/test_conversations.py`, `tests/test_graph_smoke.py` |
| Demo video 5–6 minutes | `docs/demo_script.md` |
