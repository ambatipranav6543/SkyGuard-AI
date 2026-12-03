"""SKYGUARD 2.0 Light Aerospace SaaS + Modern Mission Control design system."""

from __future__ import annotations

import html
import streamlit as st

from config import THEME

SEVERITY_COLORS: dict[str, str] = {
    "Critical": THEME.status_critical,
    "critical": THEME.status_critical,
    "High": THEME.accent_orange,
    "high": THEME.accent_orange,
    "Medium": THEME.status_warning,
    "medium": THEME.status_warning,
    "warning": THEME.status_warning,
    "Low": THEME.accent_steel,
    "low": THEME.accent_steel,
    "Informational": THEME.status_normal,
    "informational": THEME.status_normal,
    "normal": THEME.status_normal,
}

# Crisp aerospace vector iconography
ICONS: dict[str, str] = {
    "drone": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#F07836" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="5" cy="5" r="2.5"/><circle cx="19" cy="5" r="2.5"/>'
        '<circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/>'
        '<path d="M7 7l3.5 3.5M17 7l-3.5 3.5M7 17l3.5-3.5M17 17l-3.5-3.5"/>'
        '<rect x="9.5" y="9.5" width="5" height="5" rx="1"/>'
        "</svg>"
    ),
    "radar": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#202522" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>'
        '<line x1="12" y1="12" x2="18.5" y2="5.5"/>'
        "</svg>"
    ),
    "alert": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#C8372D" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z"/>'
        '<line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>'
        "</svg>"
    ),
    "frame": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#557D99" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 7V5a2 2 0 012-2h2M17 3h2a2 2 0 012 2v2M21 17v2a2 2 0 01-2 2h-2M7 21H5a2 2 0 01-2-2v-2"/>'
        '<circle cx="12" cy="12" r="3"/>'
        "</svg>"
    ),
    "ai": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#F07836" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/>'
        '<line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/>'
        '<line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/>'
        "</svg>"
    ),
    "health": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#2D7A56" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>'
        "</svg>"
    ),
    "events": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#557D99" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/>'
        '<circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>'
        "</svg>"
    ),
    "analytics": (
        '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#557D99" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/>'
        '<line x1="6" y1="20" x2="6" y2="14"/>'
        "</svg>"
    ),
    "bell": (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#202522" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9"/>'
        '<path d="M13.73 21a2 2 0 01-3.46 0"/>'
        "</svg>"
    ),
    "user": (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#557D99" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/>'
        "</svg>"
    ),
}


