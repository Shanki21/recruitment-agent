# Conversation and Test Scenarios

Use one conversation thread unless stated otherwise. Index synthetic demo resumes first.

1. **New search:** Paste a Backend Developer JD requiring Node.js, JavaScript, SQL, REST APIs and 3+ years. Expected: requirements are extracted, resumes searched, full candidate ranking produced, top 10 listed, report saved.
2. **Natural-language search:** `Find candidates with React and 3+ years experience`. Expected: the intent router selects a new search; local fallback recognizes explicit skill and experience terms when the LLM is unavailable.
3. **Iterative refinement:** After a search, type `Make AWS mandatory and rerank`. Expected: AWS moves to must-have, candidates are rescored, ranking history records the refinement.
4. **Compare:** Type `Compare the top 3 matches`. Expected: side-by-side scores, skill status and experience comparison.
5. **Explain ranking:** Type `Why did candidate_001 rank higher than candidate_002?`. Expected: scores, strengths and areas requiring verification are shown.
6. **Interview questions:** Type `Generate interview questions for candidate_001`. Expected: questions are linked to evidenced, related or unverified skills and responsibilities.
7. **Human feedback:** Type `Accept`. Expected: the agent records acceptance of the reviewed criteria/shortlist and explicitly states that no hiring action was executed.

## Automated tests

- `test_requirement_rules.py`: deterministic JD parsing/post-processing.
- `test_candidate_profiles.py`: group resume chunks into profiles.
- `test_candidate_ranker.py`: score candidates, related evidence and rank order.
- `test_analysis_tools.py`: report/comparison/interview question generation.
- `test_conversations.py`: intent detection and requirement refinement (five-plus flows).
- `test_screening.py`: round 1 top-10, round 2 deep analysis, round 3 recommendations.
- `test_graph_smoke.py`: graph execution with injected fake extractor and profile loader; no API request required.
