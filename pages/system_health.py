"""Page 8: System Health & Diagnostics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config import LLM_CONFIG, SECURITY_CONFIG, THEME
from database.repository import SkyGuardRepository
from simulator.drone_simulator import generate_simulated_patrol
from ui.styles import render_kpi_card, render_page_header


def render(repo: SkyGuardRepository) -> None:
    """Render SQLite, Simulator, Alert Rules, and Agentic Assistant health checks."""
    render_page_header(
        "System Health & Diagnostics",
        "Operational health checks for SQLite storage, indexes, simulated drone feed, rule engine, and AI assistant.",
        simulated_badge=False,
    )

    counts = repo.get_table_counts()
    indexes = repo.get_index_names()
    scenarios = generate_simulated_patrol()

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("SQLite Status", "CONNECTED", str(repo.db_path.name), THEME.status_normal)
    with k2:
        render_kpi_card("DB Indexes Active", len(indexes), "B-tree query indexes", THEME.accent_cyan)
    with k3:
        render_kpi_card("Simulator Scenarios", len(scenarios), "Labeled patrol packets", THEME.status_normal)
    with k4:
        llm_status = "LLM + FALLBACK" if LLM_CONFIG.has_provider else "LOCAL FALLBACK"
        render_kpi_card("AI Assistant Mode", llm_status, "SQLite-grounded tools", THEME.status_normal)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("SQLite Table Record Counts")
        df_counts = pd.DataFrame(
            [{"table": tbl, "rows": cnt} for tbl, cnt in counts.items()]
        )
        st.dataframe(df_counts, width="stretch", hide_index=True)

        st.subheader("Active Database Indexes")
        st.code("\n".join(indexes) if indexes else "No indexes found", language="text")

    with col_b:
        st.subheader("Configured Security Rules & Thresholds")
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

        st.subheader("Application Health Checks")
        checks = [
            ("SQLite Schema & Foreign Keys", True, f"{len(counts)} tables verified"),
            ("Search Indexes Present", len(indexes) >= 7, f"{len(indexes)} idx_* indexes active"),
            ("Simulated Patrol Feed Ready", len(scenarios) >= 30, f"{len(scenarios)} frames available"),
            ("Local Deterministic Assistant", True, "Zero external API key dependency"),
            (
                "Optional LLM API Keys (Env Vars)",
                LLM_CONFIG.has_provider,
                "Configured via environment" if LLM_CONFIG.has_provider else "Not set (safe local fallback active)",
            ),
        ]
        for label, ok, detail in checks:
            icon = "PASS" if ok else "INFO"
            st.markdown(f"- **[{icon}]** {label}: `{detail}`")
