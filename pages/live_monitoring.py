"""Page 2: Live Drone Operations & Flight-Path Map."""

from __future__ import annotations

import html
import time

import pandas as pd
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import ZONE_MAP, generate_simulated_patrol
from ui.data_service import (
    clear_database_for_empty_state,
    ingest_custom_simulated_frame,
    reload_full_demo_patrol,
    step_live_patrol,
)
from ui.map_view import build_property_tactical_map
from ui.styles import render_kpi_card, render_page_header, render_section_title


def render(repo: SkyGuardRepository) -> None:
    """Render Live Drone Operations workspace with flight-path map, telemetry HUD, and simulator controls."""
    render_page_header(
        "Live Drone Operations",
        "Simulated drone-in-a-box flight trajectory, perimeter telemetry HUD, and incremental SQLite patrol ingestion.",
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
    alerts = repo.list_alerts(limit=200)

    latest_tel = telemetry_rows[-1] if telemetry_rows else None
    latest_frame = frames[-1] if frames else None

    st.progress(
        min(len(frames) / max(total_scenarios, 1), 1.0),
        text=f"Simulated Patrol Progress: {len(frames)} / {total_scenarios} frames ingested",
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        mode = latest_tel["flight_mode"] if latest_tel else "DOCKED_STANDBY"
        render_kpi_card(
            "Operational Mode",
            "PATROLLING" if running else mode,
            latest_tel["drone_id"] if latest_tel else "SKYGUARD-DRONE-01",
            THEME.accent_orange if running else (THEME.status_normal if latest_tel else THEME.text_muted),
        )
    with k2:
        render_kpi_card(
            "Current Zone",
            latest_tel["location"] if latest_tel else "Drone Dock Pad",
            f"{latest_tel['latitude']:.5f}, {latest_tel['longitude']:.5f}" if latest_tel else "Docked",
            THEME.accent_steel,
        )
    with k3:
        render_kpi_card(
            "Altitude",
            f"{latest_tel['altitude_m']:.1f} m" if latest_tel else "0.0 m",
            "Above ground level",
            THEME.accent_steel,
        )
    with k4:
        render_kpi_card(
            "Speed & Heading",
            f"{latest_tel['speed_mps']:.1f} m/s" if latest_tel else "0.0 m/s",
            f"Heading {latest_tel['heading_deg']:.0f}°" if latest_tel else "Heading 0°",
            THEME.accent_steel,
        )
    with k5:
        bat_val = f"{latest_tel['battery_pct']:.1f}%" if latest_tel else "100.0%"
        bat_col = THEME.status_normal if not latest_tel or latest_tel["battery_pct"] > 30 else THEME.status_warning
        render_kpi_card(
            "Battery",
            bat_val,
            latest_tel["timestamp"] if latest_tel else "Ready at dock",
            bat_col,
        )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    if not frames:
        st.info("No simulated frames processed yet. Click **Start Patrol**, **Step +1 Frame**, or **Ingest All 32 Frames**.")
    else:
        col_a, col_b = st.columns([1.32, 1.0])
        with col_a:
            render_section_title("Live Flight-Path Map & Zone Perimeters", "Simulated telemetry track")
            fig = build_property_tactical_map(telemetry_rows, alerts, height=430)
            st.plotly_chart(fig, width="stretch")

        with col_b:
            render_section_title("Latest Processed Observation", "Simulated vision feed (not live CV)")
            if latest_frame:
                gps_line = (
                    f"GPS {latest_tel['latitude']:.5f}, {latest_tel['longitude']:.5f} · ALT {latest_tel['altitude_m']:.1f}m"
                    if latest_tel
                    else ""
                )
                st.markdown(
                    f'<div class="sg-card" style="border-left: 3px solid {THEME.accent_orange};">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">'
                    f'<div class="sg-mono" style="font-size:0.76rem; color:{THEME.text_muted};">'
                    f'<strong style="color:{THEME.accent_orange};">{html.escape(latest_frame["frame_id"])}</strong> · '
                    f'{html.escape(latest_frame["timestamp"])} · {html.escape(latest_frame["location"])}</div>'
                    '<span class="sg-sim-tag">SIMULATED</span>'
                    "</div>"
                    f'<p style="margin:0.55rem 0; color:{THEME.text_primary}; font-size:0.88rem;">{html.escape(latest_frame["description"])}</p>'
                    f'<div class="sg-mono" style="font-size:0.74rem; color:{THEME.status_normal};">'
                    f'CLASS: <strong>{html.escape(latest_frame["event_classification"])}</strong> · CONF: {latest_frame["confidence"]:.2f}<br/>'
                    f'<span style="color:{THEME.text_muted};">{html.escape(gps_line)}</span>'
                    "</div>"
                    "</div>",
                    unsafe_allow_html=True,
                )

            render_section_title("Recent Detections", "Most recent SQLite entries")
            latest_dets = detections[-6:][::-1] if detections else []
            if not latest_dets:
                st.caption("No objects detected in ingested frames so far.")
            else:
                df_det = pd.DataFrame(latest_dets)[
                    ["frame_id", "timestamp", "location", "object_type", "object_label", "identifier", "confidence"]
                ]
                st.dataframe(df_det, width="stretch", hide_index=True)

    with st.expander("Custom Simulated Frame Testing (Dynamic Input Inspector)", expanded=False):
        st.caption(
            "Submit a custom [SIMULATED] drone observation packet to verify live object detection "
            "(e.g., Ford F150, multi-person scenes), epistemic logging, and alert evaluation in SQLite."
        )
        p1, p2, p3 = st.columns(3)
        if p1.button("Preset: Blue Ford F150", key="preset_f150", width="stretch"):
            st.session_state["custom_loc"] = "Main Gate"
            st.session_state["custom_ts"] = "2026-12-03T12:00:00"
            st.session_state["custom_desc"] = "Blue Ford F150 spotted near Main Gate keypad at 12:00."
        if p2.button("Preset: Midnight Intruder", key="preset_intruder", width="stretch"):
            st.session_state["custom_loc"] = "Server Annex"
            st.session_state["custom_ts"] = "2026-12-03T00:35:00"
            st.session_state["custom_desc"] = "Unauthorized person climbing Server Annex fence at midnight."
        if p3.button("Preset: Guard + Intruder", key="preset_guard_intr", width="stretch"):
            st.session_state["custom_loc"] = "Fuel Depot"
            st.session_state["custom_ts"] = "2026-12-03T23:40:00"
            st.session_state["custom_desc"] = "A security guard spotted an intruder near Fuel Depot perimeter."

        c_loc, c_ts = st.columns(2)
        zone_options = list(ZONE_MAP.keys()) + ["Garage"]
        with c_loc:
            custom_loc = st.selectbox("Zone / Sector", zone_options, key="custom_loc")
        with c_ts:
            custom_ts = st.text_input("ISO Timestamp", value="2026-12-03T12:00:00", key="custom_ts")
        custom_desc = st.text_input(
            "Simulated Frame Observation Text",
            value="Blue Ford F150 spotted near Main Gate keypad at 12:00.",
            key="custom_desc",
        )
        if st.button("Process Custom Frame", type="primary", key="btn_process_custom"):
            if not custom_desc.strip():
                st.warning("Enter an observation description first.")
            else:
                res = ingest_custom_simulated_frame(
                    repo,
                    location=custom_loc,
                    timestamp=custom_ts,
                    description=custom_desc,
                )
                st.session_state["last_custom_result"] = res
                st.rerun()

        last_custom = st.session_state.get("last_custom_result")
        if last_custom:
            f_res = last_custom["frame"]
            dets_res = last_custom["detections"]
            alr_res = last_custom.get("alerts", [])
            det_summary = ", ".join(f"{d['object_label']} ({d['object_type']})" for d in dets_res) or "None"
            alr_summary = ", ".join(f"{a['alert_id']} [{a['severity']}]" for a in alr_res) or "No alert triggered"
            st.success(
                f"Processed {f_res['frame_id']} @ {f_res['location']} · Detections: {det_summary} · Alerts: {alr_summary}"
            )

    if st.session_state.get("patrol_running", False):
        time.sleep(0.55)
        st.rerun()
