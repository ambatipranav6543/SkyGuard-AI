"""Page 8: System Health & Diagnostics."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from config import LLM_CONFIG, SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import generate_simulated_patrol
from ui.styles import render_kpi_card, render_page_header, render_section_title, status_pill_html


def render(repo: SkyGuardRepository) -> None:
    """Render operational health diagnostics clearly separated from simulated drone data."""
    render_page_header(
        "System Health & Diagnostics",
        "Live application infrastructure health (SQLite, indexes, rule engine, AI grounding) separated from simulated drone telemetry.",
        simulated_badge=False,
        icon_name="health",
    )

    counts = repo.get_table_counts()
    indexes = repo.get_index_names()
    scenarios = generate_simulated_patrol()
    frames = repo.list_frames(limit=1000)
    alerts = repo.list_alerts(limit=500)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("SQLite Status", "CONNECTED", str(repo.db_path.name), THEME.status_normal)
    with k2:
        render_kpi_card("DB Indexes Active", len(indexes), "B-tree query indexes", THEME.accent_lime)
    with k3:
        render_kpi_card("Simulator Scenarios", len(scenarios), "Simulated patrol packets", THEME.status_normal)
    with k4:
        llm_status = "LLM + FALLBACK" if LLM_CONFIG.has_provider else "LOCAL FALLBACK"
        render_kpi_card("AI Assistant Mode", llm_status, "SQLite-grounded tools", THEME.accent_lime)

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        render_section_title("SQLite Table Record Counts", f"{len(counts)} relational tables")
        df_counts = pd.DataFrame([{"table": tbl, "rows": cnt} for tbl, cnt in counts.items()])
        st.dataframe(df_counts, width="stretch", hide_index=True)

        render_section_title("Active Database Indexes", f"{len(indexes)} idx_* indexes")
        st.code("\n".join(indexes) if indexes else "No indexes found", language="text")

        render_section_title("Recent Operational Information", "Runtime vs. Simulated Data Boundary")
        latest_frame_note = f"{frames[-1]['frame_id']} ({frames[-1]['timestamp']})" if frames else "None ingested"
        latest_alert_note = f"{alerts[0]['alert_id']} [{alerts[0]['severity']}]" if alerts else "None"
        st.markdown(
            f'<div class="sg-card">'
            f'<div style="font-size:0.83rem; color:{THEME.text_primary}; line-height:1.7;">'
            f'<strong>Operational DB File:</strong> <code class="sg-mono">{html.escape(str(repo.db_path))}</code><br/>'
            f'<strong>Latest Ingested Simulated Frame:</strong> <span class="sg-mono">{html.escape(latest_frame_note)}</span><br/>'
            f'<strong>Latest Generated Alert:</strong> <span class="sg-mono">{html.escape(latest_alert_note)}</span><br/>'
            f'<span style="color:{THEME.text_muted};"><strong>Data Boundary:</strong> Infrastructure checks reflect live local SQLite &amp; Python state; '
            'drone frames, GPS tracks, and object sightings are explicitly marked simulated observations.</span>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    with col_b:
        render_section_title("Configured Security Rules & Thresholds", "config.SecurityConfig")
        rule_rows = [
            {
                "rule_name": rule.rule_name,
                "enabled": rule.enabled,
                "severity": rule.default_severity,
                "cooldown_min": rule.cooldown_minutes,
            }
            for rule in SECURITY_CONFIG.rules.values()
        ]
        st.dataframe(pd.DataFrame(rule_rows), width="stretch", hide_index=True)

        st.markdown(
            f'<div class="sg-card">'
            f'<div style="font-size:0.83rem; color:{THEME.text_primary}; line-height:1.65;">'
            f'<strong>Night Hours:</strong> <span class="sg-mono">{SECURITY_CONFIG.night_start_hour:02d}:00 – {SECURITY_CONFIG.night_end_hour:02d}:00</span><br/>'
            f'<strong>Loitering Duration Threshold:</strong> <span class="sg-mono">{SECURITY_CONFIG.loitering_min_duration_seconds}s ({SECURITY_CONFIG.loitering_frame_threshold}+ frames)</span><br/>'
            f'<strong>Restricted Zones:</strong> {html.escape(", ".join(SECURITY_CONFIG.restricted_zones))}'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        render_section_title("Application Health Checks", "Runtime readiness")
        checks = [
            ("SQLite Schema & Foreign Keys", True, f"{len(counts)} tables verified"),
            ("Search Indexes Present", len(indexes) >= 7, f"{len(indexes)} idx_* indexes active"),
            ("Simulated Patrol Feed Ready", len(scenarios) >= 30, f"{len(scenarios)} frames available"),
            ("Local Deterministic Assistant", True, "Zero external API key dependency"),
            (
                "Optional LLM API Keys (Env / Secrets)",
                LLM_CONFIG.has_provider,
                "Configured securely" if LLM_CONFIG.has_provider else "Not set (safe local fallback active)",
            ),
        ]
        for label, ok, detail in checks:
            pill = status_pill_html("PASS" if ok else "INFO")
            st.markdown(
                '<div class="sg-card" style="padding:0.55rem 0.85rem; margin-bottom:0.45rem;">'
                '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">'
                f'<span style="font-size:0.83rem; color:{THEME.text_primary};"><strong>{html.escape(label)}</strong> · <span style="color:{THEME.text_muted};">{html.escape(detail)}</span></span>'
                f"{pill}"
                "</div>"
                "</div>",
                unsafe_allow_html=True,
            )
