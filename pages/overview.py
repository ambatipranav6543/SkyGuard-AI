"""Page 1: Security Operations Command Center & Project Architecture."""

from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st

from config import SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from ui.styles import (
    render_kpi_card,
    render_page_header,
    render_section_title,
    severity_badge_html,
    status_pill_html,
    style_plotly_figure,
)


def _render_command_center(repo: SkyGuardRepository) -> None:
    """Render live SQLite security posture, 6 KPIs, timeline, location activity, and incidents."""
    summary = repo.get_analytics_summary()
    sev_breakdown = repo.get_alert_severity_breakdown()
    events = repo.list_events(limit=500)
    alerts = repo.list_alerts(limit=100)
    frames = repo.list_frames(limit=1000)

    open_alerts = [a for a in alerts if a["status"] == "open"]
    open_critical = [a for a in open_alerts if a["severity"].lower() == "critical"]
    open_elevated = [a for a in open_alerts if a["severity"].lower() in {"high", "medium", "warning"}]

    if summary["total_frames"] == 0:
        status_label = "IDLE / NO DATA"
        status_color = THEME.text_muted
        status_msg = "SQLite database is empty. Load demo patrol data or start Live Monitoring."
        pill_txt = "IDLE"
    elif open_critical:
        status_label = "CRITICAL ALERT ACTIVE"
        status_color = THEME.status_critical
        status_msg = f"{len(open_critical)} open Critical alert(s) require immediate operator triage."
        pill_txt = "Critical"
    elif open_elevated:
        status_label = "ELEVATED WATCH"
        status_color = THEME.status_warning
        status_msg = f"{len(open_elevated)} open High/Medium alert(s) awaiting security review."
        pill_txt = "Medium"
    else:
        status_label = "ALL ZONES NORMAL"
        status_color = THEME.status_normal
        status_msg = "No open elevated security alerts across monitored commercial zones."
        pill_txt = "Informational"

    st.markdown(
        f'<div class="soc-banner" style="border-left: 4px solid {status_color};">'
        "<div>"
        f'<div style="font-size:0.72rem; color:{THEME.text_muted}; text-transform:uppercase; letter-spacing:0.06em;">Property Security Posture</div>'
        f'<div style="font-size:1.05rem; font-weight:700; color:{status_color}; margin-top:2px;">{html.escape(status_label)}</div>'
        f'<div style="font-size:0.86rem; color:{THEME.text_primary}; margin-top:2px;">{html.escape(status_msg)}</div>'
        "</div>"
        f"<div>{severity_badge_html(pill_txt)}</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    # 6 Core SOC KPIs (2 clean rows of 3 for responsive desktop/laptop readability)
    r1_c1, r1_c2, r1_c3 = st.columns(3)
    with r1_c1:
        render_kpi_card("Total Frames Processed", summary["total_frames"], "Simulated patrol frames", THEME.accent_cyan)
    with r1_c2:
        render_kpi_card("Total Objects Detected", summary["total_objects"], "All classified detections", "#3B82F6")
    with r1_c3:
        render_kpi_card("People / Vehicles", f"{summary['person_count']} / {summary['vehicle_count']}", "Person vs. vehicle observations", THEME.status_normal)

    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    r2_c1, r2_c2, r2_c3 = st.columns(3)
    with r2_c1:
        render_kpi_card("Critical Alerts", sev_breakdown["Critical"], "Highest-priority incidents", THEME.status_critical if sev_breakdown["Critical"] else THEME.status_normal)
    with r2_c2:
        render_kpi_card("Active Open Alerts", summary["open_alerts"], f"High: {sev_breakdown['High']} · Medium: {sev_breakdown['Medium']} · Low: {sev_breakdown['Low']}", THEME.status_warning if summary["open_alerts"] else THEME.status_normal)
    with r2_c3:
        render_kpi_card("People Detected", summary["person_count"], f"Vehicles Detected: {summary['vehicle_count']}", THEME.accent_cyan)

    st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)

    if not events:
        st.info("No patrol events recorded yet. Use Live Monitoring or Reload 32-Frame Demo in the sidebar.")
        return

    col_left, col_right = st.columns([1.4, 1.0])

    with col_left:
        render_section_title("Patrol Activity Timeline", "Chronological events across property zones")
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
        )
        fig.update_traces(marker=dict(size=10, line=dict(width=1, color="#070B14")))
        fig.update_layout(height=310, xaxis_title="Timestamp", yaxis_title="Property Zone")
        st.plotly_chart(style_plotly_figure(fig), width="stretch")

        render_section_title("Location-Based Activity", "Frames processed & alerts by zone")
        df_frames = pd.DataFrame(frames)
        zone_frames = df_frames.groupby("location").size().reset_index(name="frames")
        alert_counts_by_loc: dict[str, int] = {}
        for a in alerts:
            alert_counts_by_loc[a["location"]] = alert_counts_by_loc.get(a["location"], 0) + 1
        zone_frames["alerts"] = zone_frames["location"].map(lambda loc: alert_counts_by_loc.get(loc, 0))
        zone_frames = zone_frames.sort_values("frames", ascending=True)

        fig_loc = px.bar(
            zone_frames,
            x="frames",
            y="location",
            color="alerts",
            orientation="h",
            color_continuous_scale=["#10B981", "#F59E0B", "#EF4444"],
            hover_data=["frames", "alerts"],
        )
        fig_loc.update_layout(height=265, xaxis_title="Processed Frames", yaxis_title="")
        st.plotly_chart(style_plotly_figure(fig_loc), width="stretch")

    with col_right:
        render_section_title("Important Alerts Requiring Attention", f"{len(open_critical) + len(open_elevated)} elevated open")
        priority_alerts = [
            a for a in open_alerts if a["severity"].lower() in {"critical", "high", "medium", "warning"}
        ]
        if not priority_alerts:
            st.success("No open elevated alerts requiring attention.")
        else:
            for alert in priority_alerts[:4]:
                frames_str = ", ".join(alert["supporting_frame_ids"])
                border_col = THEME.status_critical if alert["severity"].lower() == "critical" else THEME.status_warning
                st.markdown(
                    f'<div class="soc-card" style="border-left: 3px solid {border_col};">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem; flex-wrap:wrap;">'
                    f'<strong>{html.escape(alert["alert_id"])} · {html.escape(alert["location"])}</strong>'
                    f'<span>{severity_badge_html(alert["severity"])} {status_pill_html(alert["status"])}</span>'
                    "</div>"
                    f'<div style="font-size:0.86rem; margin-top:0.3rem; color:{THEME.text_primary};">{html.escape(alert["title"])}</div>'
                    f'<div style="font-size:0.75rem; margin-top:0.28rem; color:{THEME.text_muted};">'
                    f'{html.escape(alert["timestamp"])} · Frames: <code>{html.escape(frames_str)}</code>'
                    "</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

        render_section_title("Latest Security Events", "Most recent patrol logs")
        for ev in events[-4:][::-1]:
            st.markdown(
                '<div class="soc-card" style="padding:0.7rem 0.95rem;">'
                '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem;">'
                f'<span style="font-size:0.82rem; font-weight:600; color:#F8FAFC;">{html.escape(ev["frame_id"])} · {html.escape(ev["location"])}</span>'
                f'{severity_badge_html(ev["severity"])}'
                "</div>"
                f'<div style="font-size:0.8rem; color:#CBD5E1; margin-top:3px;">{html.escape(ev["summary"])}</div>'
                f'<div style="font-size:0.72rem; color:#94A3B8; margin-top:2px;">{html.escape(ev["timestamp"])} · <code>{html.escape(ev["event_type"])}</code></div>'
                "</div>",
                unsafe_allow_html=True,
            )


def _render_project_architecture() -> None:
    """Render recruiter-ready project documentation, architecture, and limitations."""
    render_section_title("Project Overview & Problem Statement")
    st.markdown(
        '<div class="soc-card">'
        '<div style="font-size:0.9rem; color:#F8FAFC; font-weight:600;">SkyGuard AI – Agentic Drone Security Analyst</div>'
        '<p style="font-size:0.85rem; color:#CBD5E1; margin:0.4rem 0 0.6rem 0;">'
        "Autonomous docked commercial drones generate continuous frame descriptions and GPS telemetry. "
        "Without structured correlation, operators face missed multi-frame loitering, duplicate alert fatigue, "
        "and unverified assumptions about vehicles. SkyGuard AI converts simulated drone patrol streams into "
        "indexed SQLite evidence, deduplicated security alerts, and zero-hallucination analyst answers."
        "</p>"
        '<div style="font-size:0.8rem; color:#94A3B8;">'
        'Developed by: <strong style="color:#F8FAFC;">Ambati Ganga Siva Sai Pranav</strong> &nbsp;|&nbsp; '
        '<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank" style="color:#38BDF8;">GitHub Repository</a> &nbsp;|&nbsp; '
        '<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank" style="color:#38BDF8;">Live Demo App</a>'
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    render_section_title("Solution Architecture & System Workflow")
    stages = [
        ("1. Drone Simulator", "Generates 32 labeled [SIMULATED] frames & synchronized GPS/altitude/battery telemetry."),
        ("2. Object Detector", "Negation-aware extraction of people, trucks, cars, delivery vans, plates & attributes."),
        ("3. Context Engine", "Validates frame-telemetry alignment and separates Observation, Inference & Uncertainty."),
        ("4. Alert Engine", "Applies 5-level severity rules with cooldown windows and active-incident deduplication."),
        ("5. SQLite Index", "Persists 6 relational tables (frames, telemetry, detections, events, alerts, alert_frames) with 19 B-tree indexes."),
        ("6. Grounded AI", "Intent planner + 9 parameterized SQLite tools + multi-turn context + local fallback."),
    ]
    c_row1 = st.columns(3)
    c_row2 = st.columns(3)
    for col, (head, desc) in zip(c_row1 + c_row2, stages):
        with col:
            st.markdown(
                '<div class="soc-card" style="min-height:108px;">'
                f'<div style="font-size:0.85rem; font-weight:700; color:#38BDF8;">{html.escape(head)}</div>'
                f'<div style="font-size:0.8rem; color:#CBD5E1; margin-top:4px;">{html.escape(desc)}</div>'
                "</div>",
                unsafe_allow_html=True,
            )

    col_a, col_b = st.columns(2)
    with col_a:
        render_section_title("Database & Technology Stack")
        st.markdown(
            '<div class="soc-card">'
            '<ul style="margin:0; padding-left:18px; font-size:0.83rem; color:#CBD5E1; line-height:1.65;">'
            "<li><strong>Stack:</strong> Python 3.11, Streamlit, SQLite 3, Pandas, Plotly, Pytest.</li>"
            "<li><strong>Tables (6):</strong> <code>frames</code>, <code>telemetry</code>, <code>detections</code>, <code>events</code>, <code>alerts</code>, <code>alert_frames</code>.</li>"
            "<li><strong>Indexes (19):</strong> B-tree indexes across timestamps, locations, object classes, vehicle IDs, and dedup keys.</li>"
            "<li><strong>Conservative Vehicle Correlation:</strong> Vehicles without visible plates are never assumed to be the same physical vehicle.</li>"
            "</ul>"
            "</div>",
            unsafe_allow_html=True,
        )

    with col_b:
        render_section_title("AI Assistant & Security Rule Engine")
        st.markdown(
            '<div class="soc-card">'
            '<ul style="margin:0; padding-left:18px; font-size:0.83rem; color:#CBD5E1; line-height:1.65;">'
            "<li><strong>Parameterized Queries Only:</strong> The assistant never executes LLM-generated SQL and never fabricates records.</li>"
            "<li><strong>Local Fallback First:</strong> Operates 100% deterministically without paid API keys; optional env-var LLM adds phrasing only.</li>"
            f"<li><strong>Configurable Rules:</strong> Night hours ({SECURITY_CONFIG.night_start_hour:02d}:00–{SECURITY_CONFIG.night_end_hour:02d}:00), loitering threshold ({SECURITY_CONFIG.loitering_min_duration_seconds}s), cooldown ({SECURITY_CONFIG.alert_cooldown_minutes}m), and {len(SECURITY_CONFIG.restricted_zones)} restricted zones.</li>"
            "</ul>"
            "</div>",
            unsafe_allow_html=True,
        )

    render_section_title("Scope & Project Limitations")
    st.markdown(
        '<div class="soc-card" style="border-left: 3px solid #F59E0B;">'
        '<ul style="margin:0; padding-left:18px; font-size:0.82rem; color:#CBD5E1; line-height:1.6;">'
        "<li><strong>Simulated Perception:</strong> Drone frames are text-based simulated observations, not live computer vision on video streams.</li>"
        "<li><strong>Zone-Level Continuity:</strong> Multi-frame tracking uses property zone continuity rather than pixel/Re-ID embeddings.</li>"
        "<li><strong>Prototype Persistence:</strong> Local SQLite is designed for single-node evaluation; ephemeral cloud containers re-seed cleanly on boot.</li>"
        "</ul>"
        "</div>",
        unsafe_allow_html=True,
    )


def render(repo: SkyGuardRepository) -> None:
    """Render the Overview command center and Project Architecture tabs."""
    render_page_header(
        "Security Operations Overview",
        "Enterprise drone security command center backed by indexed SQLite observations, telemetry, and alerts.",
    )

    tab_cmd, tab_arch = st.tabs(["Security Command Center", "Project Architecture & Spec"])
    with tab_cmd:
        _render_command_center(repo)
    with tab_arch:
        _render_project_architecture()
