"""Page 4: Security Alerts Triage & Evidence."""

from __future__ import annotations

import html

import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import (
    SEVERITY_COLORS,
    render_kpi_card,
    render_page_header,
    severity_badge_html,
    status_pill_html,
)

SEVERITY_ORDER = ("Critical", "High", "Medium", "Low", "Informational")


def render(repo: SkyGuardRepository) -> None:
    """Render 5-level alert triage cards, evidence frame inspection, and workflow actions."""
    render_page_header(
        "Security Alerts",
        "Configurable rule alerts with deduplicated frame evidence, response recommendations, and workflow triage.",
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
        sel_status = st.multiselect("Filter by Status", ["open", "acknowledged", "resolved"], default=[])
    with f3:
        sel_loc = st.multiselect("Filter by Location", all_locations, default=[])

    filtered = [
        a
        for a in all_alerts
        if (not sel_sev or a["severity"] in sel_sev)
        and (not sel_status or a["status"] in sel_status)
        and (not sel_loc or a["location"] in sel_loc)
    ]

    st.caption(f"Displaying {len(filtered)} of {len(all_alerts)} alerts.")

    for alert in filtered:
        supporting_frames = repo.get_supporting_frame_records_for_alert(alert["alert_id"])
        frame_ids_str = ", ".join(f["frame_id"] for f in supporting_frames) or ", ".join(alert["supporting_frame_ids"])
        sev_color = SEVERITY_COLORS.get(alert["severity"], THEME.border_subtle)

        st.markdown(
            f'<div class="soc-card" style="border-left: 4px solid {sev_color};">'
            '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">'
            "<div>"
            f'<strong style="font-size:1rem; color:#F8FAFC;">{html.escape(alert["alert_id"])} · {html.escape(alert["title"])}</strong>'
            f'<div style="font-size:0.79rem; color:{THEME.text_muted}; margin-top:3px;">'
            f'Rule: <code>{html.escape(alert["rule_name"])}</code> · Zone: {html.escape(alert["location"])} · '
            f'Triggered: {html.escape(alert["timestamp"])} · Updated: {html.escape(alert["last_updated_at"])}'
            "</div>"
            "</div>"
            f'<div>{severity_badge_html(alert["severity"])} {status_pill_html(alert["status"])}</div>'
            "</div>"
            f'<p style="margin:0.65rem 0 0.45rem 0; color:{THEME.text_primary}; font-size:0.89rem;">{html.escape(alert["description"])}</p>'
            f'<div style="font-size:0.83rem; color:#CBD5E1; line-height:1.55;">'
            f'<strong>Trigger Reason:</strong> {html.escape(alert["reason"])}<br/>'
            f'<strong>Recommended Action:</strong> {html.escape(alert["recommended_action"])}<br/>'
            f'<strong>Supporting Frame IDs:</strong> <code>{html.escape(frame_ids_str)}</code>'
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
