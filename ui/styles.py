"""Enterprise dark-navy Security Operations Center (SOC) CSS and UI components."""

from __future__ import annotations

import html
import streamlit as st

from config import THEME

SEVERITY_COLORS: dict[str, str] = {
    "Critical": THEME.status_critical,
    "critical": THEME.status_critical,
    "High": "#F97316",
    "high": "#F97316",
    "Medium": THEME.status_warning,
    "medium": THEME.status_warning,
    "warning": THEME.status_warning,
    "Low": "#38BDF8",
    "low": "#38BDF8",
    "Informational": THEME.status_normal,
    "informational": THEME.status_normal,
    "normal": THEME.status_normal,
}


def apply_soc_theme() -> None:
    """Inject clean dark navy & charcoal enterprise SOC styles."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {THEME.background_navy};
            color: {THEME.text_primary};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {THEME.surface_charcoal};
            border-right: 1px solid {THEME.border_subtle};
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1360px;
        }}
        .soc-header {{
            background: {THEME.surface_charcoal};
            border: 1px solid {THEME.border_subtle};
            border-radius: 10px;
            padding: 1rem 1.25rem;
            margin-bottom: 1rem;
        }}
        .soc-header h1 {{
            margin: 0;
            font-size: 1.55rem;
            font-weight: 700;
            color: {THEME.text_primary};
            letter-spacing: -0.01em;
        }}
        .soc-header p {{
            margin: 0.25rem 0 0 0;
            color: {THEME.text_muted};
            font-size: 0.92rem;
        }}
        .soc-kpi-card {{
            background-color: {THEME.card_slate};
            border: 1px solid {THEME.border_subtle};
            border-radius: 10px;
            padding: 0.95rem 1.1rem;
            height: 100%;
        }}
        .soc-kpi-label {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {THEME.text_muted};
            margin-bottom: 0.35rem;
        }}
        .soc-kpi-value {{
            font-size: clamp(1.15rem, 1.55vw, 1.6rem);
            font-weight: 700;
            color: {THEME.text_primary};
            line-height: 1.2;
            word-break: break-word;
        }}
        .soc-kpi-sub {{
            font-size: 0.8rem;
            color: {THEME.text_muted};
            margin-top: 0.3rem;
        }}
        .soc-banner {{
            border-radius: 10px;
            padding: 0.85rem 1.1rem;
            border: 1px solid {THEME.border_subtle};
            background-color: {THEME.surface_charcoal};
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
        }}
        .soc-pill {{
            display: inline-block;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }}
        .soc-card {{
            background-color: {THEME.surface_charcoal};
            border: 1px solid {THEME.border_subtle};
            border-radius: 10px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.75rem;
        }}
        .soc-sim-tag {{
            display: inline-block;
            background: rgba(56, 189, 248, 0.14);
            color: {THEME.accent_cyan};
            border: 1px solid rgba(56, 189, 248, 0.35);
            border-radius: 6px;
            padding: 0.12rem 0.5rem;
            font-size: 0.74rem;
            font-weight: 600;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid {THEME.border_subtle};
            border-radius: 8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, simulated_badge: bool = True) -> None:
    """Render a consistent enterprise page header with simulation disclaimer."""
    badge = '<span class="soc-sim-tag">SIMULATED DRONE DATA</span>' if simulated_badge else ""
    header_html = (
        '<div class="soc-header">'
        '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">'
        f"<h1>{html.escape(title)}</h1>{badge}"
        "</div>"
        f"<p>{html.escape(subtitle)}</p>"
        "</div>"
    )
    st.markdown(header_html, unsafe_allow_html=True)


def render_kpi_card(label: str, value: str | int, subtext: str = "", accent_color: str | None = None) -> None:
    """Render a clean KPI card."""
    border_style = f"border-top: 3px solid {accent_color};" if accent_color else ""
    st.markdown(
        f"""
        <div class="soc-kpi-card" style="{border_style}">
            <div class="soc-kpi-label">{html.escape(str(label))}</div>
            <div class="soc-kpi-value">{html.escape(str(value))}</div>
            <div class="soc-kpi-sub">{html.escape(str(subtext))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    """Return an HTML pill badge colored by security severity."""
    color = SEVERITY_COLORS.get(severity, THEME.text_muted)
    return (
        f'<span class="soc-pill" style="background:{color}22; color:{color}; '
        f'border:1px solid {color}66;">{html.escape(severity.upper())}</span>'
    )


def style_plotly_figure(fig):
    """Apply consistent dark navy/charcoal styling to any Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.75)",
        font=dict(color=THEME.text_primary, size=12),
        margin=dict(l=16, r=16, t=38, b=16),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=THEME.text_muted)),
        xaxis=dict(gridcolor=THEME.card_slate, zerolinecolor=THEME.border_subtle),
        yaxis=dict(gridcolor=THEME.card_slate, zerolinecolor=THEME.border_subtle),
    )
    return fig
