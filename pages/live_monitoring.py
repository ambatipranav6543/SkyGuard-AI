"""Page 2: Live Drone Patrol Monitoring."""

from __future__ import annotations

import html
import time

import pandas as pd
import plotly.express as px
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import generate_simulated_patrol
from ui.data_service import (
    clear_database_for_empty_state,
    reload_full_demo_patrol,
    step_live_patrol,
)
from ui.styles import render_kpi_card, render_page_header, style_plotly_figure


def render(repo: SkyGuardRepository) -> None:
    """Render the Live Monitoring simulation console."""
    render_page_header(
        "Live Drone Patrol Monitoring",
        "Interactive simulated drone patrol stream with synchronized GPS telemetry, frame ingestion, and real-time detections.",
    )

    total_scenarios = len(generate_simulated_patrol())
    cursor = int(st.session_state.get("patrol_cursor", repo.get_table_counts()["frames"]))
    running = bool(st.session_state.get("patrol_running", False))

    # Patrol Control Bar
    ctrl1, ctrl2, ctrl3, ctrl4, ctrl5 = st.columns([1.2, 1.2, 1.2, 1.4, 1.4])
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

    # Incremental streaming step when patrol_running is active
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

    # Drone Status Strip
    st.progress(min(len(frames) / max(total_scenarios, 1), 1.0), text=f"Simulated Patrol Progress: {len(frames)} / {total_scenarios} frames ingested")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
        render_kpi_card("Drone Status", "PATROLLING" if running else mode, latest_tel["drone_id"] if latest_tel else "SKYGUARD-DRONE-01", THEME.status_normal if latest_tel else THEME.text_muted)
    with k2:
        render_kpi_card("Current Zone", latest_tel["location"] if latest_tel else "Drone Dock Pad", latest_tel["camera_id"] if latest_tel else "CAM-HOME-01", THEME.accent_cyan)
    with k3:
        alt_text = f"{latest_tel['altitude_m']:.1f} m" if latest_tel else "0.0 m"
        speed_text = f"Speed: {latest_tel['speed_mps']:.1f} m/s | Hdg: {latest_tel['heading_deg']:.0f}°" if latest_tel else "Stationary"
        render_kpi_card("Altitude & Motion", alt_text, speed_text, THEME.accent_cyan)
    with k4:
        bat_text = f"{latest_tel['battery_pct']:.1f}%" if latest_tel else "100.0%"
        bat_color = THEME.status_normal if not latest_tel or latest_tel["battery_pct"] > 30 else THEME.status_warning
        render_kpi_card("Battery Level", bat_text, latest_tel["timestamp"] if latest_tel else "Ready at dock", bat_color)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    if not frames:
        st.info("No frames processed yet. Click **Start Patrol**, **Step +1 Frame**, or **Ingest All 32 Frames** above.")
    else:
        col_a, col_b = st.columns([1.2, 1.0])
        with col_a:
            st.subheader("Telemetry Flight Path & Altitude")
            df_tel = pd.DataFrame(telemetry_rows)
            fig = px.scatter(
                df_tel,
                x="longitude",
                y="latitude",
                color="altitude_m",
                text="frame_id",
                hover_data=["location", "timestamp", "flight_mode", "battery_pct"],
                color_continuous_scale="Tealgrn",
                title="Simulated Drone GPS Coordinates",
            )
            fig.update_traces(textposition="top center", marker=dict(size=10))
            fig.update_layout(height=340)
            st.plotly_chart(style_plotly_figure(fig), width="stretch")

        with col_b:
            st.subheader("Latest Processed Frame")
            if latest_frame:
                st.markdown(
                    f"""
                    <div class="soc-card">
                        <div style="font-size:0.82rem; color:{THEME.text_muted};">
                            <strong>{html.escape(latest_frame['frame_id'])}</strong> · {html.escape(latest_frame['timestamp'])} · {html.escape(latest_frame['location'])}
                        </div>
                        <p style="margin:0.5rem 0; color:{THEME.text_primary};">{html.escape(latest_frame['description'])}</p>
                        <div style="font-size:0.82rem; color:{THEME.accent_cyan};">
                            Classification: <strong>{html.escape(latest_frame['event_classification'])}</strong> (Confidence: {latest_frame['confidence']:.2f})
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.subheader("Latest Detections")
            latest_dets = detections[-6:][::-1] if detections else []
            if not latest_dets:
                st.caption("No objects detected in ingested frames so far.")
            else:
                df_det = pd.DataFrame(latest_dets)[
                    ["frame_id", "timestamp", "location", "object_type", "object_label", "identifier", "confidence"]
                ]
                st.dataframe(df_det, width="stretch", hide_index=True)

    # Continue live streaming if patrol_running is True
    if st.session_state.get("patrol_running", False):
        time.sleep(0.55)
        st.rerun()
