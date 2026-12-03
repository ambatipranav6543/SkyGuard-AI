"""Page 5: Drone Frame Explorer."""

from __future__ import annotations

import html
import pandas as pd
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import render_page_header


def render(repo: SkyGuardRepository) -> None:
    """Render searchable frame explorer with telemetry and detection overlays."""
    render_page_header(
        "Frame Explorer",
        "Inspect individual simulated drone frames, synchronized GPS telemetry, and extracted object detections.",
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

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.3, 1.5])
    with c1:
        obj_filter = st.selectbox("Object Type", object_types)
    with c2:
        loc_filter = st.selectbox("Location", ["All"] + locations)
    with c3:
        start_ts = st.text_input("Start Timestamp (ISO)", value=min_ts)
    with c4:
        end_ts = st.text_input("End Timestamp (ISO)", value=max_ts)

    text_query = st.text_input("Search Frame ID or Description", placeholder="e.g., FRM-009, blue truck, backpack")

    # Use indexed repository queries when filtering by object or time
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
        [f"{f['frame_id']} — {f['timestamp']} ({f['location']})" for f in matched_frames],
    )
    frame_id = selected_id.split(" — ")[0]
    frame = next(f for f in matched_frames if f["frame_id"] == frame_id)
    telemetry = repo.get_telemetry_for_frame(frame_id)
    frame_dets = dets_by_frame.get(frame_id, [])

    left, right = st.columns([1.4, 1.0])
    with left:
        st.markdown(
            f"""
            <div class="soc-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="font-size:1.05rem;">{html.escape(frame['frame_id'])} · {html.escape(frame['location'])}</strong>
                    <span class="soc-sim-tag">SIMULATED OBSERVATION</span>
                </div>
                <div style="font-size:0.82rem; color:{THEME.text_muted}; margin-top:4px;">
                    Timestamp: {html.escape(frame['timestamp'])} | Camera: {html.escape(frame['camera_id'])} |
                    Classification: <strong>{html.escape(frame['event_classification'])}</strong> | Confidence: {frame['confidence']:.2f}
                </div>
                <p style="margin-top:0.75rem; font-size:0.95rem; color:{THEME.text_primary};">{html.escape(frame['description'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.subheader("Extracted Detections")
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
        st.subheader("Associated Drone Telemetry")
        if not telemetry:
            st.warning("No telemetry row linked to this frame.")
        else:
            st.markdown(
                f"""
                <div class="soc-card">
                    <div style="font-size:0.86rem; line-height:1.7; color:{THEME.text_primary};">
                        <strong>Drone ID:</strong> {html.escape(telemetry['drone_id'])}<br/>
                        <strong>Flight Mode:</strong> {html.escape(telemetry['flight_mode'])}<br/>
                        <strong>Telemetry Timestamp:</strong> {html.escape(telemetry['timestamp'])}<br/>
                        <strong>Coordinates:</strong> {telemetry['latitude']:.6f}, {telemetry['longitude']:.6f}<br/>
                        <strong>Altitude:</strong> {telemetry['altitude_m']:.1f} m<br/>
                        <strong>Speed / Heading:</strong> {telemetry['speed_mps']:.1f} m/s · {telemetry['heading_deg']:.0f}°<br/>
                        <strong>Battery:</strong> {telemetry['battery_pct']:.1f}%
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
