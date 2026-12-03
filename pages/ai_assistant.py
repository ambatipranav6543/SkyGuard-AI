"""Page 6: Grounded Agentic AI Security Assistant."""

from __future__ import annotations

import html

import streamlit as st

from config import LLM_CONFIG, THEME
from database.repository import SkyGuardRepository
from ui.data_service import get_assistant
from ui.styles import render_page_header, render_section_title, status_pill_html

SAMPLE_PROMPTS = [
    "What objects were detected?",
    "Show all truck events.",
    "Which vehicles appeared at multiple locations?",
    "Were there any midnight alerts?",
    "What happened between 10 PM and midnight?",
    "Which areas require further investigation?",
]


def render(repo: SkyGuardRepository) -> None:
    """Render the conversational AI assistant backed strictly by SQLite evidence."""
    render_page_header(
        "AI Security Assistant",
        "Conversational drone security analyst retrieving real SQLite frames, detections, events, and alerts.",
        icon_name="ai",
    )

    counts = repo.get_table_counts()
    assistant = get_assistant(repo)

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    is_llm = LLM_CONFIG.has_provider
    mode_title = "LLM-ENHANCED + SQLITE GROUNDED" if is_llm else "LOCAL FALLBACK MODE · SQLITE GROUNDED"
    mode_sub = (
        "Optional API key detected; verified SQLite evidence remains separated from AI synthesis."
        if is_llm
        else "No external API key required — deterministic SQLite-grounded tool reasoning is active."
    )
    pill = status_pill_html("Active" if is_llm else "Connected")

    top_l, top_r = st.columns([3.8, 1.0])
    with top_l:
        st.markdown(
            f'<div class="sg-card" style="padding:0.7rem 1rem; margin-bottom:0.65rem; border-left: 3px solid {THEME.status_normal};">'
            '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">'
            f'<div><strong class="sg-mono" style="font-size:0.82rem; color:{THEME.text_primary};">{html.escape(mode_title)}</strong>'
            f'<div style="font-size:0.78rem; color:{THEME.text_muted}; margin-top:2px;">{html.escape(mode_sub)}</div></div>'
            f'<div style="display:flex; gap:0.4rem; align-items:center;">'
            f'<span class="sg-pill" style="color:{THEME.accent_lime}; border-color:{THEME.border_tactical};">EVIDENCE LOCKED</span>'
            f"{pill}</div>"
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with top_r:
        st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
        if st.button("Clear Conversation", width="stretch"):
            st.session_state["chat_history"] = []
            assistant.reset_context()
            st.rerun()

    if counts["frames"] == 0 and counts["alerts"] == 0:
        st.warning(
            "Empty Database State: SQLite currently contains 0 frames and 0 alerts. "
            "Questions will accurately report zero records without fabricating events."
        )

    render_section_title(
        "Quick Investigation Queries",
        "Supports multi-turn follow-ups like 'Which location had the most?' and 'Were there any critical alerts there?'",
    )
    btn_cols = st.columns(3)
    queued_prompt: str | None = None
    for idx, prompt in enumerate(SAMPLE_PROMPTS):
        with btn_cols[idx % 3]:
            if st.button(prompt, key=f"sample_q_{idx}", width="stretch"):
                queued_prompt = prompt

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)

    for entry in st.session_state["chat_history"]:
        with st.chat_message(entry["role"]):
            st.markdown(entry["content"])

    user_prompt = st.chat_input(
        "Ask SkyGuard AI about trucks, people, time windows, alerts, or follow-ups (e.g., 'Which location had the most?')"
    )
    active_prompt = queued_prompt or user_prompt

    if active_prompt:
        st.session_state["chat_history"].append({"role": "user", "content": active_prompt})
        with st.chat_message("user"):
            st.markdown(active_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Retrieving and analyzing SQLite security evidence..."):
                response = assistant.ask(active_prompt)
                formatted = response.format_markdown()
            st.session_state["chat_history"].append({"role": "assistant", "content": formatted})
            st.markdown(formatted)
