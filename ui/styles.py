"""Industrial Graphite + Tactical Olive + Signal Lime design system for SkyGuard."""

from __future__ import annotations

import html
import streamlit as st

from config import THEME

SEVERITY_COLORS: dict[str, str] = {
    "Critical": THEME.status_critical,
    "critical": THEME.status_critical,
    "High": "#E67E45",
    "high": "#E67E45",
    "Medium": THEME.accent_amber,
    "medium": THEME.accent_amber,
    "warning": THEME.accent_amber,
    "Low": THEME.accent_lime,
    "low": THEME.accent_lime,
    "Informational": THEME.status_normal,
    "informational": THEME.status_normal,
    "normal": THEME.status_normal,
}

# Crisp inline tactical SVG icons (no external icon font dependency)
ICONS: dict[str, str] = {
    "drone": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#C5F36A" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="5" cy="5" r="2.5"/><circle cx="19" cy="5" r="2.5"/>'
        '<circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/>'
        '<path d="M7 7l3.5 3.5M17 7l-3.5 3.5M7 17l3.5-3.5M17 17l-3.5-3.5"/>'
        '<rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
        "</svg>"
    ),
    "radar": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#C5F36A" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>'
        '<line x1="12" y1="12" x2="18.5" y2="5.5"/>'
        "</svg>"
    ),
    "alert": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#FF625C" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>'
        "</svg>"
    ),
    "frame": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#C5F36A" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 7V5a2 2 0 012-2h2M17 3h2a2 2 0 012 2v2M21 17v2a2 2 0 01-2 2h-2M7 21H5a2 2 0 01-2-2v-2"/>'
        '<circle cx="12" cy="12" r="3"/>'
        "</svg>"
    ),
    "ai": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#C5F36A" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/>'
        '<line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/>'
        '<line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/>'
        "</svg>"
    ),
    "health": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#91D6A2" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>'
        "</svg>"
    ),
}


