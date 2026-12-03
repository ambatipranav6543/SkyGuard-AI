"""SKYGUARD 2.0 — Autonomous Aerial Intelligence Operations Platform."""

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
from ui.styles import ICONS, apply_soc_theme, render_top_mission_bar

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

PAGE_LABELS: dict[str, str] = {
    "Overview": "Command Center",
    "Live Monitoring": "Live Drone Operations",
    "Event Logs": "Event Intelligence",
    "Security Alerts": "Security Incidents",
    "Frame Explorer": "Frame Investigation",
    "AI Security Assistant": "AI Intelligence",
    "Analytics": "Analytics",
    "System Health": "System Diagnostics",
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
        sev_breakdown = repo.get_alert_severity_breakdown()
        telemetry_rows = repo.list_telemetry(limit=500)
        latest_tel = telemetry_rows[-1] if telemetry_rows else None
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

        st.markdown(
            f"<div class='sg-mono' style='font-size:0.64rem; text-transform:uppercase; "
            f"letter-spacing:0.08em; color:{THEME.text_muted}; margin-bottom:0.25rem;'>Operations Modules</div>",
            unsafe_allow_html=True,
        )

        selected_page = st.radio(
            "Navigation",
            list(PAGES.keys()),
            format_func=lambda key: PAGE_LABELS.get(key, key),
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown(
            f"<hr style='border-color:{THEME.border_tactical}; margin:0.75rem 0;'/>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<div class='sg-mono' style='font-size:0.64rem; text-transform:uppercase; "
            f"letter-spacing:0.08em; color:{THEME.text_muted}; margin-bottom:0.25rem;'>SQLite Telemetry Store</div>"
            f"<div class='sg-mono' style='font-size:0.77rem; color:{THEME.text_primary}; margin-bottom:0.65rem;'>"
            f"FRM: <strong style='color:{THEME.accent_orange};'>{summary['total_frames']}</strong> &nbsp;|&nbsp; "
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
            f'<div style="font-weight:700; color:{THEME.text_primary}; margin-bottom:3px;">MISSION PROFILE</div>'
            "<div>SkyGuard AI — Agentic Drone Security Analyst</div>"
            f'<div style="margin-top:2px;">Developer: <strong style="color:{THEME.text_primary};">Ambati Ganga Siva Sai Pranav</strong></div>'
            '<div style="margin-top:6px; display:flex; gap:8px; flex-wrap:wrap;">'
            '<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank">GitHub</a>'
            "<span>/</span>"
            '<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank">Live App</a>'
            "</div>"
            f'<div style="margin-top:6px; font-size:0.68rem; color:{THEME.text_muted};">'
            "Simulated drone observations &amp; telemetry indexed in SQLite."
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    open_critical = int(sev_breakdown.get("Critical", 0))
    open_elevated = int(sev_breakdown.get("High", 0) + sev_breakdown.get("Medium", 0))
    if summary["total_frames"] == 0:
        posture_label = "STANDBY"
        posture_color = THEME.text_muted
    elif open_critical:
        posture_label = "CRITICAL POSTURE"
        posture_color = THEME.status_critical
    elif open_elevated:
        posture_label = "ELEVATED WATCH"
        posture_color = THEME.status_warning
    else:
        posture_label = "NOMINAL"
        posture_color = THEME.status_normal

    drone_id = latest_tel["drone_id"] if latest_tel else "SKYGUARD-DRONE-01"
    flight_mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
    session_label = (
        f"PATROL-DEC03 · {summary['total_frames']}/32 FRM"
        if summary["total_frames"]
        else "NO ACTIVE SESSION"
    )
    render_top_mission_bar(
        posture_label=posture_label,
        posture_color=posture_color,
        drone_id=drone_id,
        flight_mode=flight_mode,
        session_label=session_label,
        open_alerts=summary["open_alerts"],
        critical_alerts=open_critical,
    )

    try:
        PAGES[selected_page](repo)
    except Exception as exc:
        st.error(f"Error rendering {selected_page}: {exc}")


if __name__ == "__main__":
    main()
