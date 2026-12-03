"""Page 5: Drone Frame Explorer & Evidence Inspection."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import render_kpi_card, render_page_header, render_section_title, severity_badge_html


def render(repo: SkyGuardRepository) -> None:
    """Render searchable frame explorer with telemetry, detections, and linked events."""
    render_page_header(
        "Frame Explorer",
        "Inspect individual simulated drone frames, synchronized telemetry, extracted detections, and linked security events.",
    )

    all_frames = repo.list_frames(limit=1000)
    if not all_frames:
        st.info("No frames stored in SQLite yet. Load demo data or run Live Monitoring to inspect frames.")
        return

    all_detections = repo.list_detections(limit=1000)
    dets_by_frame: dict[str, list[dict]] = {}
    object_types_set: set[str] = set()
    for det in all_detections:
        dets_by_frame.setdefault(det["frame_id"], []).append(det)
        object_types_set.add(det["object_type"])

    locations = sorted({f["location"] for f in all_frames})
    object_types = ["All"] + sorted(object_types_set)
    timestamps = [f["timestamp"] for f in all_frames]
    min_ts, max_ts = timestamps[0], timestamps[-1]

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.3, 1.3])
    with c1:
        obj_filter = st.selectbox("Object Type", object_types)
    with c2:
        loc_filter = st.selectbox("Location", ["All"] + locations)
    with c3:
        start_ts = st.text_input("Start Timestamp (ISO)", value=min_ts)
    with c4:
        end_ts = st.text_input("End Timestamp (ISO)", value=max_ts)

    text_query = st.text_input("Search Frame ID or Description", placeholder="e.g., FRM-009, blue truck, backpack")

    if obj_filter != "All":
        candidate_frames = repo.search_frames_by_object_type(obj_filter)
    elif start_ts and end_ts:
        candidate_frames = repo.search_frames_by_time(start_ts.strip(), end_ts.strip())
    else:
        candidate_frames = all_frames

    q = text_query.strip().lower()
    matched_frames = []
    for f in candidate_frames:
        if start_ts and f["timestamp"] < start_ts.strip():
            continue
        if end_ts and f["timestamp"] > end_ts.strip():
            continue
        if loc_filter != "All" and f["location"] != loc_filter:
            continue
        if q and q not in f["frame_id"].lower() and q not in f["description"].lower():
            continue
        matched_frames.append(f)

    st.caption(f"Matched {len(matched_frames)} of {len(all_frames)} frames.")
    if not matched_frames:
        st.warning("No frames matched your search criteria.")
        return

    selected_id = st.selectbox(
        "Select Frame to Inspect",
        [f"{f['frame_id']} — {f['timestamp']} · {f['location']} ({f['event_classification']})" for f in matched_frames],
    )
    frame_id = selected_id.split(" — ")[0]
    frame = next(f for f in matched_frames if f["frame_id"] == frame_id)
    telemetry = repo.get_telemetry_for_frame(frame_id)
    frame_dets = dets_by_frame.get(frame_id, [])
    frame_events = repo.get_events_for_frame(frame_id)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Frame ID", frame["frame_id"], frame["camera_id"], THEME.accent_cyan)
    with k2:
        render_kpi_card("Property Zone", frame["location"], frame["timestamp"], THEME.status_normal)
    with k3:
        render_kpi_card("Classification", frame["event_classification"], f"Confidence: {frame['confidence']:.2f}", THEME.status_warning)
    with k4:
        render_kpi_card("Objects Found", len(frame_dets), "Extracted from description", THEME.accent_cyan)

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    left, right = st.columns([1.45, 1.0])
    with left:
        render_section_title("Simulated Frame Observation", frame["frame_id"])
        st.markdown(
            '<div class="soc-card" style="border-left: 3px solid #38BDF8;">'
            '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">'
            f'<strong style="font-size:1rem; color:#F8FAFC;">{html.escape(frame["frame_id"])} · {html.escape(frame["location"])}</strong>'
            '<span class="soc-sim-tag">SIMULATED OBSERVATION</span>'
            "</div>"
            f'<div style="font-size:0.79rem; color:{THEME.text_muted}; margin-top:4px;">'
            f'Timestamp: {html.escape(frame["timestamp"])} · Camera: {html.escape(frame["camera_id"])} · Confidence: {frame["confidence"]:.2f}'
            "</div>"
            f'<p style="margin-top:0.65rem; font-size:0.93rem; color:{THEME.text_primary};">{html.escape(frame["description"])}</p>'
            "</div>",
            unsafe_allow_html=True,
        )

        render_section_title("Extracted Detections", f"{len(frame_dets)} record(s)")
        if not frame_dets:
            st.info("No people or vehicles detected in this frame.")
        else:
            det_rows = [
                {
                    "object_type": d["object_type"],
                    "label": d["object_label"],
                    "color": d.get("color") or "—",
                    "identifier": d.get("identifier") or "Not observed",
                    "attributes": ", ".join(f"{k}={v}" for k, v in d.get("attributes", {}).items()) or "—",
                    "confidence": d["confidence"],
                }
                for d in frame_dets
            ]
            st.dataframe(pd.DataFrame(det_rows), width="stretch", hide_index=True)

    with right:
        render_section_title("Associated Drone Telemetry", "Timestamp-aligned")
        if not telemetry:
            st.warning("No telemetry row linked to this frame.")
        else:
            sync_ok = telemetry["timestamp"] == frame["timestamp"] and telemetry["location"] == frame["location"]
            sync_badge = severity_badge_html("Informational") if sync_ok else severity_badge_html("Critical")
            st.markdown(
                '<div class="soc-card">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">'
                f'<strong>{html.escape(telemetry["drone_id"])}</strong>{sync_badge}'
                "</div>"
                f'<div style="font-size:0.84rem; line-height:1.7; color:{THEME.text_primary};">'
                f'<strong>Flight Mode:</strong> <code>{html.escape(telemetry["flight_mode"])}</code><br/>'
                f'<strong>Telemetry Time:</strong> {html.escape(telemetry["timestamp"])}<br/>'
                f'<strong>GPS Coordinates:</strong> {telemetry["latitude"]:.6f}, {telemetry["longitude"]:.6f}<br/>'
                f'<strong>Altitude:</strong> {telemetry["altitude_m"]:.1f} m<br/>'
                f'<strong>Speed / Heading:</strong> {telemetry["speed_mps"]:.1f} m/s · {telemetry["heading_deg"]:.0f}°<br/>'
                f'<strong>Battery:</strong> {telemetry["battery_pct"]:.1f}%'
                "</div>"
                "</div>",
                unsafe_allow_html=True,
            )

        render_section_title("Linked Security Events", f"{len(frame_events)} event(s)")
        if not frame_events:
            st.caption("No event rows attached to this frame.")
        else:
            for ev in frame_events:
                st.markdown(
                    '<div class="soc-card">'
                    f'<div style="display:flex; justify-content:space-between; align-items:center;">'
                    f'<strong>{html.escape(ev["event_type"])}</strong>{severity_badge_html(ev["severity"])}'
                    "</div>"
                    f'<div style="font-size:0.82rem; color:#CBD5E1; margin-top:4px;">{html.escape(ev["summary"])}</div>'
                    "</div>",
                    unsafe_allow_html=True,
                )