def apply_soc_theme() -> None:
    """Inject Industrial Graphite + Tactical Olive + Signal Lime CSS."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {THEME.text_primary};
        }}
        h1, h2, h3, .sg-display {{
            font-family: 'Space Grotesk', 'Inter', sans-serif;
        }}
        code, pre, .sg-mono {{
            font-family: 'JetBrains Mono', Consolas, monospace;
        }}
        .stApp {{
            background-color: {THEME.bg_primary};
            background-image:
                linear-gradient(to right, rgba(197, 243, 106, 0.028) 1px, transparent 1px),
                linear-gradient(to bottom, rgba(197, 243, 106, 0.028) 1px, transparent 1px);
            background-size: 36px 36px;
            color: {THEME.text_primary};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {THEME.bg_secondary};
            border-right: 1px solid {THEME.border_tactical};
        }}
        .block-container {{
            padding-top: 1.2rem;
            padding-bottom: 2.2rem;
            max-width: 1420px;
        }}
        /* Command Sidebar Identity */
        .sg-brand {{
            padding: 0.45rem 0.65rem 0.75rem 0.65rem;
            background: {THEME.bg_elevated};
            border: 1px solid {THEME.border_tactical};
            border-left: 3px solid {THEME.accent_lime};
            border-radius: 4px;
            margin-bottom: 0.75rem;
        }}
        .sg-brand-row {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.12rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            color: {THEME.text_primary};
        }}
        .sg-brand-sub {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.65rem;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {THEME.accent_lime};
            margin-top: 3px;
        }}
        .sg-about-box {{
            background: {THEME.bg_elevated};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.7rem 0.8rem;
            margin-top: 0.85rem;
            font-size: 0.75rem;
            line-height: 1.48;
            color: {THEME.text_muted};
        }}
        .sg-about-box strong {{
            color: {THEME.text_primary};
        }}
        .sg-about-box a {{
            color: {THEME.accent_lime};
            text-decoration: none;
            font-weight: 600;
        }}
        .sg-about-box a:hover {{
            text-decoration: underline;
        }}
        /* Command Header */
        .sg-header {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-top: 2px solid {THEME.accent_lime};
            border-radius: 4px;
            padding: 0.85rem 1.15rem;
            margin-bottom: 0.95rem;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
        }}
        .sg-header-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.5rem;
        }}
        .sg-header-title {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
        }}
        .sg-header h1 {{
            margin: 0;
            font-size: 1.32rem;
            font-weight: 700;
            letter-spacing: 0.01em;
            color: {THEME.text_primary};
        }}
        .sg-header p {{
            margin: 0.28rem 0 0 0;
            color: {THEME.text_muted};
            font-size: 0.84rem;
        }}
        /* Tactical KPI & HUD Panels */
        .sg-kpi {{
            background: {THEME.bg_elevated};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.82rem 0.95rem;
            height: 100%;
            transition: border-color 0.15s ease, transform 0.15s ease;
        }}
        .sg-kpi:hover {{
            border-color: {THEME.accent_lime};
        }}
        .sg-kpi-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: {THEME.text_muted};
            margin-bottom: 0.3rem;
        }}
        .sg-kpi-value {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: clamp(1.1rem, 1.5vw, 1.55rem);
            font-weight: 700;
            color: {THEME.text_primary};
            line-height: 1.18;
            font-variant-numeric: tabular-nums;
            word-break: break-word;
        }}
        .sg-kpi-sub {{
            font-size: 0.75rem;
            color: {THEME.text_muted};
            margin-top: 0.25rem;
        }}
        .sg-hero-panel {{
            background: {THEME.bg_elevated};
            border: 1px solid {THEME.border_tactical};
            border-left: 4px solid {THEME.accent_lime};
            border-radius: 4px;
            padding: 0.95rem 1.15rem;
            height: 100%;
        }}
        .sg-banner {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.8rem 1.1rem;
            margin-bottom: 0.9rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.75rem;
        }}
        .sg-card {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.85rem 1.05rem;
            margin-bottom: 0.65rem;
            transition: border-color 0.15s ease;
        }}
        .sg-card:hover {{
            border-color: rgba(197, 243, 106, 0.45);
        }}
        .sg-section-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.94rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            text-transform: uppercase;
            color: {THEME.text_primary};
            margin: 0.25rem 0 0.6rem 0;
            padding-bottom: 0.32rem;
            border-bottom: 1px solid {THEME.border_tactical};
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
        }}
        .sg-section-cap {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            font-weight: 400;
            text-transform: none;
            color: {THEME.text_muted};
        }}
        .sg-pill {{
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            padding: 0.14rem 0.52rem;
            border-radius: 3px;
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }}
        .sg-sim-tag {{
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            background: rgba(197, 243, 106, 0.12);
            color: {THEME.accent_lime};
            border: 1px solid rgba(197, 243, 106, 0.35);
            border-radius: 3px;
            padding: 0.15rem 0.52rem;
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.05em;
        }}
        .sg-zone-row {{
            background: {THEME.bg_elevated};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.5rem 0.7rem;
            margin-bottom: 0.42rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.8rem;
        }}
        /* Controls & Data Tables */
        div.stButton > button {{
            background-color: {THEME.bg_elevated};
            color: {THEME.text_primary};
            border-radius: 4px;
            border: 1px solid {THEME.border_tactical};
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            font-weight: 500;
            transition: border-color 0.15s ease, color 0.15s ease;
        }}
        div.stButton > button:hover {{
            border-color: {THEME.accent_lime};
            color: {THEME.accent_lime};
        }}
        div.stButton > button[kind="primary"] {{
            background-color: {THEME.accent_lime};
            color: #171B17;
            border-color: {THEME.accent_lime};
            font-weight: 700;
        }}
        div.stButton > button[kind="primary"]:hover {{
            background-color: #D4F78B;
            color: #171B17;
        }}
        button[data-baseweb="tab"] {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.86rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            overflow: hidden;
        }}
        div[data-testid="stExpander"] {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
        }}
        div[data-testid="stChatMessage"] {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.65rem 0.85rem;
        }}
        @media (max-width: 900px) {{
            .block-container {{
                padding-left: 0.8rem;
                padding-right: 0.8rem;
            }}
            .sg-header h1 {{
                font-size: 1.15rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    simulated_badge: bool = True,
    icon_name: str = "radar",
) -> None:
    """Render an industrial command header with custom tactical SVG icon."""
    badge = '<span class="sg-sim-tag">SIMULATED OBSERVATIONS</span>' if simulated_badge else ""
    svg = ICONS.get(icon_name, ICONS["radar"])
    header_html = (
        '<div class="sg-header">'
        '<div class="sg-header-top">'
        f'<div class="sg-header-title">{svg}<h1>{html.escape(title)}</h1></div>'
        f"{badge}"
        "</div>"
        f"<p>{html.escape(subtitle)}</p>"
        "</div>"
    )
    st.markdown(header_html, unsafe_allow_html=True)


def render_section_title(title: str, caption: str = "") -> None:
    """Render a tactical uppercase section title with bottom hairline."""
    cap_html = f'<span class="sg-section-cap">{html.escape(caption)}</span>' if caption else ""
    st.markdown(
        f'<div class="sg-section-title"><span>{html.escape(title)}</span>{cap_html}</div>',
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str | int,
    subtext: str = "",
    accent_color: str | None = None,
) -> None:
    """Render an industrial HUD metric readout card."""
    border_style = f"border-left: 3px solid {accent_color};" if accent_color else ""
    st.markdown(
        f'<div class="sg-kpi" style="{border_style}">'
        f'<div class="sg-kpi-label">{html.escape(str(label))}</div>'
        f'<div class="sg-kpi-value">{html.escape(str(value))}</div>'
        f'<div class="sg-kpi-sub">{html.escape(str(subtext))}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    """Return an industrial tag pill colored by severity."""
    color = SEVERITY_COLORS.get(severity, THEME.text_muted)
    return (
        f'<span class="sg-pill" style="background:{color}1A; color:{color}; '
        f'border:1px solid {color}66;">{html.escape(severity.upper())}</span>'
    )


def status_pill_html(status: str) -> str:
    """Return a tactical status tag for workflow or diagnostics."""
    low = status.strip().lower()
    if low in {"resolved", "pass", "connected", "active"}:
        color = THEME.status_normal
    elif low in {"acknowledged", "info"}:
        color = THEME.accent_lime
    else:
        color = THEME.accent_amber
    return (
        f'<span class="sg-pill" style="background:{color}1A; color:{color}; '
        f'border:1px solid {color}55;">{html.escape(status.upper())}</span>'
    )


def style_plotly_figure(fig):
    """Apply consistent Industrial Graphite + Tactical Olive Plotly styling."""
    has_title = bool(getattr(fig.layout.title, "text", None))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=THEME.bg_secondary,
        font=dict(family="Inter, sans-serif", color=THEME.text_primary, size=12),
        colorway=[THEME.accent_lime, THEME.status_normal, THEME.accent_amber, THEME.status_critical, THEME.text_muted],
        title_text=fig.layout.title.text if has_title else "",
        title_font=dict(family="Space Grotesk, sans-serif", size=14, color=THEME.text_primary),
        margin=dict(l=16, r=16, t=40 if has_title else 16, b=16),
        legend=dict(
            bgcolor=THEME.bg_elevated,
            bordercolor=THEME.border_tactical,
            borderwidth=1,
            font=dict(color=THEME.text_primary, size=11),
        ),
        xaxis=dict(gridcolor=THEME.border_tactical, zerolinecolor=THEME.border_tactical),
        yaxis=dict(gridcolor=THEME.border_tactical, zerolinecolor=THEME.border_tactical),
    )
    return fig
