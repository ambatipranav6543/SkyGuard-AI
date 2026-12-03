"""SKYGUARD — Autonomous Aerial Intelligence Command Center (Streamlit Entry Point)."""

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
from ui.styles import ICONS, apply_soc_theme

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
        page_title="SKYGUARD | Autonomous Aerial Intelligence",
        page_icon="🛰️",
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
            '<div class="sg-brand">'
            f'<div class="sg-brand-row">{ICONS["drone"]}<span>SKYGUARD</span></div>'
            '<div class="sg-brand-sub">Autonomous Aerial Intelligence</div>'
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
            f"<hr style='border-color:{THEME.border_tactical}; margin:0.75rem 0;'/>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div style='font-family:JetBrains Mono,monospace; font-size:0.68rem; text-transform:uppercase; "
            f"letter-spacing:0.08em; color:{THEME.text_muted}; margin-bottom:0.25rem;'>SQLite Telemetry Link</div>"
            f"<div style='font-family:JetBrains Mono,monospace; font-size:0.78rem; color:{THEME.text_primary}; margin-bottom:0.65rem;'>"
            f"FRM: <strong style='color:{THEME.accent_lime};'>{summary['total_frames']}</strong> &nbsp;|&nbsp; "
            f"OBJ: <strong>{summary['total_objects']}</strong> &nbsp;|&nbsp; "
            f"ALR: <strong style='color:{THEME.status_critical if summary['open_alerts'] else THEME.status_normal};'>{summary['open_alerts']}</strong></div>",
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
            '<div class="sg-about-box">'
            '<div style="font-weight:700; color:#F0F1E8; margin-bottom:3px;">SYSTEM DOSSIER</div>'
            "<div>SkyGuard AI — Agentic Drone Security Analyst</div>"
            '<div style="margin-top:2px;">Developer: <strong>Ambati Ganga Siva Sai Pranav</strong></div>'
            '<div style="margin-top:6px; display:flex; gap:8px; flex-wrap:wrap;">'
            '<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank">GitHub</a>'
            "<span>/</span>"
            '<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank">Live App</a>'
            "</div>"
            '<div style="margin-top:6px; font-size:0.68rem; color:#A5B09E;">'
            "Simulated drone observations &amp; telemetry indexed in SQLite."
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
