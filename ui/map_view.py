"""Shared aerospace tactical map builder for Command Center & Live Drone Operations."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from config import SECURITY_CONFIG, THEME
from simulator.drone_simulator import ZONE_MAP
from ui.styles import style_plotly_figure


def build_property_tactical_map(
    telemetry_rows: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    *,
    height: int = 430,
) -> go.Figure:
    """Build a Light Aerospace property map with zones, trajectory, active drone, and incidents."""
    fig = go.Figure()

    # Aggregate alert severity counts per zone
    zone_crit: dict[str, int] = {}
    zone_total: dict[str, int] = {}
    for alr in alerts:
        loc = alr["location"]
        zone_total[loc] = zone_total.get(loc, 0) + 1
        if str(alr["severity"]).lower() == "critical":
            zone_crit[loc] = zone_crit.get(loc, 0) + 1

    # 1. Draw commercial property zone perimeters from ZONE_MAP
    box_half_lon = 0.00019
    box_half_lat = 0.00012
    for zname, zc in ZONE_MAP.items():
        is_restricted = zname in SECURITY_CONFIG.restricted_zones
        has_crit = zone_crit.get(zname, 0) > 0
        if has_crit:
            line_col = "rgba(200, 55, 45, 0.78)"
            fill_col = "rgba(200, 55, 45, 0.07)"
            label_col = THEME.status_critical
        elif is_restricted:
            line_col = "rgba(201, 122, 43, 0.72)"
            fill_col = "rgba(201, 122, 43, 0.06)"
            label_col = THEME.status_warning
        else:
            line_col = "rgba(85, 125, 153, 0.45)"
            fill_col = "rgba(236, 239, 232, 0.55)"
            label_col = THEME.text_muted

        fig.add_shape(
            type="rect",
            x0=zc.longitude - box_half_lon,
            y0=zc.latitude - box_half_lat,
            x1=zc.longitude + box_half_lon,
            y1=zc.latitude + box_half_lat,
            line=dict(color=line_col, width=1.4, dash="dash" if is_restricted else "solid"),
            fillcolor=fill_col,
            layer="below",
        )
        suffix = f" ({zone_total[zname]} ALR)" if zone_total.get(zname, 0) else ""
        fig.add_annotation(
            x=zc.longitude,
            y=zc.latitude - box_half_lat - 0.000035,
            text=f"{zname}{suffix}",
            showarrow=False,
            font=dict(size=9.5, color=label_col, family="JetBrains Mono, monospace"),
        )

    if telemetry_rows:
        lons = [float(t["longitude"]) for t in telemetry_rows]
        lats = [float(t["latitude"]) for t in telemetry_rows]
        fids = [str(t["frame_id"]) for t in telemetry_rows]
        locs = [str(t["location"]) for t in telemetry_rows]
        alts = [float(t["altitude_m"]) for t in telemetry_rows]
        bats = [float(t["battery_pct"]) for t in telemetry_rows]
        times = [str(t["timestamp"]) for t in telemetry_rows]

        # 2. Flight trajectory polyline
        fig.add_trace(
            go.Scatter(
                x=lons,
                y=lats,
                mode="lines",
                name="Flight Trajectory",
                line=dict(color=THEME.accent_steel, width=1.8, dash="dot"),
                hoverinfo="skip",
            )
        )

        # 3. Waypoint telemetry nodes
        fig.add_trace(
            go.Scatter(
                x=lons,
                y=lats,
                mode="markers",
                name="Telemetry Waypoints",
                marker=dict(
                    size=8,
                    color=THEME.accent_steel,
                    opacity=0.82,
                    line=dict(width=1, color="#FFFFFF"),
                ),
                customdata=list(zip(fids, locs, alts, bats, times)),
                hovertemplate=(
                    "<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                    "Time: %{customdata[4]}<br>"
                    "GPS: %{y:.5f}, %{x:.5f}<br>"
                    "Alt: %{customdata[2]:.1f} m · Bat: %{customdata[3]:.1f}%<extra></extra>"
                ),
            )
        )

        # 4. Incident markers aggregated per zone coordinate
        inc_lons, inc_lats, inc_text, inc_hover = [], [], [], []
        for zname, cnt in zone_total.items():
            zc = ZONE_MAP.get(zname)
            if not zc:
                continue
            crit = zone_crit.get(zname, 0)
            inc_lons.append(zc.longitude + 0.00011)
            inc_lats.append(zc.latitude + 0.00006)
            inc_text.append(f"{cnt}")
            inc_hover.append(f"<b>{zname}</b><br>Incidents: {cnt} ({crit} Critical)")

        if inc_lons:
            fig.add_trace(
                go.Scatter(
                    x=inc_lons,
                    y=inc_lats,
                    mode="markers+text",
                    name="Zone Incidents",
                    text=inc_text,
                    textposition="top center",
                    textfont=dict(size=9, color=THEME.status_critical, family="JetBrains Mono, monospace"),
                    marker=dict(
                        size=11,
                        symbol="triangle-up",
                        color=THEME.status_critical,
                        line=dict(width=1, color="#FFFFFF"),
                    ),
                    hovertext=inc_hover,
                    hoverinfo="text",
                )
            )

        # 5. Active drone latest position marker
        last = telemetry_rows[-1]
        fig.add_trace(
            go.Scatter(
                x=[float(last["longitude"])],
                y=[float(last["latitude"])],
                mode="markers+text",
                name=f"Active Drone ({last['drone_id']})",
                text=[f"DRONE · {last['frame_id']}"],
                textposition="top center",
                textfont=dict(size=10, color=THEME.accent_orange, family="JetBrains Mono, monospace"),
                marker=dict(
                    size=14,
                    symbol="diamond",
                    color=THEME.accent_orange,
                    line=dict(width=2, color="#FFFFFF"),
                ),
                hovertemplate=(
                    f"<b>{last['drone_id']} ({last['flight_mode']})</b><br>"
                    f"Sector: {last['location']} ({last['frame_id']})<br>"
                    f"GPS: {last['latitude']:.6f}, {last['longitude']:.6f}<br>"
                    f"Alt: {last['altitude_m']:.1f}m · Bat: {last['battery_pct']:.1f}%<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        height=height,
        xaxis_title="Longitude (°E)",
        yaxis_title="Latitude (°N)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    return style_plotly_figure(fig)
