"""Enterprise dark-navy Security Operations Center (SOC) design system for SkyGuard AI."""

from __future__ import annotations

import html
import streamlit as st

from config import THEME

SEVERITY_COLORS: dict[str, str] = {
    "Critical": "#EF4444",
    "critical": "#EF4444",
    "High": "#FB923C",
    "high": "#FB923C",
    "Medium": "#F59E0B",
    "medium": "#F59E0B",
    "warning": "#F59E0B",
    "Low": "#38BDF8",
    "low": "#38BDF8",
    "Informational": "#10B981",
    "informational": "#10B981",
    "normal": "#10B981",
}


def apply_soc_theme() -> None:
    """Inject modern glassmorphic dark-navy SOC styling with responsive rules."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }}
        code, pre, .soc-mono {{
            font-family: 'JetBrains Mono', Consolas, monospace;
        }}
        .stApp {{
            background: radial-gradient(circle at 12% 0%, rgba(56, 189, 248, 0.06) 0%, transparent 42%),
                        linear-gradient(180deg, #070B14 0%, #0B1120 100%);
            color: {THEME.text_primary};
        }}
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #0A101D 0%, #0E1729 100%);
            border-right: 1px solid rgba(56, 189, 248, 0.14);
        }}
        .block-container {{
            padding-top: 1.25rem;
            padding-bottom: 2.25rem;
            max-width: 1400px;
        }}
        /* Sidebar brand & About panel */
        .soc-brand {{
            padding: 0.35rem 0 0.85rem 0;
            border-bottom: 1px solid rgba(148, 163, 184, 0.16);
            margin-bottom: 0.75rem;
        }}
        .soc-brand-title {{
            font-size: 1.22rem;
            font-weight: 700;
            color: #F8FAFC;
            letter-spacing: -0.02em;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }}
        .soc-brand-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #38BDF8;
            box-shadow: 0 0 8px rgba(56, 189, 248, 0.75);
            display: inline-block;
        }}
        .soc-brand-sub {{
            font-size: 0.76rem;
            color: #38BDF8;
            font-weight: 500;
            margin-top: 2px;
        }}
        .soc-about-box {{
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(56, 189, 248, 0.18);
            border-radius: 10px;
            padding: 0.75rem 0.85rem;
            margin-top: 0.9rem;
            font-size: 0.76rem;
            line-height: 1.48;
            color: #CBD5E1;
        }}
        .soc-about-box a {{
            color: #38BDF8;
            text-decoration: none;
            font-weight: 500;
        }}
        .soc-about-box a:hover {{
            text-decoration: underline;
        }}
        /* Glass Command Header */
        .soc-header {{
            background: rgba(15, 23, 42, 0.76);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 12px;
            padding: 0.95rem 1.25rem;
            margin-bottom: 1rem;
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.35);
        }}
        .soc-header h1 {{
            margin: 0;
            font-size: 1.4rem;
            font-weight: 700;
            color: #F8FAFC;
            letter-spacing: -0.015em;
        }}
        .soc-header p {{
            margin: 0.28rem 0 0 0;
            color: #94A3B8;
            font-size: 0.88rem;
        }}
        /* Glass KPI Card */
        .soc-kpi-card {{
            background: rgba(17, 25, 40, 0.78);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 11px;
            padding: 0.9rem 1.05rem;
            height: 100%;
            box-shadow: 0 6px 18px rgba(2, 6, 23, 0.32);
            transition: border-color 0.15s ease;
        }}
        .soc-kpi-card:hover {{
            border-color: rgba(56, 189, 248, 0.38);
        }}
        .soc-kpi-label {{
            font-size: 0.71rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #94A3B8;
            margin-bottom: 0.32rem;
        }}
        .soc-kpi-value {{
            font-size: clamp(1.12rem, 1.5vw, 1.55rem);
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
            word-break: break-word;
        }}
        .soc-kpi-sub {{
            font-size: 0.77rem;
            color: #94A3B8;
            margin-top: 0.28rem;
        }}
        /* Status Banner & Glass Panels */
        .soc-banner {{
            border-radius: 11px;
            padding: 0.85rem 1.15rem;
            border: 1px solid rgba(148, 163, 184, 0.18);
            background: rgba(15, 23, 42, 0.82);
            backdrop-filter: blur(8px);
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.75rem;
            box-shadow: 0 6px 20px rgba(2, 6, 23, 0.32);
        }}
        .soc-card {{
            background: rgba(15, 23, 42, 0.74);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 11px;
            padding: 0.95rem 1.15rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 4px 14px rgba(2, 6, 23, 0.28);
            transition: border-color 0.15s ease;
        }}
        .soc-card:hover {{
            border-color: rgba(56, 189, 248, 0.3);
        }}
        .soc-section-title {{
            font-size: 1rem;
            font-weight: 600;
            color: #F8FAFC;
            margin: 0.3rem 0 0.65rem 0;
            padding-bottom: 0.35rem;
            border-bottom: 1px solid rgba(148, 163, 184, 0.15);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .soc-section-cap {{
            font-size: 0.76rem;
            font-weight: 400;
            color: #94A3B8;
        }}
        .soc-pill {{
            display: inline-block;
            padding: 0.18rem 0.62rem;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }}
        .soc-sim-tag {{
            display: inline-block;
            background: rgba(56, 189, 248, 0.12);
            color: #38BDF8;
            border: 1px solid rgba(56, 189, 248, 0.32);
            border-radius: 6px;
            padding: 0.15rem 0.55rem;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.04em;
        }}
        /* Polish Streamlit buttons, tabs, inputs, dataframes */
        div.stButton > button {{
            border-radius: 8px;
            border: 1px solid rgba(148, 163, 184, 0.22);
            font-weight: 500;
            font-size: 0.85rem;
            transition: border-color 0.15s ease, background-color 0.15s ease;
        }}
        div.stButton > button:hover {{
            border-color: #38BDF8;
        }}
        button[data-baseweb="tab"] {{
            font-size: 0.88rem;
            font-weight: 600;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 10px;
            overflow: hidden;
        }}
        div[data-testid="stExpander"] {{
            background: rgba(15, 23, 42, 0.65);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 10px;
        }}
        @media (max-width: 900px) {{
            .block-container {{
                padding-left: 0.9rem;
                padding-right: 0.9rem;
            }}
            .soc-header h1 {{
                font-size: 1.2rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, simulated_badge: bool = True) -> None:
    """Render a consistent glassmorphic enterprise SOC page header."""
    badge = '<span class="soc-sim-tag">SIMULATED OBSERVATIONS</span>' if simulated_badge else ""
    header_html = (
        '<div class="soc-header">'
        '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">'
        f"<h1>{html.escape(title)}</h1>{badge}"
        "</div>"
        f"<p>{html.escape(subtitle)}</p>"
        "</div>"
    )
    st.markdown(header_html, unsafe_allow_html=True)


def render_section_title(title: str, caption: str = "") -> None:
    """Render a clean section title with hairline divider."""
    cap_html = f'<span class="soc-section-cap">{html.escape(caption)}</span>' if caption else ""
    st.markdown(
        f'<div class="soc-section-title"><span>{html.escape(title)}</span>{cap_html}</div>',
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str | int,
    subtext: str = "",
    accent_color: str | None = None,
) -> None:
    """Render a glassmorphic KPI card with top accent stripe."""
    border_style = f"border-top: 3px solid {accent_color};" if accent_color else ""
    st.markdown(
        f'<div class="soc-kpi-card" style="{border_style}">'
        f'<div class="soc-kpi-label">{html.escape(str(label))}</div>'
        f'<div class="soc-kpi-value">{html.escape(str(value))}</div>'
        f'<div class="soc-kpi-sub">{html.escape(str(subtext))}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    """Return an HTML pill badge colored by security severity."""
    color = SEVERITY_COLORS.get(severity, "#94A3B8")
    return (
        f'<span class="soc-pill" style="background:{color}1F; color:{color}; '
        f'border:1px solid {color}66;">{html.escape(severity.upper())}</span>'
    )


def status_pill_html(status: str) -> str:
    """Return a clean status pill for alert workflow or system checks."""
    low = status.strip().lower()
    if low in {"resolved", "pass", "connected", "active"}:
        color = "#10B981"
    elif low in {"acknowledged", "info"}:
        color = "#38BDF8"
    else:
        color = "#F59E0B"
    return (
        f'<span class="soc-pill" style="background:{color}1A; color:{color}; '
        f'border:1px solid {color}55;">{html.escape(status.upper())}</span>'
    )


def style_plotly_figure(fig):
    """Apply consistent enterprise dark-navy glass styling to Plotly figures."""
    has_title = bool(getattr(fig.layout.title, "text", None))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(12, 19, 34, 0.72)",
        font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
        title_text=fig.layout.title.text if has_title else "",
        title_font=dict(size=14, color="#F8FAFC"),
        margin=dict(l=16, r=16, t=42 if has_title else 18, b=16),
        legend=dict(
            bgcolor="rgba(15, 23, 42, 0.55)",
            bordercolor="rgba(148, 163, 184, 0.16)",
            borderwidth=1,
            font=dict(color="#CBD5E1", size=11),
        ),
        xaxis=dict(gridcolor="rgba(51, 65, 85, 0.45)", zerolinecolor="rgba(71, 85, 105, 0.6)"),
        yaxis=dict(gridcolor="rgba(51, 65, 85, 0.45)", zerolinecolor="rgba(71, 85, 105, 0.6)"),
    )
    return fig
