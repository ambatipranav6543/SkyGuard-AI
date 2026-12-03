"""Page 2: Live Drone Patrol Monitoring & Tactical GPS Map."""

from __future__ import annotations

import html
import time

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import ZONE_MAP, generate_simulated_patrol
from ui.data_service import (
    clear_database_for_empty_state,
    reload_full_demo_patrol,
    step_live_patrol,
)
from ui.styles import render_kpi_card, render_page_header, render_section_title, style_plotly_figure


def render(repo: SkyGuardRepository) -> None:
    """Render the simulated drone monitoring interface with GPS map and zone boundaries."""
    render_page_header(
        "Live Drone Patrol Monitoring",
        "Simulated drone-in-a-box patrol telemetry, property zone boundaries, flight trajectory, and frame ingestion.",
        icon_name="drone",
    )

    total_scenarios = len(generate_simulated_patrol())
    cursor = int(st.session_state.get("patrol_cursor", repo.get_table_counts()["frames"]))
    running = bool(st.session_state.get("patrol_running", False))

    ctrl1, ctrl2, ctrl3, ctrl4, ctrl5 = st.columns([1.15, 1.15, 1.2, 1.3, 1.4])
    with ctrl1:
        if st.button("Start Patrol", width="stretch", type="primary", disabled=running):
            if cursor >= total_scenarios:
                clear_database_for_empty_state(repo)
                st.session_state["allow_auto_seed"] = False
            st.session_state["patrol_running"] = True
            st.rerun()
    with ctrl2:
        if st.button("Stop Patrol", width="stretch", disabled=not running):
            st.session_state["patrol_running"] = False
            st.rerun()
    with ctrl3:
        if st.button("Step +1 Frame", width="stretch", disabled=running or cursor >= total_scenarios):
            step_live_patrol(repo, count=1)
            st.rerun()
    with ctrl4:
        if st.button("Reset to Frame 0", width="stretch", disabled=running):
            clear_database_for_empty_state(repo)
            st.rerun()
    with ctrl5:
        if st.button("Ingest All 32 Frames", width="stretch", disabled=running):
            reload_full_demo_patrol(repo)
            st.rerun()

    if st.session_state.get("patrol_running", False):
        batch = step_live_patrol(repo, count=1)
        cursor = int(st.session_state.get("patrol_cursor", 0))
        if not batch or cursor >= total_scenarios:
            st.session_state["patrol_running"] = False

    telemetry_rows = repo.list_telemetry(limit=500)
    frames = repo.list_frames(limit=500)
    detections = repo.list_detections(limit=500)

    latest_tel = telemetry_rows[-1] if telemetry_rows else None
    latest_frame = frames[-1] if frames else None

    st.progress(
        min(len(frames) / max(total_scenarios, 1), 1.0),
        text=f"Simulated Patrol Progress: {len(frames)} / {total_scenarios} frames ingested",
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
        render_kpi_card(
            "Drone Status & Mode",
            "PATROLLING" if running else mode,
            latest_tel["drone_id"] if latest_tel else "SKYGUARD-DRONE-01",
            THEME.accent_lime if running else (THEME.status_normal if latest_tel else THEME.text_muted),
        )
    with k2:
        render_kpi_card(
            "Active Sector",
            latest_tel["location"] if latest_tel else "Drone Dock Pad",
            latest_tel["camera_id"] if latest_tel else "CAM-HOME-01",
            THEME.accent_lime,
        )
    with k3:
        alt_text = f"{latest_tel['altitude_m']:.1f} m" if latest_tel else "0.0 m"
        speed_text = (
            f"SPD {latest_tel['speed_mps']:.1f} m/s · HDG {latest_tel['heading_deg']:.0f}°"
            if latest_tel
            else "Stationary on dock"
        )
        render_kpi_card("Altitude & Vector", alt_text, speed_text, THEME.status_normal)
    with k4:
        bat_text = f"{latest_tel['battery_pct']:.1f}%" if latest_tel else "100.0%"
        bat_color = THEME.status_normal if not latest_tel or latest_tel["battery_pct"] > 30 else THEME.accent_amber
        render_kpi_card(
            "Battery & Telemetry Time",
            bat_text,
            latest_tel["timestamp"] if latest_tel else "Ready at dock",
            bat_color,
        )

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    if not frames:
        st.info("No simulated frames processed yet. Click **Start Patrol**, **Step +1 Frame**, or **Ingest All 32 Frames**.")
    else:
        col_a, col_b = st.columns([1.22, 1.0])
        with col_a:
            render_section_title("GPS Tactical Map & Zone Boundaries", "Simulated drone trajectory")
            df_tel = pd.DataFrame(telemetry_rows)
            fig = px.scatter(
                df_tel,
                x="longitude",
                y="latitude",
                color="altitude_m",
                text="frame_id",
                hover_data=["location", "timestamp", "flight_mode", "battery_pct"],
                color_continuous_scale=[[0.0, "#91D6A2"], [0.5, "#C5F36A"], [1.0, "#D68A43"]],
            )
            # Draw property zone boundary boxes from ZONE_MAP
            box_half_lon = 0.00018
            box_half_lat = 0.00012
            for zname, zc in ZONE_MAP.items():
                is_restricted = zname in SECURITY_CONFIG.restricted_zones
                line_col = "rgba(255, 98, 92, 0.55)" if is_restricted else "rgba(197, 243, 106, 0.35)"
                fill_col = "rgba(255, 98, 92, 0.06)" if is_restricted else "rgba(197, 243, 106, 0.04)"
                fig.add_shape(
                    type="rect",
                    x0=zc.longitude - box_half_lon,
                    y0=zc.latitude - box_half_lat,
                    x1=zc.longitude + box_half_lon,
                    y1=zc.latitude + box_half_lat,
                    line=dict(color=line_col, width=1.2, dash="dash" if is_restricted else "solid"),
                    fillcolor=fill_col,
                    layer="below",
                )
                fig.add_annotation(
                    x=zc.longitude,
                    y=zc.latitude - box_half_lat - 0.00003,
                    text=zname,
                    showarrow=False,
                    font=dict(size=9, color="#FF625C" if is_restricted else "#A5B09E", family="JetBrains Mono"),
                )

            # Flight trajectory polyline
            fig.add_trace(
                go.Scatter(
                    x=df_tel["longitude"],
                    y=df_tel["latitude"],
                    mode="lines",
                    line=dict(color="#C5F36A", width=1.8, dash="dot"),
                    name="Trajectory",
                    hoverinfo="skip",
                )
            )
            fig.update_traces(
                selector=dict(mode="markers+text"),
                textposition="top center",
                textfont=dict(size=9, color=THEME.text_primary, family="JetBrains Mono"),
                marker=dict(size=9, line=dict(width=1, color=THEME.bg_primary)),
            )
            fig.update_layout(height=385, xaxis_title="Longitude", yaxis_title="Latitude")
            st.plotly_chart(style_plotly_figure(fig), width="stretch")

        with col_b:
            render_section_title("Latest Observation Panel", "Simulated text feed (not live CV)")
            if latest_frame:
                gps_line = (
                    f"GPS {latest_tel['latitude']:.5f}, {latest_tel['longitude']:.5f} · ALT {latest_tel['altitude_m']:.1f}m"
                    if latest_tel
                    else ""
                )
                st.markdown(
                    f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_lime};">'
                    f'<div class="sg-mono" style="font-size:0.76rem; color:{THEME.text_muted};">'
                    f'<strong style="color:{THEME.accent_lime};">{html.escape(latest_frame["frame_id"])}</strong> · '
                    f'{html.escape(latest_frame["timestamp"])} · {html.escape(latest_frame["location"])}'
                    "</div>"
                    f'<p style="margin:0.5rem 0; color:{THEME.text_primary}; font-size:0.88rem;">{html.escape(latest_frame["description"])}</p>'
                    f'<div class="sg-mono" style="font-size:0.75rem; color:{THEME.status_normal};">'
                    f'CLASS: <strong>{html.escape(latest_frame["event_classification"])}</strong> · CONF: {latest_frame["confidence"]:.2f}<br/>'
                    f'<span style="color:{THEME.text_muted};">{html.escape(gps_line)}</span>'
                    "</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

            render_section_title("Latest Detections", "Most recent SQLite entries")
            latest_dets = detections[-6:][::-1] if detections else []
            if not latest_dets:
                st.caption("No objects detected in ingested frames so far.")
            else:
                df_det = pd.DataFrame(latest_dets)[
                    ["frame_id", "timestamp", "location", "object_type", "object_label", "identifier", "confidence"]
                ]
                st.dataframe(df_det, width="stretch", hide_index=True)

    if st.session_state.get("patrol_running", False):
        time.sleep(0.55)
        st.rerun()
