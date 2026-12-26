# Submission Checklist

- [ ] Install dependencies from `requirements.txt`.
- [ ] Configure `.env` or set `EXTRACTION_MODE=local`.
- [ ] Generate or add at least 100 synthetic/anonymized resumes.
- [ ] Index resumes into the project's own ChromaDB.
- [ ] Run `python -m compileall matching_agent.py state.py app.py services tools models tests`.
- [ ] Run `pytest -q` and capture the actual output.
- [ ] Start `streamlit run app.py` and verify a new JD search.
- [ ] Verify top-10 output, detailed report, comparison, questions and requirement refinement.
- [ ] Render `docs/state_machine.mmd` for the architecture submission.
- [ ] Record a 5–6 minute demo using `docs/demo_script.md`.
- [ ] Remove API keys, private resumes, ChromaDB and local checkpoints from the submission archive.
- [ ] Include this README and the `docs/` folder in the final submission.

Do not mark an item complete until it has been run or recorded successfully in the target environment.