def apply_soc_theme() -> None:
    """Inject the SKYGUARD 2.0 Light Aerospace SaaS & Mission Control stylesheet."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: {THEME.text_primary};
        }}
        h1, h2, h3, .sg-display {{
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
            color: {THEME.text_primary};
        }}
        code, pre, .sg-mono {{
            font-family: 'JetBrains Mono', Consolas, monospace;
        }}
        .stApp {{
            background-color: {THEME.bg_primary};
            color: {THEME.text_primary};
        }}
        header[data-testid="stHeader"] {{
            background: transparent;
            border-bottom: none;
        }}
        section[data-testid="stSidebar"] {{
            background-color: {THEME.bg_secondary};
            border-right: 1px solid {THEME.border_tactical};
        }}
        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.05rem;
        }}
        .block-container,
        section[data-testid="stMain"] .block-container {{
            padding-top: 4.15rem !important;
            padding-bottom: 2rem;
            max-width: 1460px;
        }}
        .sg-brand {{
            background: {THEME.bg_primary};
            border: 1px solid {THEME.border_tactical};
            border-left: 3px solid {THEME.accent_orange};
            border-radius: 4px;
            padding: 0.78rem 0.9rem;
            margin-bottom: 0.85rem;
        }}
        .sg-brand-row {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-weight: 700;
            font-size: 1.04rem;
            letter-spacing: 0.08em;
            color: {THEME.text_primary};
        }}
        .sg-brand-sub {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.64rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: {THEME.text_muted};
            margin-top: 0.28rem;
        }}
        /* Light Mission Control Top Bar */
        .sg-topbar {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.55rem 0.95rem;
            margin-bottom: 0.75rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.65rem;
        }}
        .sg-topbar-group {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.85rem;
        }}
        .sg-top-item {{
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            font-size: 0.76rem;
            color: {THEME.text_primary};
        }}
        .sg-top-kicker {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.66rem;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: {THEME.text_muted};
        }}
        .sg-dot {{
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
        }}
        /* Page Header Strip */
        .sg-header {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.9rem 1.15rem;
            margin-bottom: 0.85rem;
        }}
        .sg-header-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            flex-wrap: wrap;
        }}
        .sg-header-title {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
        }}
        .sg-header h1 {{
            margin: 0;
            font-size: 1.38rem;
            font-weight: 700;
            color: {THEME.text_primary};
            letter-spacing: -0.015em;
        }}
        .sg-header p {{
            margin: 0.3rem 0 0 0;
            font-size: 0.86rem;
            color: {THEME.text_muted};
        }}
        .sg-sim-tag {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 0.22rem 0.55rem;
            border-radius: 3px;
            background: #FEF3EC;
            color: #B8521B;
            border: 1px solid #F3C4A7;
        }}
        .sg-section-title {{
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {THEME.text_primary};
            border-bottom: 1px solid {THEME.border_tactical};
            padding-bottom: 0.35rem;
            margin: 0.65rem 0 0.6rem 0;
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 0.5rem;
        }}
        .sg-section-cap {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.69rem;
            font-weight: 500;
            color: {THEME.text_muted};
            text-transform: none;
            letter-spacing: 0;
        }}
        .sg-kpi {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.75rem 0.9rem;
            min-height: 92px;
        }}
        .sg-kpi-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: {THEME.text_muted};
        }}
        .sg-kpi-value {{
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: clamp(1.02rem, 1.3vw, 1.24rem);
            font-weight: 700;
            color: {THEME.text_primary};
            margin-top: 0.24rem;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
            overflow-wrap: normal;
        }}
        .sg-kpi-sub {{
            font-size: 0.74rem;
            color: {THEME.text_muted};
            margin-top: 0.24rem;
        }}
        .sg-hero-panel {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.9rem 1.05rem;
        }}
        .sg-banner {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.85rem 1.05rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.85rem;
            flex-wrap: wrap;
        }}
        .sg-card {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
        }}
        .sg-zone-row {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.5rem 0.75rem;
            margin-bottom: 0.38rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.82rem;
            color: {THEME.text_primary};
        }}
        .sg-pill {{
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.66rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            padding: 0.14rem 0.45rem;
            border-radius: 3px;
            white-space: nowrap;
        }}
        .sg-about-box {{
            background: {THEME.bg_primary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.72rem 0.82rem;
            margin-top: 0.85rem;
            font-size: 0.75rem;
            color: {THEME.text_muted};
            line-height: 1.5;
        }}
        .sg-about-box a {{
            color: {THEME.accent_steel};
            text-decoration: none;
            font-weight: 600;
        }}
        .sg-about-box a:hover {{
            text-decoration: underline;
            color: {THEME.accent_orange};
        }}
        /* Sidebar Radio Styling */
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {{
            background: transparent;
            border: 1px solid transparent;
            border-left: 3px solid transparent;
            border-radius: 3px;
            padding: 0.34rem 0.55rem;
            margin-bottom: 0.16rem;
            transition: background-color 0.12s ease, border-color 0.12s ease;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
            background: {THEME.bg_primary};
            border-color: {THEME.border_tactical};
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background: #FEF3EC;
            border-color: #F3C4A7;
            border-left: 3px solid {THEME.accent_orange};
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] p {{
            color: {THEME.text_primary} !important;
            font-size: 0.86rem !important;
            font-weight: 500 !important;
        }}
        /* Buttons & Tabs on Light Aerospace Surface */
        .stButton > button {{
            border-radius: 4px;
            border: 1px solid {THEME.border_tactical};
            background: {THEME.bg_secondary};
            color: {THEME.text_primary};
            font-weight: 500;
            font-size: 0.82rem;
        }}
        .stButton > button:hover {{
            border-color: {THEME.accent_steel};
            color: {THEME.text_primary};
            background: {THEME.bg_primary};
        }}
        .stButton > button[kind="primary"] {{
            background: {THEME.accent_orange};
            color: #FFFFFF;
            border-color: {THEME.accent_orange};
            font-weight: 600;
        }}
        .stButton > button[kind="primary"]:hover {{
            background: #D96525;
            border-color: #D96525;
            color: #FFFFFF;
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 1.25rem;
            border-bottom: 1px solid {THEME.border_tactical};
        }}
        .stTabs [data-baseweb="tab"] {{
            color: {THEME.text_muted};
            font-family: 'Plus Jakarta Sans', sans-serif;
            font-size: 0.85rem;
            font-weight: 600;
            padding-bottom: 0.45rem;
        }}
        .stTabs [aria-selected="true"] {{
            color: {THEME.accent_orange} !important;
        }}
        .stTabs [data-baseweb="tab-highlight"] {{
            background-color: {THEME.accent_orange} !important;
        }}
        div[data-testid="stDataFrame"] {{
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            background: {THEME.bg_secondary};
        }}
        div[data-testid="stChatMessage"] {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
            padding: 0.65rem 0.9rem;
        }}
        div[data-testid="stExpander"] {{
            background: {THEME.bg_secondary};
            border: 1px solid {THEME.border_tactical};
            border-radius: 4px;
        }}
        @media (max-width: 900px) {{
            .block-container {{
                padding-left: 0.75rem;
                padding-right: 0.75rem;
            }}
            .sg-header h1 {{
                font-size: 1.15rem;
            }}
            .sg-topbar {{
                padding: 0.5rem 0.7rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_top_mission_bar(
    *,
    posture_label: str,
    posture_color: str,
    drone_id: str,
    flight_mode: str,
    session_label: str,
    open_alerts: int,
    critical_alerts: int,
) -> None:
    """Render the SKYGUARD 2.0 top mission control status bar."""
    alert_color = THEME.status_critical if critical_alerts else (THEME.status_warning if open_alerts else THEME.status_normal)
    alert_text = f"{critical_alerts} Critical · {open_alerts} Open" if open_alerts else "0 Open Incidents"
    html_bar = (
        '<div class="sg-topbar">'
        '<div class="sg-topbar-group">'
        '<span class="sg-top-item">'
        f'<span class="sg-dot" style="background:{posture_color};"></span>'
        '<span class="sg-top-kicker">POSTURE</span>'
        f'<strong style="color:{posture_color};">{html.escape(posture_label)}</strong>'
        "</span>"
        f'<span style="color:{THEME.border_tactical};">|</span>'
        '<span class="sg-top-item">'
        f'<span class="sg-dot" style="background:{THEME.status_normal};"></span>'
        '<span class="sg-top-kicker">DRONE LINK</span>'
        f'<span class="sg-mono">{html.escape(drone_id)} · {html.escape(flight_mode)}</span>'
        "</span>"
        f'<span style="color:{THEME.border_tactical};">|</span>'
        '<span class="sg-top-item">'
        '<span class="sg-top-kicker">SESSION</span>'
        f'<span class="sg-mono">{html.escape(session_label)}</span>'
        "</span>"
        "</div>"
        '<div class="sg-topbar-group">'
        '<span class="sg-top-item">'
        f'{ICONS["bell"]}'
        f'<span class="sg-pill" style="background:{alert_color}12; color:{alert_color}; border:1px solid {alert_color}45;">{html.escape(alert_text)}</span>'
        "</span>"
        '<span class="sg-top-item">'
        f'{ICONS["user"]}'
        '<span class="sg-mono" style="font-size:0.72rem; color:#202522;">Ambati Pranav</span>'
        "</span>"
        "</div>"
        "</div>"
    )
    st.markdown(html_bar, unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str,
    simulated_badge: bool = True,
    icon_name: str = "radar",
) -> None:
    """Render an aerospace editorial page header with SVG icon."""
    badge = '<span class="sg-sim-tag">Simulated Telemetry &amp; Vision Feed</span>' if simulated_badge else ""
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
    """Render an aerospace uppercase section divider."""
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
    """Render an architectural white KPI readout tile."""
    border_style = f"border-top: 2px solid {accent_color};" if accent_color else ""
    st.markdown(
        f'<div class="sg-kpi" style="{border_style}">'
        f'<div class="sg-kpi-label">{html.escape(str(label))}</div>'
        f'<div class="sg-kpi-value">{html.escape(str(value))}</div>'
        f'<div class="sg-kpi-sub">{html.escape(str(subtext))}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    """Return a restrained, light-mode aerospace severity tag."""
    color = SEVERITY_COLORS.get(severity, THEME.text_muted)
    return (
        f'<span class="sg-pill" style="background:{color}12; color:{color}; '
        f'border:1px solid {color}4D;">{html.escape(severity.upper())}</span>'
    )


def status_pill_html(status: str) -> str:
    """Return a restrained workflow or health status tag."""
    low = status.strip().lower()
    if low in {"resolved", "pass", "connected", "active", "nominal"}:
        color = THEME.status_normal
    elif low in {"acknowledged", "info"}:
        color = THEME.accent_steel
    else:
        color = THEME.status_warning
    return (
        f'<span class="sg-pill" style="background:{color}12; color:{color}; '
        f'border:1px solid {color}4D;">{html.escape(status.upper())}</span>'
    )


def style_plotly_figure(fig):
    """Apply consistent Light Aerospace Mission Control Plotly styling."""
    has_title = bool(getattr(fig.layout.title, "text", None))
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor=THEME.bg_secondary,
        plot_bgcolor=THEME.bg_secondary,
        font=dict(family="Inter, sans-serif", color=THEME.text_primary, size=12),
        colorway=[
            THEME.accent_orange,
            THEME.accent_steel,
            THEME.status_normal,
            THEME.status_warning,
            THEME.status_critical,
            THEME.text_muted,
        ],
        title_text=fig.layout.title.text if has_title else "",
        title_font=dict(family="Plus Jakarta Sans, sans-serif", size=14, color=THEME.text_primary),
        margin=dict(l=18, r=18, t=42 if has_title else 18, b=18),
        legend=dict(
            bgcolor=THEME.bg_primary,
            bordercolor=THEME.border_tactical,
            borderwidth=1,
            font=dict(color=THEME.text_primary, size=11),
        ),
        hoverlabel=dict(
            bgcolor=THEME.bg_secondary,
            bordercolor=THEME.border_tactical,
            font=dict(color=THEME.text_primary, family="Inter, sans-serif", size=12),
        ),
        xaxis=dict(gridcolor=THEME.border_tactical, zerolinecolor=THEME.border_tactical, color=THEME.text_muted),
        yaxis=dict(gridcolor=THEME.border_tactical, zerolinecolor=THEME.border_tactical, color=THEME.text_muted),
    )
    return fig
