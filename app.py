"""SkyGuard AI — Agentic Drone Security Operations Platform (Streamlit Entry Point)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from pages import (
    ai_assistant,
    analytics,
    event_logs,
    frame_explorer,
    live_monitoring,
    overview,
    security_alerts,
    system_health,
)
from ui.data_service import (
    clear_database_for_empty_state,
    get_repository,
    initialize_demo_data_safely,
    reload_full_demo_patrol,
)
from ui.styles import apply_soc_theme

PAGES: dict[str, Callable[[SkyGuardRepository], None]] = {
    "Overview": overview.render,
    "Live Monitoring": live_monitoring.render,
    "Event Logs": event_logs.render,
    "Security Alerts": security_alerts.render,
    "Frame Explorer": frame_explorer.render,
    "AI Security Assistant": ai_assistant.render,
    "Analytics": analytics.render,
    "System Health": system_health.render,
}


def main() -> None:
    st.set_page_config(
        page_title="SkyGuard AI | Drone Security Operations",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_soc_theme()

    try:
        repo = get_repository()
        initialize_demo_data_safely(repo)
        summary = repo.get_analytics_summary()
    except sqlite3.Error as exc:
        st.error(f"Database initialization error: {exc}")
        return

    with st.sidebar:
        st.markdown(
            '<div class="soc-brand">'
            '<div class="soc-brand-title"><span class="soc-brand-dot"></span><span>SkyGuard AI</span></div>'
            '<div class="soc-brand-sub">Drone Security Operations Center</div>'
            "</div>",
            unsafe_allow_html=True,
        )

        selected_page = st.radio(
            "Navigation",
            list(PAGES.keys()),
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown(
            f"<hr style='border-color:rgba(148,163,184,0.16); margin:0.75rem 0;'/>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div style='font-size:0.72rem; text-transform:uppercase; letter-spacing:0.06em; color:{THEME.text_muted}; margin-bottom:0.25rem;'>Live SQLite Snapshot</div>"
            f"<div style='font-size:0.84rem; color:{THEME.text_primary}; margin-bottom:0.65rem;'>"
            f"Frames: <strong>{summary['total_frames']}</strong> &nbsp;·&nbsp; "
            f"Objects: <strong>{summary['total_objects']}</strong> &nbsp;·&nbsp; "
            f"Open Alerts: <strong>{summary['open_alerts']}</strong></div>",
            unsafe_allow_html=True,
        )

        if st.button("Refresh Monitoring Data", width="stretch"):
            st.rerun()
        if st.button("Reload 32-Frame Demo", width="stretch"):
            reload_full_demo_patrol(repo)
            st.rerun()
        if st.button("Clear DB (Empty State)", width="stretch"):
            clear_database_for_empty_state(repo)
            st.rerun()

        st.markdown(
            '<div class="soc-about-box">'
            '<div style="font-weight:700; color:#F8FAFC; margin-bottom:3px;">About Project</div>'
            '<div>SkyGuard AI – Agentic Drone Security Analyst</div>'
            '<div style="color:#94A3B8; margin-top:2px;">Developed by: <strong style="color:#E2E8F0;">Ambati Ganga Siva Sai Pranav</strong></div>'
            '<div style="margin-top:6px; display:flex; gap:10px; flex-wrap:wrap;">'
            '<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank">GitHub Repo</a>'
            '<span>·</span>'
            '<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank">Live Demo</a>'
            "</div>"
            '<div style="margin-top:6px; font-size:0.7rem; color:#64748B;">'
            "Simulated drone observations &amp; telemetry persisted in SQLite."
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    try:
        PAGES[selected_page](repo)
    except Exception as exc:
        st.error(f"Error rendering {selected_page}: {exc}")


if __name__ == "__main__":
    main()
