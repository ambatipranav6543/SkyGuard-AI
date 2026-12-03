"""Page 3: Event Intelligence Investigation Ledger."""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import render_kpi_card, render_page_header, render_section_title


def render(repo: SkyGuardRepository) -> None:
    """Render searchable, paginated SQLite event logs with epistemic reasoning."""
    render_page_header(
        "Event Intelligence",
        "Search and filter simulated patrol events by frame ID, object, location, event type, time range, and severity.",
        icon_name="events",
    )

    events = repo.list_events(limit=1000)
    if not events:
        st.info("No events found in SQLite. Ingest simulated patrol data to populate event logs.")
        return

    detections = repo.list_detections(limit=1000)
    dets_by_frame: dict[str, list[dict]] = {}
    object_types_set: set[str] = set()
    for d in detections:
        dets_by_frame.setdefault(d["frame_id"], []).append(d)
        object_types_set.add(d["object_type"])

    locations = sorted({e["location"] for e in events})
    event_types = sorted({e["event_type"] for e in events})
    severities = sorted({e["severity"] for e in events})
    timestamps = [e["timestamp"] for e in events]

    f1, f2, f3, f4 = st.columns([1.8, 1.2, 1.2, 1.1])
    with f1:
        keyword = st.text_input("Search frame ID / summary / notes", placeholder="e.g., blue truck, Main Gate, FRM-006")
    with f2:
        sel_locations = st.multiselect("Location", locations, default=[])
    with f3:
        sel_types = st.multiselect("Event Type", event_types, default=[])
    with f4:
        sel_severities = st.multiselect("Severity", severities, default=[])

    t1, t2, t3 = st.columns([1.2, 1.3, 1.3])
    with t1:
        sel_obj = st.selectbox("Object Filter", ["All"] + sorted(object_types_set))
    with t2:
        start_time = st.text_input("Start Time (ISO)", value=timestamps[0])
    with t3:
        end_time = st.text_input("End Time (ISO)", value=timestamps[-1])

    filtered = []
    kw = keyword.strip().lower()
    for ev in events:
        if start_time and ev["timestamp"] < start_time.strip():
            continue
        if end_time and ev["timestamp"] > end_time.strip():
            continue
        if sel_locations and ev["location"] not in sel_locations:
            continue
        if sel_types and ev["event_type"] not in sel_types:
            continue
        if sel_severities and ev["severity"] not in sel_severities:
            continue

        frame_dets = dets_by_frame.get(ev["frame_id"], [])
        if sel_obj != "All" and not any(d["object_type"] == sel_obj for d in frame_dets):
            continue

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
        render_kpi_card("Matching Events", len(filtered), f"of {len(events)} total", THEME.accent_steel)
    with c2:
        render_kpi_card("Critical Events", sum(1 for r in filtered if r["severity"] == "CRITICAL"), "High-risk observations", THEME.status_critical)
    with c3:
        render_kpi_card("Warning Events", sum(1 for r in filtered if r["severity"] == "WARNING"), "Elevated activity", THEME.status_warning)
    with c4:
        render_kpi_card("Normal Events", sum(1 for r in filtered if r["severity"] == "NORMAL"), "Routine patrol logs", THEME.status_normal)

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    if not filtered:
        st.warning("No events match the active filters.")
        return

    pg_c1, pg_c2, pg_c3 = st.columns([1.0, 1.0, 3.0])
    with pg_c1:
        page_size = st.selectbox("Rows per page", [10, 20, 50], index=1)
    total_pages = max(1, math.ceil(len(filtered) / page_size))
    with pg_c2:
        page_num = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
    with pg_c3:
        st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
        st.caption(f"Showing {len(filtered)} of {len(events)} recorded events · Page {page_num} of {total_pages}.")

    start_idx = (int(page_num) - 1) * page_size
    page_rows = filtered[start_idx : start_idx + page_size]

    df = pd.DataFrame(page_rows)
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
            f'<div class="sg-card" style="border-top: 2px solid {THEME.status_normal}; min-height:130px;">'
            f'<div class="sg-mono" style="font-size:0.71rem; font-weight:700; color:{THEME.status_normal}; text-transform:uppercase;">Direct Observation</div>'
            f'<div style="font-size:0.83rem; color:{THEME.text_primary}; margin-top:6px;">{html.escape(match["observation"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    with col_i:
        st.markdown(
            f'<div class="sg-card" style="border-top: 2px solid {THEME.accent_steel}; min-height:130px;">'
            f'<div class="sg-mono" style="font-size:0.71rem; font-weight:700; color:{THEME.accent_steel}; text-transform:uppercase;">Cross-Frame Inference</div>'
            f'<div style="font-size:0.83rem; color:{THEME.text_primary}; margin-top:6px;">{html.escape(match["inference"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    with col_u:
        st.markdown(
            f'<div class="sg-card" style="border-top: 2px solid {THEME.status_warning}; min-height:130px;">'
            f'<div class="sg-mono" style="font-size:0.71rem; font-weight:700; color:{THEME.status_warning}; text-transform:uppercase;">Uncertainty &amp; Limits</div>'
            f'<div style="font-size:0.83rem; color:{THEME.text_primary}; margin-top:6px;">{html.escape(match["uncertainty"])}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
