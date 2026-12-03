"""Page 6: Grounded Agentic AI Security Assistant."""

from __future__ import annotations

import streamlit as st

from config import LLM_CONFIG
from database.repository import SkyGuardRepository
from ui.data_service import get_assistant
from ui.styles import render_page_header

SAMPLE_PROMPTS = [
    "What objects were detected?",
    "Show all truck events.",
    "Were there any midnight alerts?",
    "Which location had the most suspicious activity?",
    "What vehicles were observed multiple times?",
    "Summarize the monitoring session.",
]


def render(repo: SkyGuardRepository) -> None:
    """Render the interactive chat interface backed by SkyGuardAssistant."""
    render_page_header(
        "AI Security Assistant",
        "Ask natural-language questions grounded strictly in SQLite frames, detections, events, and alerts.",
    )

    counts = repo.get_table_counts()
    assistant = get_assistant(repo)

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    top_l, top_r = st.columns([3, 1])
    with top_l:
        mode_label = (
            "Local Deterministic + Optional LLM (API key active)"
            if LLM_CONFIG.has_provider
            else "Local Deterministic Mode (No API key required)"
        )
        st.caption(f"Assistant Mode: **{mode_label}**")
    with top_r:
        if st.button("Clear Conversation", width="stretch"):
            st.session_state["chat_history"] = []
            assistant.reset_context()
            st.rerun()

    if counts["frames"] == 0 and counts["alerts"] == 0:
        st.warning(
            "Empty Database State: There are currently 0 frames and 0 alerts in SQLite. "
            "You can still ask questions to verify that SkyGuard AI refuses to fabricate data, "
            "or load demo patrol data from the sidebar."
        )

    # Quick-ask sample buttons
    st.markdown("**Quick Security Queries:**")
    btn_cols = st.columns(3)
    queued_prompt: str | None = None
    for idx, prompt in enumerate(SAMPLE_PROMPTS):
        with btn_cols[idx % 3]:
            if st.button(prompt, key=f"sample_q_{idx}", width="stretch"):
                queued_prompt = prompt

    # Render chat history
    for entry in st.session_state["chat_history"]:
        with st.chat_message(entry["role"]):
            st.markdown(entry["content"])

    user_prompt = st.chat_input("Ask SkyGuard AI about objects, alerts, locations, or follow-ups (e.g., 'Which location?')")
    active_prompt = queued_prompt or user_prompt

    if active_prompt:
        st.session_state["chat_history"].append({"role": "user", "content": active_prompt})
        with st.chat_message("user"):
            st.markdown(active_prompt)

        response = assistant.ask(active_prompt)
        formatted = response.format_markdown()
        st.session_state["chat_history"].append({"role": "assistant", "content": formatted})
        with st.chat_message("assistant"):
            st.markdown(formatted)
