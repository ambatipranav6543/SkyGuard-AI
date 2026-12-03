"""Page 1: SKYGUARD Autonomous Aerial Intelligence Command Center."""

from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st

from config import SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from ui.styles import (
    ICONS,
    render_kpi_card,
    render_page_header,
    render_section_title,
    severity_badge_html,
    status_pill_html,
    style_plotly_figure,
)


def _render_command_center(repo: SkyGuardRepository) -> None:
    """Render asymmetric tactical overview with posture, drone state, zones, and critical panel."""
    summary = repo.get_analytics_summary()
    sev_breakdown = repo.get_alert_severity_breakdown()
    events = repo.list_events(limit=500)
    alerts = repo.list_alerts(limit=100)
    frames = repo.list_frames(limit=1000)
    telemetry_rows = repo.list_telemetry(limit=500)
    latest_tel = telemetry_rows[-1] if telemetry_rows else None

    open_alerts = [a for a in alerts if a["status"] == "open"]
    open_critical = [a for a in open_alerts if a["severity"].lower() == "critical"]
    open_elevated = [a for a in open_alerts if a["severity"].lower() in {"high", "medium", "warning"}]

    if summary["total_frames"] == 0:
        status_label = "STANDBY / NO TELEMETRY"
        status_color = THEME.text_muted
        status_msg = "SQLite database is empty. Load demo patrol data or start Live Monitoring."
        pill_txt = "IDLE"
    elif open_critical:
        status_label = "CRITICAL THREAT POSTURE"
        status_color = THEME.status_critical
        status_msg = f"{len(open_critical)} open Critical incident(s) require immediate operator response."
        pill_txt = "Critical"
    elif open_elevated:
        status_label = "ELEVATED WATCH"
        status_color = THEME.accent_amber
        status_msg = f"{len(open_elevated)} open elevated alert(s) awaiting operator review."
        pill_txt = "Medium"
    else:
        status_label = "PERIMETER NOMINAL"
        status_color = THEME.status_normal
        status_msg = "All monitored commercial zones operating within normal parameters."
        pill_txt = "Informational"

    # Top Command Banner: Property Posture + Drone Operational Status
    post_col, drone_col = st.columns([1.65, 1.0])
    with post_col:
        st.markdown(
            f'<div class="sg-banner" style="border-left: 4px solid {status_color}; margin-bottom:0.75rem; height:100%;">'
            "<div>"
            f'<div class="sg-mono" style="font-size:0.68rem; color:{THEME.text_muted}; text-transform:uppercase; letter-spacing:0.08em;">Property Security Posture</div>'
            f'<div class="sg-display" style="font-size:1.12rem; font-weight:700; color:{status_color}; margin-top:3px;">{html.escape(status_label)}</div>'
            f'<div style="font-size:0.84rem; color:{THEME.text_primary}; margin-top:2px;">{html.escape(status_msg)}</div>'
            "</div>"
            f"<div>{severity_badge_html(pill_txt)}</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with drone_col:
        drone_mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
        drone_zone = latest_tel["location"] if latest_tel else "Drone Dock Pad"
        drone_bat = f"{latest_tel['battery_pct']:.1f}%" if latest_tel else "100.0%"
        drone_alt = f"{latest_tel['altitude_m']:.1f}m" if latest_tel else "0.0m"
        st.markdown(
            f'<div class="sg-banner" style="border-left: 3px solid {THEME.accent_lime}; margin-bottom:0.75rem; height:100%;">'
            "<div>"
            f'<div class="sg-mono" style="font-size:0.68rem; color:{THEME.text_muted}; text-transform:uppercase; letter-spacing:0.08em;">Drone Operational Status</div>'
            f'<div class="sg-mono" style="font-size:0.95rem; font-weight:700; color:{THEME.accent_lime}; margin-top:3px;">{html.escape(drone_mode)}</div>'
            f'<div class="sg-mono" style="font-size:0.76rem; color:{THEME.text_primary}; margin-top:2px;">'
            f'Sector: {html.escape(drone_zone)} · Alt: {drone_alt} · Bat: {drone_bat}</div>'
            "</div>"
            f"<div>{ICONS['drone']}</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    # Strong Asymmetric Visual Hierarchy: 1 Hero Threat Panel + 3 Compact Readouts
    h_col, m1_col, m2_col, m3_col = st.columns([1.6, 1.0, 1.0, 1.0])
    with h_col:
        crit_col = THEME.status_critical if sev_breakdown["Critical"] else THEME.status_normal
        st.markdown(
            f'<div class="sg-hero-panel" style="border-left-color:{crit_col};">'
            f'<div class="sg-kpi-label">Critical Incident Counter &amp; Severity Matrix</div>'
            '<div style="display:flex; align-items:baseline; gap:0.75rem;">'
            f'<span class="sg-display" style="font-size:2rem; font-weight:700; color:{crit_col};">{sev_breakdown["Critical"]}</span>'
            f'<span class="sg-mono" style="font-size:0.78rem; color:{THEME.text_muted};">CRITICAL · {summary["open_alerts"]} OPEN TOTAL</span>'
            "</div>"
            f'<div class="sg-mono" style="font-size:0.72rem; color:{THEME.text_primary}; margin-top:6px;">'
            f'HIGH: <span style="color:#E67E45;">{sev_breakdown["High"]}</span> &nbsp;|&nbsp; '
            f'MED: <span style="color:{THEME.accent_amber};">{sev_breakdown["Medium"]}</span> &nbsp;|&nbsp; '
            f'LOW: <span style="color:{THEME.accent_lime};">{sev_breakdown["Low"]}</span> &nbsp;|&nbsp; '
            f'INFO: <span style="color:{THEME.status_normal};">{sev_breakdown["Informational"]}</span>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with m1_col:
        render_kpi_card(
            "Frames & Detections",
            f"{summary['total_frames']} / {summary['total_objects']}",
            "Simulated frames / total objects",
            THEME.accent_lime,
        )
    with m2_col:
        render_kpi_card(
            "People / Vehicles",
            f"{summary['person_count']} / {summary['vehicle_count']}",
            "Person vs. vehicle sightings",
            THEME.status_normal,
        )
    with m3_col:
        active_zones = len({f["location"] for f in frames})
        render_kpi_card(
            "Patrolled Sectors",
            active_zones,
            f"{len(events)} contextual events logged",
            THEME.accent_amber if open_elevated else THEME.status_normal,
        )

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    if not events:
        st.info("No patrol events recorded yet. Use Live Monitoring or Reload 32-Frame Demo in the sidebar.")
        return

    col_left, col_right = st.columns([1.35, 1.0])

    with col_left:
        render_section_title("Patrol Activity Timeline", "Chronological events by sector")
        df_events = pd.DataFrame(events)
        df_events["timestamp_dt"] = pd.to_datetime(df_events["timestamp"])
        df_events["severity_label"] = df_events["severity"].str.capitalize()
        color_map = {
            "Critical": THEME.status_critical,
            "Warning": THEME.accent_amber,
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
        fig.update_traces(marker=dict(size=10, symbol="diamond", line=dict(width=1, color=THEME.bg_primary)))
        fig.update_layout(height=300, xaxis_title="Timestamp", yaxis_title="Sector")
        st.plotly_chart(style_plotly_figure(fig), width="stretch")

        render_section_title("Zone-Level Threat Indicators", "Frames & alert posture per sector")
        df_frames = pd.DataFrame(frames)
        zone_counts = df_frames.groupby("location").size().to_dict()
        alerts_by_zone: dict[str, list[dict]] = {}
        for a in alerts:
            alerts_by_zone.setdefault(a["location"], []).append(a)

        sorted_zones = sorted(
            zone_counts.keys(),
            key=lambda z: (
                sum(1 for a in alerts_by_zone.get(z, []) if a["severity"].lower() == "critical"),
                len(alerts_by_zone.get(z, [])),
                zone_counts[z],
            ),
            reverse=True,
        )
        for z in sorted_zones:
            z_alerts = alerts_by_zone.get(z, [])
            z_crit = sum(1 for a in z_alerts if a["severity"].lower() == "critical")
            z_elev = sum(1 for a in z_alerts if a["severity"].lower() in {"high", "medium"})
            if z_crit > 0:
                tag = severity_badge_html("Critical")
            elif z_elev > 0:
                tag = severity_badge_html("Medium")
            else:
                tag = severity_badge_html("Informational")
            restricted_mark = " · RESTRICTED" if z in SECURITY_CONFIG.restricted_zones else ""
            st.markdown(
                '<div class="sg-zone-row">'
                f'<span><strong>{html.escape(z)}</strong>'
                f'<span class="sg-mono" style="font-size:0.68rem; color:{THEME.text_muted};">{html.escape(restricted_mark)}</span></span>'
                f'<span class="sg-mono" style="font-size:0.74rem; color:{THEME.text_muted};">'
                f'FRM:{zone_counts[z]} · ALR:{len(z_alerts)} &nbsp; {tag}</span>'
                "</div>",
                unsafe_allow_html=True,
            )

    with col_right:
        render_section_title("Critical Alert Investigation Panel", f"{len(open_critical)} open critical")
        if not open_critical:
            st.success("No open Critical alerts requiring investigation.")
        else:
            top_crit = open_critical[0]
            crit_frames = ", ".join(top_crit["supporting_frame_ids"])
            st.markdown(
                f'<div class="sg-card" style="border-left: 4px solid {THEME.status_critical};">'
                '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">'
                f'<strong class="sg-mono" style="color:{THEME.status_critical};">{html.escape(top_crit["alert_id"])} · {html.escape(top_crit["location"])}</strong>'
                f'{severity_badge_html("Critical")}'
                "</div>"
                f'<div style="font-weight:600; color:{THEME.text_primary}; margin-top:4px;">{html.escape(top_crit["title"])}</div>'
                f'<div style="font-size:0.82rem; color:{THEME.text_muted}; margin-top:5px; line-height:1.5;">'
                f'<strong>Trigger:</strong> {html.escape(top_crit["reason"])}<br/>'
                f'<strong>Action:</strong> {html.escape(top_crit["recommended_action"])}<br/>'
                f'<strong>Evidence Frames:</strong> <code>{html.escape(crit_frames)}</code></div>'
                "</div>",
                unsafe_allow_html=True,
            )

        render_section_title("Recent Incidents", "Latest SQLite alerts")
        if not alerts:
            st.success("No security alerts triggered in the current dataset.")
        else:
            for alert in alerts[:5]:
                frames_str = ", ".join(alert["supporting_frame_ids"])
                st.markdown(
                    '<div class="sg-card">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem; flex-wrap:wrap;">'
                    f'<strong>{html.escape(alert["alert_id"])} · {html.escape(alert["location"])}</strong>'
                    f'<span>{severity_badge_html(alert["severity"])} {status_pill_html(alert["status"])}</span>'
                    "</div>"
                    f'<div style="font-size:0.84rem; margin-top:0.3rem; color:{THEME.text_primary};">{html.escape(alert["title"])}</div>'
                    f'<div class="sg-mono" style="font-size:0.72rem; margin-top:0.28rem; color:{THEME.text_muted};">'
                    f'{html.escape(alert["timestamp"])} · Frames: <code>{html.escape(frames_str)}</code>'
                    "</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )


def _render_project_architecture() -> None:
    """Render technical architecture, database, AI workflow, and transparency section."""
    render_section_title("Architecture & System Transparency")
    st.markdown(
        '<div class="sg-card">'
        f'<div style="font-size:0.92rem; color:{THEME.text_primary}; font-weight:700;">SKYGUARD — Autonomous Aerial Intelligence Command Center</div>'
        f'<p style="font-size:0.84rem; color:{THEME.text_muted}; margin:0.4rem 0 0.6rem 0;">'
        "Designed for docked commercial security drones. Correlates simulated text frame observations with GPS/altitude telemetry, "
        "maintains cross-frame context while separating Observation, Inference, and Uncertainty, prevents duplicate alerts via cooldowns, "
        "and exposes 9 parameterized SQLite tools to a grounded AI Security Assistant with local deterministic fallback."
        "</p>"
        f'<div class="sg-mono" style="font-size:0.76rem; color:{THEME.text_muted};">'
        f'Developer: <strong style="color:{THEME.text_primary};">Ambati Ganga Siva Sai Pranav</strong> &nbsp;|&nbsp; '
        f'<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank" style="color:{THEME.accent_lime};">GitHub Repository</a> &nbsp;|&nbsp; '
        f'<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank" style="color:{THEME.accent_lime};">Live Demo App</a>'
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    render_section_title("6-Stage Operational Pipeline")
    stages = [
        ("01 // SIMULATOR", "32 labeled [SIMULATED] frames paired with GPS, altitude, heading, speed & battery telemetry."),
        ("02 // DETECTOR", "Negation-aware extraction of people, trucks, cars, delivery vans, plates & clothing cues."),
        ("03 // CONTEXT", "Strict frame-telemetry validation + single/repeated/confirmed/uncertain association levels."),
        ("04 // ALERT ENGINE", "5-level severity rules with cooldown windows and active-incident frame merging."),
        ("05 // SQLITE INDEX", "6 relational tables (frames, telemetry, detections, events, alerts, alert_frames) + 19 B-tree indexes."),
        ("06 // AGENTIC AI", "9 parameterized SQLite tools + 3-turn context memory + zero-fabrication local fallback."),
    ]
    c_row1 = st.columns(3)
    c_row2 = st.columns(3)
    for col, (head, desc) in zip(c_row1 + c_row2, stages):
        with col:
            st.markdown(
                '<div class="sg-card" style="min-height:105px;">'
                f'<div class="sg-mono" style="font-size:0.78rem; font-weight:700; color:{THEME.accent_lime};">{html.escape(head)}</div>'
                f'<div style="font-size:0.8rem; color:{THEME.text_primary}; margin-top:5px;">{html.escape(desc)}</div>'
                "</div>",
                unsafe_allow_html=True,
            )

    col_a, col_b = st.columns(2)
    with col_a:
        render_section_title("Database & Conservative Correlation")
        st.markdown(
            '<div class="sg-card">'
            f'<ul style="margin:0; padding-left:18px; font-size:0.82rem; color:{THEME.text_primary}; line-height:1.65;">'
            "<li><strong>Stack:</strong> Python 3.11, Streamlit, SQLite 3, Pandas, Plotly, Pytest.</li>"
            "<li><strong>Idempotent Re-Ingestion:</strong> Repeated frame runs replace derived rows cleanly without duplicates.</li>"
            "<li><strong>Conservative Vehicle ID:</strong> Unidentified lookalike vehicles are never claimed as the same physical vehicle.</li>"
            "</ul>"
            "</div>",
            unsafe_allow_html=True,
        )
    with col_b:
        render_section_title("Simulation Boundary & Limitations")
        st.markdown(
            f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_amber};">'
            f'<ul style="margin:0; padding-left:18px; font-size:0.82rem; color:{THEME.text_primary}; line-height:1.65;">'
            "<li><strong>Simulated Perception:</strong> Text-based simulated drone observations (not real-time video computer vision).</li>"
            "<li><strong>Zone Continuity:</strong> Multi-frame tracking uses property zone continuity rather than pixel Re-ID embeddings.</li>"
            "<li><strong>Configurable Rules:</strong> Night hours "
            f"({SECURITY_CONFIG.night_start_hour:02d}:00–{SECURITY_CONFIG.night_end_hour:02d}:00), "
            f"loitering ({SECURITY_CONFIG.loitering_min_duration_seconds}s), cooldown ({SECURITY_CONFIG.alert_cooldown_minutes}m).</li>"
            "</ul>"
            "</div>",
            unsafe_allow_html=True,
        )


def render(repo: SkyGuardRepository) -> None:
    """Render the SKYGUARD Overview command center and Architecture transparency tab."""
    render_page_header(
        "Command Center Overview",
        "Autonomous aerial security posture, zone threat matrix, critical incident triage, and timeline intelligence.",
        icon_name="radar",
    )

    tab_cmd, tab_arch = st.tabs(["Command Center", "Project Architecture & Spec"])
    with tab_cmd:
        _render_command_center(repo)
    with tab_arch:
        _render_project_architecture()
