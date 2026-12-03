"""Page 3: Security Event Logs."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.repository import SkyGuardRepository
from ui.styles import render_page_header


def render(repo: SkyGuardRepository) -> None:
    """Render searchable and filterable event logs from SQLite."""
    render_page_header(
        "Security Event Logs",
        "Searchable event ledger linking observations, cross-frame inferences, uncertainties, object attributes, and frame IDs.",
    )

    events = repo.list_events(limit=1000)
    if not events:
        st.info("No events found in SQLite. Ingest simulated patrol data to populate event logs.")
        return

    detections = repo.list_detections(limit=1000)
    dets_by_frame: dict[str, list[dict]] = {}
    for d in detections:
        dets_by_frame.setdefault(d["frame_id"], []).append(d)

    locations = sorted({e["location"] for e in events})
    event_types = sorted({e["event_type"] for e in events})
    severities = sorted({e["severity"] for e in events})

    f1, f2, f3, f4 = st.columns([2, 1.3, 1.3, 1.1])
    with f1:
        keyword = st.text_input("Search summary / notes / frame ID", placeholder="e.g., blue truck, Main Gate, FRM-006")
    with f2:
        sel_locations = st.multiselect("Location", locations, default=[])
    with f3:
        sel_types = st.multiselect("Event Type", event_types, default=[])
    with f4:
        sel_severities = st.multiselect("Severity", severities, default=[])

    filtered = []
    kw = keyword.strip().lower()
    for ev in events:
        if sel_locations and ev["location"] not in sel_locations:
            continue
        if sel_types and ev["event_type"] not in sel_types:
            continue
        if sel_severities and ev["severity"] not in sel_severities:
            continue

        frame_dets = dets_by_frame.get(ev["frame_id"], [])
        attr_summary = "; ".join(
            f"{d['object_label']}"
            + (f" [{d['identifier']}]" if d.get("identifier") else "")
            + (f" ({', '.join(f'{k}={v}' for k, v in d['attributes'].items())})" if d.get("attributes") else "")
            for d in frame_dets
        ) or "No objects detected"

        searchable = " ".join(
            [
                ev["frame_id"],
                ev["location"],
                ev["event_type"],
                ev["summary"],
                ev["observation_notes"],
                ev.get("inference_notes") or "",
                attr_summary,
            ]
        ).lower()
        if kw and kw not in searchable:
            continue

        filtered.append(
            {
                "frame_id": ev["frame_id"],
                "timestamp": ev["timestamp"],
                "location": ev["location"],
                "event_type": ev["event_type"],
                "severity": ev["severity"],
                "summary": ev["summary"],
                "object_attributes": attr_summary,
                "observation": ev["observation_notes"],
                "inference": ev.get("inference_notes") or "",
                "uncertainty": ev.get("uncertainty_notes") or "",
                "confidence": ev["confidence"],
            }
        )

    st.caption(f"Showing {len(filtered)} of {len(events)} recorded events.")
    if not filtered:
        st.warning("No events match the active filters.")
        return

    df = pd.DataFrame(filtered)
    st.dataframe(
        df[["frame_id", "timestamp", "location", "event_type", "severity", "summary", "object_attributes", "confidence"]],
        width="stretch",
        hide_index=True,
    )

    with st.expander("Inspect Observation vs. Inference vs. Uncertainty Reasoning"):
        selected_fid = st.selectbox("Select Event Frame ID", [row["frame_id"] for row in filtered])
        match = next(row for row in filtered if row["frame_id"] == selected_fid)
        st.markdown(f"**Observation:** {match['observation']}")
        st.markdown(f"**Inference:** {match['inference']}")
        st.markdown(f"**Uncertainty:** {match['uncertainty']}")
