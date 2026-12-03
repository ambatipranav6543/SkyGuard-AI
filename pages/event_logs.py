"""Page 3: Security Event Logs."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from database.repository import SkyGuardRepository
from ui.styles import render_kpi_card, render_page_header, render_section_title


def render(repo: SkyGuardRepository) -> None:
    """Render searchable and filterable event logs with epistemic reasoning."""
    render_page_header(
        "Security Event Logs",
        "Searchable event ledger linking timestamps, locations, object attributes, and Observation/Inference/Uncertainty reasoning.",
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

    f1, f2, f3, f4 = st.columns([2.0, 1.3, 1.3, 1.1])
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
                "severity": ev["severity"].upper(),
                "summary": ev["summary"],
                "object_attributes": attr_summary,
                "observation": ev["observation_notes"],
                "inference": ev.get("inference_notes") or "",
                "uncertainty": ev.get("uncertainty_notes") or "",
                "confidence": ev["confidence"],
            }
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Matching Events", len(filtered), f"of {len(events)} total", "#38BDF8")
    with c2:
        render_kpi_card("Critical Events", sum(1 for r in filtered if r["severity"] == "CRITICAL"), "High-risk observations", "#EF4444")
    with c3:
        render_kpi_card("Warning Events", sum(1 for r in filtered if r["severity"] == "WARNING"), "Elevated activity", "#F59E0B")
    with c4:
        render_kpi_card("Normal Events", sum(1 for r in filtered if r["severity"] == "NORMAL"), "Routine patrol logs", "#10B981")

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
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

    render_section_title("Epistemic Reasoning Inspector", "Observation vs. Inference vs. Uncertainty")
    selected_fid = st.selectbox("Select Event Frame ID", [row["frame_id"] for row in filtered])
    match = next(row for row in filtered if row["frame_id"] == selected_fid)

    col_o, col_i, col_u = st.columns(3)
    with col_o:
        st.markdown(
            '<div class="soc-card" style="border-top: 3px solid #10B981; min-height:130px;">'
            '<div style="font-size:0.75rem; font-weight:700; color:#10B981; text-transform:uppercase;">Direct Observation</div>'
            f'<div style="font-size:0.84rem; color:#E2E8F0; margin-top:6px;">{html.escape(match["observation"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    with col_i:
        st.markdown(
            '<div class="soc-card" style="border-top: 3px solid #38BDF8; min-height:130px;">'
            '<div style="font-size:0.75rem; font-weight:700; color:#38BDF8; text-transform:uppercase;">Cross-Frame Inference</div>'
            f'<div style="font-size:0.84rem; color:#E2E8F0; margin-top:6px;">{html.escape(match["inference"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    with col_u:
        st.markdown(
            '<div class="soc-card" style="border-top: 3px solid #F59E0B; min-height:130px;">'
            '<div style="font-size:0.75rem; font-weight:700; color:#F59E0B; text-transform:uppercase;">Uncertainty &amp; Limits</div>'
            f'<div style="font-size:0.84rem; color:#E2E8F0; margin-top:6px;">{html.escape(match["uncertainty"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
