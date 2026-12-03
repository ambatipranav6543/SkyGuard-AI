"""Page 6: Grounded AI Intelligence Investigation Workspace."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from agents.tools import SecurityDataTools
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

FOLLOWUP_PROMPTS = [
    "Which location had the most?",
    "Were there any critical alerts there?",
]


def _build_evidence_snapshot(repo: SkyGuardRepository, response: Any) -> dict[str, Any]:
    """Fetch SQLite frames and detections backing an AssistantResponse."""
    frame_rows: list[dict[str, Any]] = []
    det_rows: list[dict[str, Any]] = []
    seen_frames: set[str] = set()

    for fid in response.supporting_frame_ids:
        if fid in seen_frames:
            continue
        seen_frames.add(fid)
        frame = repo.get_frame(fid)
        if frame:
            frame_rows.append(
                {
                    "frame_id": frame["frame_id"],
                    "timestamp": frame["timestamp"],
                    "location": frame["location"],
                    "classification": frame["event_classification"],
                    "confidence": frame["confidence"],
                }
            )
        for det in repo.get_detections_for_frame(fid):
            det_rows.append(
                {
                    "frame_id": det["frame_id"],
                    "object": det["object_label"],
                    "type": det["object_type"],
                    "identifier": det.get("identifier") or "None",
                    "confidence": det["confidence"],
                }
            )

    return {
        "answer": response.answer,
        "tool_used": response.tool_used,
        "mode": response.mode,
        "confidence_or_uncertainty": response.confidence_or_uncertainty,
        "recommendation": response.recommendation,
        "supporting_frame_ids": list(response.supporting_frame_ids),
        "timestamps": list(response.timestamps),
        "locations": list(response.locations),
        "frame_rows": frame_rows,
        "det_rows": det_rows,
    }


def render(repo: SkyGuardRepository) -> None:
    """Render the AI Intelligence investigation workspace with live SQLite evidence panel."""
    render_page_header(
        "AI Intelligence",
        "Evidence-grounded security analyst querying SQLite frames, detections, events, and alerts with contextual follow-ups.",
        icon_name="ai",
    )

    counts = repo.get_table_counts()
    assistant = get_assistant(repo)

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []
    if "ai_evidence_history" not in st.session_state:
        st.session_state["ai_evidence_history"] = []

    is_llm = LLM_CONFIG.has_provider
    mode_title = "LLM-ENHANCED + SQLITE GROUNDED" if is_llm else "LOCAL DETERMINISTIC · SQLITE GROUNDED"
    mode_sub = (
        "Optional API key detected; SQLite evidence remains strictly separated from LLM phrasing."
        if is_llm
        else "Zero external API key required — deterministic SQLite tool orchestration is active."
    )
    pill = status_pill_html("Active" if is_llm else "Connected")

    top_l, top_r = st.columns([4.0, 1.0])
    with top_l:
        st.markdown(
            f'<div class="sg-card" style="padding:0.7rem 1rem; margin-bottom:0.65rem; border-left: 3px solid {THEME.status_normal};">'
            '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">'
            f'<div><strong class="sg-mono" style="font-size:0.8rem; color:{THEME.text_primary};">{html.escape(mode_title)}</strong>'
            f'<div style="font-size:0.78rem; color:{THEME.text_muted}; margin-top:2px;">{html.escape(mode_sub)}</div></div>'
            f'<div style="display:flex; gap:0.4rem; align-items:center;">'
            f'<span class="sg-pill" style="background:{THEME.bg_primary}; color:{THEME.accent_steel}; border:1px solid {THEME.border_tactical};">ZERO FABRICATION</span>'
            f"{pill}</div>"
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with top_r:
        st.markdown("<div style='height:0.25rem;'></div>", unsafe_allow_html=True)
        if st.button("Clear Conversation", width="stretch"):
            st.session_state["chat_history"] = []
            st.session_state["ai_evidence_history"] = []
            assistant.reset_context()
            st.rerun()

    if counts["frames"] == 0 and counts["alerts"] == 0:
        st.warning(
            "Empty Database State: SQLite currently holds 0 frames and 0 alerts. "
            "Queries will faithfully report zero records without fabricating events."
        )

    exec_summary = SecurityDataTools(repo).get_one_sentence_summary()
    st.markdown(
        f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_orange}; padding:0.65rem 1rem; margin-bottom:0.65rem;">'
        f'<div class="sg-mono" style="font-size:0.64rem; font-weight:700; color:{THEME.accent_orange}; text-transform:uppercase; letter-spacing:0.08em;">'
        'One-Sentence AI Patrol Summary · Verified SQLite Snapshot</div>'
        f'<div style="font-size:0.84rem; color:{THEME.text_primary}; margin-top:3px;">{html.escape(exec_summary)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    render_section_title(
        "Investigation Prompt Suggestions",
        "Start an inquiry or chain follow-ups like 'Which location had the most?' -> 'Were there any critical alerts there?'",
    )
    btn_cols = st.columns(3)
    queued_prompt: str | None = None
    for idx, prompt in enumerate(SAMPLE_PROMPTS):
        with btn_cols[idx % 3]:
            if st.button(prompt, key=f"sample_q_{idx}", width="stretch"):
                queued_prompt = prompt

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)

    col_chat, col_evidence = st.columns([1.42, 1.0])

    user_prompt = st.chat_input(
        "Ask SKYGUARD AI about trucks, people, time windows, alerts, or follow-ups (e.g., 'Which location had the most?')"
    )
    active_prompt = queued_prompt or user_prompt

    if active_prompt:
        st.session_state["chat_history"].append({"role": "user", "content": active_prompt})
        response = assistant.ask(active_prompt)
        formatted = response.format_markdown()
        snapshot = _build_evidence_snapshot(repo, response)
        snapshot["question"] = active_prompt
        st.session_state["chat_history"].append({"role": "assistant", "content": formatted})
        st.session_state["ai_evidence_history"].append(snapshot)

    with col_chat:
        render_section_title("Investigation Conversation", f"{len(st.session_state['ai_evidence_history'])} turn(s) logged")
        with st.container(height=460, border=True):
            if not st.session_state["chat_history"]:
                st.caption("Select an investigation prompt above or ask a question below to begin.")
            for entry in st.session_state["chat_history"]:
                with st.chat_message(entry["role"]):
                    st.markdown(entry["content"])

        if st.session_state["ai_evidence_history"]:
            f_cols = st.columns(2)
            for idx, fp in enumerate(FOLLOWUP_PROMPTS):
                with f_cols[idx]:
                    if st.button(f"Follow-up: {fp}", key=f"followup_q_{idx}", width="stretch"):
                        st.session_state["chat_history"].append({"role": "user", "content": fp})
                        response = assistant.ask(fp)
                        formatted = response.format_markdown()
                        snapshot = _build_evidence_snapshot(repo, response)
                        snapshot["question"] = fp
                        st.session_state["chat_history"].append({"role": "assistant", "content": formatted})
                        st.session_state["ai_evidence_history"].append(snapshot)
                        st.rerun()

    with col_evidence:
        render_section_title("Evidence Panel", "Retrieved SQLite records & confidence")
        ev_history = st.session_state["ai_evidence_history"]
        if not ev_history:
            st.markdown(
                '<div class="sg-card">'
                f'<div class="sg-mono" style="font-size:0.75rem; font-weight:700; color:{THEME.accent_steel};">AWAITING INVESTIGATION QUERY</div>'
                f'<p style="font-size:0.82rem; color:{THEME.text_muted}; margin:0.45rem 0 0 0;">'
                "Submit an investigation prompt or click a suggested question. This panel displays exact SQLite supporting frames, "
                "detection confidence scores, timestamps, and executed tool calls."
                "</p>"
                "</div>",
                unsafe_allow_html=True,
            )
        else:
            latest = ev_history[-1]
            refs = ", ".join(latest["supporting_frame_ids"]) or "None"
            locs = ", ".join(latest["locations"]) or "None"
            st.markdown(
                f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_steel};">'
                f'<div class="sg-mono" style="font-size:0.71rem; color:{THEME.text_muted}; text-transform:uppercase;">Latest Tool Verification</div>'
                f'<div style="font-size:0.82rem; color:{THEME.text_primary}; margin-top:5px; line-height:1.55;">'
                f'<strong>Tool Executed:</strong> <code>{html.escape(latest["tool_used"])}</code><br/>'
                f'<strong>Mode:</strong> <code>{html.escape(latest["mode"])}</code><br/>'
                f'<strong>Zones Cited:</strong> {html.escape(locs)}<br/>'
                f'<strong>Frame References:</strong> <code>{html.escape(refs)}</code><br/>'
                f'<strong>Confidence / Uncertainty:</strong> {html.escape(latest["confidence_or_uncertainty"])}'
                "</div>"
                "</div>",
                unsafe_allow_html=True,
            )

            render_section_title("Supporting Frame References", f"{len(latest['frame_rows'])} SQLite row(s)")
            if not latest["frame_rows"]:
                st.caption("0 matching SQLite frame records returned for this query.")
            else:
                st.dataframe(pd.DataFrame(latest["frame_rows"]), width="stretch", hide_index=True)

            if latest["det_rows"]:
                render_section_title("Retrieved Object Detections", f"{len(latest['det_rows'])} record(s)")
                st.dataframe(pd.DataFrame(latest["det_rows"]), width="stretch", hide_index=True)

            render_section_title("Investigation History", f"{len(ev_history)} turn(s)")
            hist_df = pd.DataFrame(
                [
                    {
                        "turn": idx + 1,
                        "query": item["question"],
                        "tool": item["tool_used"],
                        "frames": len(item["supporting_frame_ids"]),
                    }
                    for idx, item in enumerate(ev_history)
                ]
            )
            st.dataframe(hist_df, width="stretch", hide_index=True)
