"""SkyGuard AI — Agentic Drone Security Operations Dashboard (Streamlit Entry Point)."""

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
        page_title="SkyGuard AI | Security Operations",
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
            f"""
            <div style="padding:0.25rem 0 0.75rem 0; border-bottom:1px solid {THEME.border_subtle}; margin-bottom:0.75rem;">
                <div style="font-size:1.25rem; font-weight:700; color:{THEME.text_primary};">SkyGuard AI</div>
                <div style="font-size:0.78rem; color:{THEME.accent_cyan};">Agentic Drone Security Analyst</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        selected_page = st.radio(
            "Navigation",
            list(PAGES.keys()),
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown(f"<hr style='border-color:{THEME.border_subtle}; margin:0.9rem 0;'/>", unsafe_allow_html=True)
        st.markdown("**Live Database Snapshot**")
        st.caption(
            f"Frames: **{summary['total_frames']}** · Objects: **{summary['total_objects']}** · Open Alerts: **{summary['open_alerts']}**"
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
            f"""
            <div style="margin-top:1.1rem; font-size:0.74rem; color:{THEME.text_muted};">
                Observations are simulated drone patrol descriptions stored in SQLite.
            </div>
            """,
            unsafe_allow_html=True,
        )

    try:
        PAGES[selected_page](repo)
    except Exception as exc:
        st.error(f"Error rendering {selected_page}: {exc}")


if __name__ == "__main__":
    main()
