"""Page 1: SKYGUARD 2.0 Mission Control Command Center."""

from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st

from agents.tools import SecurityDataTools
from config import SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import ZONE_MAP
from ui.map_view import build_property_tactical_map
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
    """Render aerospace command center with hero, metrics strip, centerpiece map, incidents, and timeline."""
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
        status_label = "STANDBY · NO TELEMETRY"
        status_color = THEME.text_muted
        status_msg = "SQLite database is empty. Load demo patrol data or step through Live Drone Operations."
        pill_txt = "IDLE"
    elif open_critical:
        status_label = "CRITICAL THREAT POSTURE"
        status_color = THEME.status_critical
        status_msg = f"{len(open_critical)} open Critical incident(s) require immediate security operator action."
        pill_txt = "Critical"
    elif open_elevated:
        status_label = "ELEVATED WATCH POSTURE"
        status_color = THEME.status_warning
        status_msg = f"{len(open_elevated)} elevated incident(s) active across monitored perimeter zones."
        pill_txt = "Medium"
    else:
        status_label = "PERIMETER NOMINAL"
        status_color = THEME.status_normal
        status_msg = "All monitored commercial zones operating within normal patrol thresholds."
        pill_txt = "Informational"

    # A. Hero Section: Autonomous Aerial Intelligence Posture + Active Drone Telemetry
    hero_l, hero_r = st.columns([1.45, 1.0])
    with hero_l:
        st.markdown(
            f'<div class="sg-hero-panel" style="border-left: 3px solid {status_color};">'
            '<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.6rem; flex-wrap:wrap;">'
            "<div>"
            f'<div class="sg-mono" style="font-size:0.66rem; color:{THEME.text_muted}; text-transform:uppercase; letter-spacing:0.08em;">'
            "Autonomous Aerial Intelligence · Mission Patrol DEC-03</div>"
            f'<div class="sg-display" style="font-size:1.18rem; font-weight:700; color:{status_color}; margin-top:4px;">{html.escape(status_label)}</div>'
            f'<div style="font-size:0.84rem; color:{THEME.text_primary}; margin-top:4px;">{html.escape(status_msg)}</div>'
            "</div>"
            f'<div>{severity_badge_html(pill_txt)}</div>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with hero_r:
        drone_id = latest_tel["drone_id"] if latest_tel else "SKYGUARD-DRONE-01"
        drone_mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
        drone_zone = latest_tel["location"] if latest_tel else "Drone Dock Pad"
        drone_alt = f"{latest_tel['altitude_m']:.1f}m" if latest_tel else "0.0m"
        drone_bat = f"{latest_tel['battery_pct']:.1f}%" if latest_tel else "100.0%"
        last_update = latest_tel["timestamp"] if latest_tel else "No packets yet"
        st.markdown(
            f'<div class="sg-hero-panel" style="border-left: 3px solid {THEME.accent_orange};">'
            '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">'
            f'<span class="sg-mono" style="font-size:0.66rem; color:{THEME.text_muted}; text-transform:uppercase; letter-spacing:0.08em;">'
            f'Active Drone Status · {html.escape(drone_id)}</span>'
            f'{ICONS["drone"]}'
            "</div>"
            f'<div class="sg-display" style="font-size:1.08rem; font-weight:700; color:{THEME.text_primary}; margin-top:4px;">'
            f'{html.escape(drone_mode)} · <span style="color:{THEME.accent_steel};">{html.escape(drone_zone)}</span></div>'
            f'<div class="sg-mono" style="font-size:0.74rem; color:{THEME.text_muted}; margin-top:5px;">'
            f'Alt: {drone_alt} · Bat: {drone_bat} · Last Update: {html.escape(last_update)}</div>'
            "</div>",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    # B. Operational Metrics Strip (Compact 6-column HUD)
    m_cols = st.columns(6)
    metrics_spec = [
        ("Frames Processed", summary["total_frames"], f"of {len(ZONE_MAP)} zones", THEME.accent_steel),
        ("Total Detections", summary["total_objects"], "SQLite indexed", THEME.accent_steel),
        ("People Detected", summary["person_count"], "Sighting records", THEME.status_warning),
        ("Vehicles Detected", summary["vehicle_count"], "Trucks / cars / vans", THEME.accent_orange),
        ("Active Incidents", summary["open_alerts"], "Open operator queue", THEME.status_warning if summary["open_alerts"] else THEME.status_normal),
        ("Critical Incidents", sev_breakdown["Critical"], "Priority response", THEME.status_critical if sev_breakdown["Critical"] else THEME.status_normal),
    ]
    for col, (lbl, val, sub, col_accent) in zip(m_cols, metrics_spec):
        with col:
            render_kpi_card(lbl, val, sub, col_accent)

    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    exec_summary = SecurityDataTools(repo).get_one_sentence_summary()
    st.markdown(
        f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_steel}; padding:0.7rem 1rem; margin-bottom:0.75rem;">'
        f'<div class="sg-mono" style="font-size:0.65rem; font-weight:700; color:{THEME.accent_steel}; text-transform:uppercase; letter-spacing:0.08em;">'
        'One-Sentence AI Executive Summary · SQLite Grounded</div>'
        f'<div style="font-size:0.86rem; color:{THEME.text_primary}; margin-top:4px; line-height:1.45;">{html.escape(exec_summary)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    if not events:
        st.info("No patrol events recorded yet. Open Live Drone Operations or click Reload 32-Frame Demo in the sidebar.")
        return

    # C. Visual Centerpiece Map + D. Incident Intelligence Sidebar Column
    center_col, intel_col = st.columns([1.48, 1.0])

    with center_col:
        latest_gps = (
            f"GPS {latest_tel['latitude']:.5f}, {latest_tel['longitude']:.5f} · {latest_tel['location']}"
            if latest_tel
            else "No GPS fix"
        )
        render_section_title("Property Tactical Map & Threat Overlay", latest_gps)
        fig_map = build_property_tactical_map(telemetry_rows, alerts, height=430)
        st.plotly_chart(fig_map, width="stretch")

        render_section_title("Zone-Level Threat Indicators", "Coverage, patrol density, and posture per sector")
        df_frames = pd.DataFrame(frames)
        zone_counts = df_frames.groupby("location").size().to_dict()
        alerts_by_zone: dict[str, list[dict]] = {}
        for alr in alerts:
            alerts_by_zone.setdefault(alr["location"], []).append(alr)

        sorted_zones = sorted(
            zone_counts.keys(),
            key=lambda z: (
                sum(1 for a in alerts_by_zone.get(z, []) if a["severity"].lower() == "critical"),
                len(alerts_by_zone.get(z, [])),
                zone_counts[z],
            ),
            reverse=True,
        )
        z_left, z_right = st.columns(2)
        for idx, z in enumerate(sorted_zones):
            z_alerts = alerts_by_zone.get(z, [])
            z_crit = sum(1 for a in z_alerts if a["severity"].lower() == "critical")
            z_elev = sum(1 for a in z_alerts if a["severity"].lower() in {"high", "medium"})
            badge = (
                severity_badge_html("Critical")
                if z_crit > 0
                else (severity_badge_html("Medium") if z_elev > 0 else severity_badge_html("Informational"))
            )
            restricted_txt = " · RESTRICTED" if z in SECURITY_CONFIG.restricted_zones else ""
            target_col = z_left if idx % 2 == 0 else z_right
            with target_col:
                st.markdown(
                    '<div class="sg-zone-row">'
                    f'<span><strong>{html.escape(z)}</strong>'
                    f'<span class="sg-mono" style="font-size:0.66rem; color:{THEME.text_muted};">{html.escape(restricted_txt)}</span></span>'
                    f'<span class="sg-mono" style="font-size:0.71rem; color:{THEME.text_muted};">'
                    f'FRM:{zone_counts[z]} · ALR:{len(z_alerts)} &nbsp; {badge}</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )

    with intel_col:
        render_section_title("Critical Incidents", f"{len(open_critical)} open critical")
        if not open_critical:
            st.success("No open Critical alerts requiring immediate intervention.")
        else:
            for top_crit in open_critical[:2]:
                crit_frames = ", ".join(top_crit["supporting_frame_ids"])
                st.markdown(
                    f'<div class="sg-card" style="border-left: 3px solid {THEME.status_critical};">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem; flex-wrap:wrap;">'
                    f'<strong class="sg-mono" style="color:{THEME.status_critical}; font-size:0.84rem;">'
                    f'{html.escape(top_crit["alert_id"])} · {html.escape(top_crit["location"])}</strong>'
                    f'{severity_badge_html("Critical")}'
                    "</div>"
                    f'<div style="font-weight:600; color:{THEME.text_primary}; font-size:0.9rem; margin-top:4px;">{html.escape(top_crit["title"])}</div>'
                    f'<div style="font-size:0.79rem; color:{THEME.text_muted}; margin-top:4px; line-height:1.5;">'
                    f'<strong style="color:{THEME.text_primary};">Action:</strong> {html.escape(top_crit["recommended_action"])}<br/>'
                    f'<strong style="color:{THEME.text_primary};">Frames:</strong> <code>{html.escape(crit_frames)}</code></div>'
                    "</div>",
                    unsafe_allow_html=True,
                )

        render_section_title("Recent Security Events & Alerts", "SQLite corroborated feed")
        for alert in alerts[:4]:
            frames_str = ", ".join(alert["supporting_frame_ids"])
            st.markdown(
                '<div class="sg-card" style="padding:0.65rem 0.85rem; margin-bottom:0.45rem;">'
                '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem; flex-wrap:wrap;">'
                f'<strong style="font-size:0.84rem; color:{THEME.text_primary};">{html.escape(alert["alert_id"])} · {html.escape(alert["location"])}</strong>'
                f'<span>{severity_badge_html(alert["severity"])} {status_pill_html(alert["status"])}</span>'
                "</div>"
                f'<div style="font-size:0.81rem; margin-top:0.25rem; color:{THEME.text_primary};">{html.escape(alert["title"])}</div>'
                f'<div class="sg-mono" style="font-size:0.7rem; margin-top:0.25rem; color:{THEME.text_muted};">'
                f'{html.escape(alert["timestamp"])} · Frames: <code>{html.escape(frames_str)}</code></div>'
                "</div>",
                unsafe_allow_html=True,
            )

    # E. Mission Timeline (Chronological Activity across Detections, Movements, Incidents)
    render_section_title("Mission Timeline", "Chronological drone movements, object detections, and security incidents")
    df_events = pd.DataFrame(events)
    df_events["timestamp_dt"] = pd.to_datetime(df_events["timestamp"])
    df_events["severity_label"] = df_events["severity"].str.capitalize()
    color_map = {
        "Critical": THEME.status_critical,
        "Warning": THEME.status_warning,
        "Normal": THEME.status_normal,
    }
    fig_tl = px.scatter(
        df_events,
        x="timestamp_dt",
        y="location",
        color="severity_label",
        color_discrete_map=color_map,
        hover_data=["frame_id", "event_type", "summary"],
    )
    fig_tl.update_traces(marker=dict(size=10, symbol="diamond", line=dict(width=1, color="#FFFFFF")))
    fig_tl.update_layout(height=280, xaxis_title="Mission Timestamp", yaxis_title="Property Zone")
    st.plotly_chart(style_plotly_figure(fig_tl), width="stretch")


def _render_project_architecture() -> None:
    """Render SKYGUARD 2.0 technical architecture, workflow pipeline, and data transparency."""
    render_section_title("Architecture & System Transparency")
    st.markdown(
        '<div class="sg-card">'
        f'<div style="font-size:0.95rem; color:{THEME.text_primary}; font-weight:700;">SKYGUARD 2.0 — Autonomous Aerial Intelligence Operations Platform</div>'
        f'<p style="font-size:0.84rem; color:{THEME.text_muted}; margin:0.4rem 0 0.6rem 0;">'
        "Built for commercial drone-in-a-box security operations. Pairs simulated patrol observations with GPS/altitude telemetry, "
        "separates Observation, Inference, and Uncertainty across frames, prevents alert fatigue with cooldown deduplication, "
        "and backs a grounded AI Intelligence workspace with 9 parameterized SQLite tools."
        "</p>"
        f'<div class="sg-mono" style="font-size:0.75rem; color:{THEME.text_muted};">'
        f'Developer: <strong style="color:{THEME.text_primary};">Ambati Ganga Siva Sai Pranav</strong> &nbsp;|&nbsp; '
        f'<a href="https://github.com/ambatipranav6543/SkyGuard-AI" target="_blank" style="color:{THEME.accent_steel}; font-weight:600;">GitHub Repository</a> &nbsp;|&nbsp; '
        f'<a href="https://skyguard-ai-pranav.streamlit.app/" target="_blank" style="color:{THEME.accent_steel}; font-weight:600;">Live Demo App</a>'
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
                '<div class="sg-card" style="min-height:102px;">'
                f'<div class="sg-mono" style="font-size:0.76rem; font-weight:700; color:{THEME.accent_orange};">{html.escape(head)}</div>'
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
            f'<div class="sg-card" style="border-left: 3px solid {THEME.status_warning};">'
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
    """Render SKYGUARD 2.0 Command Center and Architecture transparency views."""
    render_page_header(
        "Command Center",
        "Autonomous aerial security posture, interactive property tactical map, incident intelligence, and mission timeline.",
        icon_name="radar",
    )

    tab_cmd, tab_arch = st.tabs(["Mission Command Center", "Project Architecture & Spec"])
    with tab_cmd:
        _render_command_center(repo)
    with tab_arch:
        _render_project_architecture()
