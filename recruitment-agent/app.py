"""Streamlit conversational UI for the Recruitment Matching Agent."""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import streamlit as st

from matching_agent import build_graph, invoke_agent
from services.resume_rag import RESUME_DIR, index_resume_folder, inspect_collection

ROOT = Path(__file__).resolve().parent


@st.cache_resource
def get_agent():
    return build_graph(ROOT / "checkpoints.sqlite")


st.set_page_config(page_title="AI Recruitment Agent", page_icon="🧭", layout="wide")
st.title("AI Recruitment Matching Agent")
st.caption("LangGraph-powered resume search, evidence-based screening, comparison and recruiter feedback.")

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "agent_resources" not in st.session_state:
    st.session_state.agent_resources = get_agent()

agent, connection = st.session_state.agent_resources

with st.sidebar:
    st.header("Resume workspace")
    st.caption("Files are stored locally in this project's data/resumes folder.")
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    uploads = st.file_uploader(
        "Upload resumes",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
    )
    if uploads and st.button("Save uploaded resumes", use_container_width=True):
        saved = 0
        for uploaded in uploads:
            target = RESUME_DIR / Path(uploaded.name).name
            target.write_bytes(uploaded.getbuffer())
            saved += 1
        st.success(f"Saved {saved} resume file(s). Now click Index resumes.")

    if st.button("Index / re-index resumes", use_container_width=True):
        with st.spinner("Creating embeddings and indexing resumes..."):
            summary = index_resume_folder()
        st.json(summary)
        if summary.get("failures"):
            st.warning("Some files could not be indexed. See the details above.")
        else:
            st.success("Resume indexing completed.")

    if st.button("Refresh collection status", use_container_width=True):
        st.json(inspect_collection())

    st.divider()
    if st.button("Start new recruiter conversation", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.chat_history = []
        st.rerun()

    st.caption("Demo data can be generated with: python scripts/generate_demo_resumes.py")
    st.caption("Then index with: python -m services.resume_rag")

for item in st.session_state.chat_history:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])

prompt = st.chat_input("Paste a job description or ask: Compare the top 3 candidates")
if prompt:
    st.session_state.chat_history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Analyzing recruiter request..."):
            try:
                result = invoke_agent(agent, prompt, st.session_state.thread_id)
                answer = result.get("response", "The agent completed the request.")
                st.markdown(answer)
                st.session_state.last_result = result
            except Exception as exc:
                answer = f"**Agent error:** {exc}\n\nCheck that resumes are indexed and your configuration is valid."
                st.error(answer)
    st.session_state.chat_history.append({"role": "assistant", "content": answer})

if "last_result" in st.session_state:
    result = st.session_state.last_result
    shortlist = result.get("candidate_shortlist", [])
    if shortlist:
        st.subheader("Latest candidate shortlist")
        st.dataframe([
            {
                "Rank": item.get("rank"),
                "Candidate": item.get("candidate_name"),
                "Candidate ID": item.get("candidate_id"),
                "Match score": item.get("match_score"),
                "Screening signal": item.get("screening_signal"),
            }
            for item in shortlist
        ], use_container_width=True, hide_index=True)
    report_path = result.get("report_path")
    if report_path and Path(report_path).is_file():
        st.download_button(
            "Download latest candidate report",
            data=Path(report_path).read_bytes(),
            file_name=Path(report_path).name,
            mime="text/markdown",
        )

st.divider()
st.caption("Decision-support system only. Resume evidence may be incomplete or inaccurate. A recruiter must review all evidence and make every employment decision.")
