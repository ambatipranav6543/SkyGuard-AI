"""Page 4: Incident Response & Security Alerts Workspace."""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import (
    SEVERITY_COLORS,
    render_kpi_card,
    render_page_header,
    render_section_title,
    severity_badge_html,
    status_pill_html,
)

SEVERITY_ORDER = ("Critical", "High", "Medium", "Low", "Informational")


def render(repo: SkyGuardRepository) -> None:
    """Render severity-based incident response workspace with evidence and audit history."""
    render_page_header(
        "Security Alerts & Incident Response",
        "Severity hierarchy, trigger explanations, deduplicated supporting frames, and operator workflow actions.",
        icon_name="alert",
    )

    breakdown = repo.get_alert_severity_breakdown()
    cols = st.columns(5)
    for col, sev in zip(cols, SEVERITY_ORDER):
        with col:
            render_kpi_card(sev, breakdown[sev], "Alerts", SEVERITY_COLORS.get(sev, THEME.text_muted))

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    all_alerts = repo.list_alerts(limit=500)
    if not all_alerts:
        st.info("No security alerts recorded yet.")
        return

    all_locations = sorted({a["location"] for a in all_alerts})
    f1, f2, f3 = st.columns(3)
    with f1:
        sel_sev = st.multiselect("Filter by Severity", list(SEVERITY_ORDER), default=[])
    with f2:
        sel_status = st.multiselect("Filter by Investigation Status", ["open", "acknowledged", "resolved"], default=[])
    with f3:
        sel_loc = st.multiselect("Filter by Location", all_locations, default=[])

    filtered = [
        a
        for a in all_alerts
        if (not sel_sev or a["severity"] in sel_sev)
        and (not sel_status or a["status"] in sel_status)
        and (not sel_loc or a["location"] in sel_loc)
    ]

    if not filtered:
        st.warning("No alerts match the selected filters.")
        return

    pg1, pg2, pg3 = st.columns([1.0, 1.0, 3.0])
    with pg1:
        page_size = st.selectbox("Alerts per page", [5, 10, 20], index=2)
    total_pages = max(1, math.ceil(len(filtered) / page_size))
    with pg2:
        page_num = st.number_input("Alert Page", min_value=1, max_value=total_pages, value=1, step=1)
    with pg3:
        st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
        st.caption(f"Displaying {len(filtered)} of {len(all_alerts)} alerts · Page {page_num} of {total_pages}.")

    start_idx = (int(page_num) - 1) * page_size
    page_alerts = filtered[start_idx : start_idx + page_size]

    for alert in page_alerts:
        supporting_frames = repo.get_supporting_frame_records_for_alert(alert["alert_id"])
        frame_ids_str = ", ".join(f["frame_id"] for f in supporting_frames) or ", ".join(alert["supporting_frame_ids"])
        sev_color = SEVERITY_COLORS.get(alert["severity"], THEME.border_tactical)
        dedup_note = (
            f" · Merged {len(supporting_frames)} frames (deduplicated)"
            if len(supporting_frames) > 1
            else ""
        )

        st.markdown(
            f'<div class="sg-card" style="border-left: 4px solid {sev_color};">'
            '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">'
            "<div>"
            f'<strong style="font-size:0.98rem; color:{THEME.text_primary};">{html.escape(alert["alert_id"])} · {html.escape(alert["title"])}</strong>'
            f'<div class="sg-mono" style="font-size:0.74rem; color:{THEME.text_muted}; margin-top:3px;">'
            f'Rule: <code>{html.escape(alert["rule_name"])}</code> · Sector: {html.escape(alert["location"])} · '
            f'Created: {html.escape(alert["timestamp"])} · Updated: {html.escape(alert["last_updated_at"])}{html.escape(dedup_note)}'
            "</div>"
            "</div>"
            f'<div>{severity_badge_html(alert["severity"])} {status_pill_html(alert["status"])}</div>'
            "</div>"
            f'<p style="margin:0.6rem 0 0.45rem 0; color:{THEME.text_primary}; font-size:0.88rem;">{html.escape(alert["description"])}</p>'
            f'<div style="font-size:0.82rem; color:{THEME.text_muted}; line-height:1.55;">'
            f'<strong style="color:{THEME.text_primary};">Trigger Explanation:</strong> {html.escape(alert["reason"])}<br/>'
            f'<strong style="color:{THEME.text_primary};">Recommended Response:</strong> {html.escape(alert["recommended_action"])}<br/>'
            f'<strong style="color:{THEME.text_primary};">Supporting Frame IDs:</strong> <code>{html.escape(frame_ids_str)}</code>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        act_col1, act_col2, act_col3 = st.columns([1.15, 1.15, 4.7])
        with act_col1:
            if alert["status"] != "acknowledged":
                if st.button("Acknowledge", key=f"ack_{alert['alert_id']}", width="stretch"):
                    repo.update_alert_status(alert["alert_id"], "acknowledged")
                    st.rerun()
        with act_col2:
            if alert["status"] != "resolved":
                if st.button("Resolve", key=f"res_{alert['alert_id']}", width="stretch"):
                    repo.update_alert_status(alert["alert_id"], "resolved")
                    st.rerun()
        with act_col3:
            with st.expander(f"Inspect Supporting Evidence ({len(supporting_frames)} frame(s)) — {alert['alert_id']}"):
                for frame in supporting_frames:
                    tel = repo.get_telemetry_for_frame(frame["frame_id"])
                    tel_note = (
                        f" | Alt: {tel['altitude_m']}m | GPS: {tel['latitude']:.5f}, {tel['longitude']:.5f}"
                        if tel
                        else ""
                    )
                    st.markdown(
                        f"- **{frame['frame_id']}** (`{frame['timestamp']}` @ **{frame['location']}**{tel_note}): {frame['description']}"
                    )

    render_section_title("Alert Audit History", "Investigation status summary")
    hist_rows = [
        {
            "alert_id": a["alert_id"],
            "severity": a["severity"],
            "status": a["status"],
            "rule": a["rule_name"],
            "location": a["location"],
            "created": a["timestamp"],
            "last_updated": a["last_updated_at"],
            "frames": ", ".join(a["supporting_frame_ids"]),
        }
        for a in filtered
    ]
    st.dataframe(pd.DataFrame(hist_rows), width="stretch", hide_index=True)
