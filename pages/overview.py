"""Page 1: Security Operations Overview."""

from __future__ import annotations

import html
import pandas as pd
import plotly.express as px
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import render_kpi_card, render_page_header, severity_badge_html, style_plotly_figure


def render(repo: SkyGuardRepository) -> None:
    """Render the Overview dashboard page."""
    render_page_header(
        "Security Operations Overview",
        "Real-time property security posture derived from SQLite patrol frames, detections, and alerts.",
    )

    summary = repo.get_analytics_summary()
    sev_breakdown = repo.get_alert_severity_breakdown()
    events = repo.list_events(limit=500)
    alerts = repo.list_alerts(limit=50)

    # Dynamic Security Status Banner
    open_alerts = [a for a in alerts if a["status"] == "open"]
    open_critical = sum(1 for a in open_alerts if a["severity"].lower() == "critical")
    open_elevated = sum(1 for a in open_alerts if a["severity"].lower() in {"high", "medium", "warning"})

    if summary["total_frames"] == 0:
        status_label = "IDLE / NO DATA"
        status_color = THEME.text_muted
        status_msg = "Database is currently empty. Load the simulated patrol or start Live Monitoring."
    elif open_critical > 0:
        status_label = "CRITICAL ALERT ACTIVE"
        status_color = THEME.status_critical
        status_msg = f"{open_critical} open Critical alert(s) require immediate security operator attention."
    elif open_elevated > 0:
        status_label = "ELEVATED WATCH"
        status_color = THEME.status_warning
        status_msg = f"{open_elevated} open High/Medium alert(s) awaiting review."
    else:
        status_label = "ALL ZONES NORMAL"
        status_color = THEME.status_normal
        status_msg = "No open elevated security alerts across monitored zones."

    st.markdown(
        f"""
        <div class="soc-banner" style="border-left: 5px solid {status_color};">
            <div>
                <div style="font-size:0.78rem; color:{THEME.text_muted}; text-transform:uppercase;">Property Security Status</div>
                <div style="font-size:1.05rem; font-weight:700; color:{status_color};">{html.escape(status_label)}</div>
                <div style="font-size:0.88rem; color:{THEME.text_primary}; margin-top:2px;">{html.escape(status_msg)}</div>
            </div>
            <div>{severity_badge_html('Critical' if open_critical else ('Medium' if open_elevated else 'Informational'))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Frames Processed", summary["total_frames"], "Simulated patrol frames", THEME.accent_cyan)
    with c2:
        render_kpi_card("People Detected", summary["person_count"], "Person observation events", THEME.status_warning)
    with c3:
        render_kpi_card("Vehicles Detected", summary["vehicle_count"], "Cars, trucks & vans", THEME.status_normal)
    with c4:
        render_kpi_card(
            "Active Open Alerts",
            summary["open_alerts"],
            f"Critical: {sev_breakdown['Critical']} | High: {sev_breakdown['High']}",
            THEME.status_critical if summary["critical_alerts"] > 0 else THEME.status_normal,
        )

    st.markdown("<div style='height: 0.9rem;'></div>", unsafe_allow_html=True)

    if not events:
        st.info("No patrol events recorded yet. Use the sidebar or Live Monitoring page to load simulated data.")
        return

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.subheader("Event Timeline")
        df_events = pd.DataFrame(events)
        df_events["timestamp_dt"] = pd.to_datetime(df_events["timestamp"])
        df_events["severity_label"] = df_events["severity"].str.capitalize()
        color_map = {
            "Critical": THEME.status_critical,
            "Warning": THEME.status_warning,
            "Normal": THEME.status_normal,
        }
        fig = px.scatter(
            df_events,
            x="timestamp_dt",
            y="location",
            color="severity_label",
            color_discrete_map=color_map,
            hover_data=["frame_id", "event_type", "summary"],
            title="Patrol Events by Time and Property Zone",
        )
        fig.update_traces(marker=dict(size=11, line=dict(width=1, color="#0B1120")))
        fig.update_layout(height=360, xaxis_title="Timestamp", yaxis_title="Location")
        st.plotly_chart(style_plotly_figure(fig), width="stretch")

    with col_right:
        st.subheader("Recent Incidents & Alerts")
        if not alerts:
            st.success("No security alerts triggered in the current dataset.")
        else:
            for alert in alerts[:5]:
                frames_str = ", ".join(alert["supporting_frame_ids"])
                st.markdown(
                    f"""
                    <div class="soc-card">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <strong>{html.escape(alert['alert_id'])} · {html.escape(alert['location'])}</strong>
                            {severity_badge_html(alert['severity'])}
                        </div>
                        <div style="font-size:0.88rem; margin-top:0.35rem; color:{THEME.text_primary};">{html.escape(alert['title'])}</div>
                        <div style="font-size:0.78rem; margin-top:0.3rem; color:{THEME.text_muted};">
                            {html.escape(alert['timestamp'])} | Status: {html.escape(alert['status'])} | Frames: {html.escape(frames_str)}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
