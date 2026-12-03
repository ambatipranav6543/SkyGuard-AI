"""Page 7: Security & Patrol Analytics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from config import THEME
from database.repository import SkyGuardRepository
from ui.styles import render_kpi_card, render_page_header, render_section_title, style_plotly_figure


def render(repo: SkyGuardRepository) -> None:
    """Render light-aerospace Plotly analytics for detections, heatmaps, and multi-location tracking."""
    render_page_header(
        "Analytics",
        "Operational analytics across patrol hours, zone threat heatmaps, people vs. vehicle classifications, and vehicle correlation.",
        icon_name="analytics",
    )

    frames = repo.list_frames(limit=1000)
    detections = repo.list_detections(limit=1000)
    alerts = repo.list_alerts(limit=500)

    if not frames:
        st.info("No patrol records available for analytics yet. Load simulated patrol data first.")
        return

    df_frames = pd.DataFrame(frames)
    df_frames["dt"] = pd.to_datetime(df_frames["timestamp"])
    df_frames["hour"] = df_frames["dt"].dt.hour

    all_locations = sorted(df_frames["location"].unique().tolist())
    min_hour, max_hour = int(df_frames["hour"].min()), int(df_frames["hour"].max())

    flt1, flt2 = st.columns([1.4, 2.0])
    with flt1:
        hour_range = st.slider("Patrol Hour Filter (24h)", min_value=0, max_value=23, value=(min_hour, max_hour))
    with flt2:
        selected_locs = st.multiselect("Filter Locations", all_locations, default=all_locations)

    filtered_frames = df_frames[
        (df_frames["hour"] >= hour_range[0])
        & (df_frames["hour"] <= hour_range[1])
        & (df_frames["location"].isin(selected_locs))
    ]
    valid_fids = set(filtered_frames["frame_id"])

    filtered_dets = [d for d in detections if d["frame_id"] in valid_fids]
    filtered_alerts = [
        a
        for a in alerts
        if a["location"] in selected_locs
        and hour_range[0] <= int(a["timestamp"][11:13]) <= hour_range[1]
    ]

    person_cnt = sum(1 for d in filtered_dets if d["object_type"] == "person")
    vehicle_cnt = sum(1 for d in filtered_dets if d["object_type"] in {"car", "truck", "delivery_van", "vehicle"})
    crit_cnt = sum(1 for a in filtered_alerts if a["severity"].lower() == "critical")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Filtered Frames", len(filtered_frames), "Within selected window", THEME.accent_steel)
    with k2:
        render_kpi_card("Total Detections", len(filtered_dets), f"People: {person_cnt} · Vehicles: {vehicle_cnt}", THEME.accent_orange)
    with k3:
        render_kpi_card("Filtered Alerts", len(filtered_alerts), f"Critical: {crit_cnt}", THEME.status_critical if crit_cnt else THEME.status_warning)
    with k4:
        repeated = repo.search_repeated_vehicle_observations(min_sightings=2)
        render_kpi_card("Repeated Vehicles (ID)", len(repeated), "Confirmed plate/fleet IDs", THEME.status_normal)

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    if filtered_frames.empty:
        st.warning("No frames match the selected hour range and locations.")
        return

    render_section_title(
        "Zone-Based Threat Heatmap",
        "Weighted alert and object detection intensity across zones and patrol hours",
    )
    hours_axis = sorted(filtered_frames["hour"].unique().tolist())
    locs_axis = sorted(selected_locs)
    det_frame_map: dict[str, int] = {}
    for det in filtered_dets:
        det_frame_map[det["frame_id"]] = det_frame_map.get(det["frame_id"], 0) + 1

    heat_matrix: list[list[int]] = []
    for loc in locs_axis:
        row_vals: list[int] = []
        for hr in hours_axis:
            alert_hits = sum(
                2 for a in filtered_alerts if a["location"] == loc and int(a["timestamp"][11:13]) == hr
            )
            frame_hits = sum(
                det_frame_map.get(fid, 0)
                for fid in filtered_frames[(filtered_frames["location"] == loc) & (filtered_frames["hour"] == hr)]["frame_id"]
            )
            row_vals.append(alert_hits + frame_hits)
        heat_matrix.append(row_vals)

    fig_heat = px.imshow(
        heat_matrix,
        x=[f"{h:02d}:00" for h in hours_axis],
        y=locs_axis,
        color_continuous_scale=[THEME.bg_primary, "#DCE6ED", "#F5B88E", THEME.accent_orange, THEME.status_critical],
        aspect="auto",
        text_auto=True,
        labels={"x": "Patrol Hour", "y": "Property Zone", "color": "Intensity"},
    )
    fig_heat.update_layout(height=280)
    st.plotly_chart(style_plotly_figure(fig_heat), width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        hourly = filtered_frames.groupby("hour").size().reset_index(name="frames")
        fig_trend = px.area(
            hourly,
            x="hour",
            y="frames",
            markers=True,
            title="Patrol Activity Trend by Hour",
        )
        fig_trend.update_traces(line_color=THEME.accent_steel, fillcolor="rgba(85, 125, 153, 0.14)")
        fig_trend.update_layout(height=300, xaxis_title="Hour of Day", yaxis_title="Frames Processed")
        st.plotly_chart(style_plotly_figure(fig_trend), width="stretch")

    with col2:
        if filtered_dets:
            df_det = pd.DataFrame(filtered_dets)
            obj_counts = df_det.groupby("object_type").size().reset_index(name="count")
            fig_obj = px.bar(
                obj_counts,
                x="object_type",
                y="count",
                color="object_type",
                color_discrete_sequence=[THEME.accent_orange, THEME.accent_steel, THEME.status_normal, THEME.status_warning, THEME.status_critical],
                title="Detection Class Distribution",
            )
            fig_obj.update_layout(height=300, showlegend=False, xaxis_title="Object Class", yaxis_title="Detections")
            st.plotly_chart(style_plotly_figure(fig_obj), width="stretch")
        else:
            st.info("No object detections in the selected filter range.")

    sev_palette = {
        "Critical": THEME.status_critical,
        "High": THEME.accent_orange,
        "Medium": THEME.status_warning,
        "Low": THEME.accent_steel,
        "Informational": THEME.status_normal,
    }

    col3, col4 = st.columns(2)
    with col3:
        sev_order = ["Critical", "High", "Medium", "Low", "Informational"]
        sev_counts = {s: 0 for s in sev_order}
        for a in filtered_alerts:
            if a["severity"] in sev_counts:
                sev_counts[a["severity"]] += 1
        df_sev = pd.DataFrame({"severity": list(sev_counts.keys()), "count": list(sev_counts.values())})
        fig_sev = px.bar(
            df_sev,
            x="severity",
            y="count",
            color="severity",
            color_discrete_map=sev_palette,
            title="Incident Severity Breakdown",
        )
        fig_sev.update_layout(height=300, showlegend=False, xaxis_title="Severity", yaxis_title="Incidents")
        st.plotly_chart(style_plotly_figure(fig_sev), width="stretch")

    with col4:
        loc_counts = filtered_frames.groupby("location").size().reset_index(name="frames")
        alert_map: dict[str, int] = {}
        for a in filtered_alerts:
            alert_map[a["location"]] = alert_map.get(a["location"], 0) + 1
        loc_counts["alerts"] = loc_counts["location"].map(lambda loc: alert_map.get(loc, 0))
        loc_counts = loc_counts.sort_values("frames", ascending=True)
        fig_loc = px.bar(
            loc_counts,
            x="frames",
            y="location",
            color="alerts",
            orientation="h",
            color_continuous_scale=[THEME.accent_steel, THEME.accent_orange, THEME.status_critical],
            title="Location Coverage & Incident Concentration",
        )
        fig_loc.update_layout(height=300, xaxis_title="Frames Processed", yaxis_title="Property Zone")
        st.plotly_chart(style_plotly_figure(fig_loc), width="stretch")

    col5, col6 = st.columns(2)
    with col5:
        df_pv = pd.DataFrame({"Category": ["People", "Vehicles"], "Count": [person_cnt, vehicle_cnt]})
        fig_pv = px.pie(
            df_pv,
            names="Category",
            values="Count",
            hole=0.45,
            color="Category",
            color_discrete_map={"People": THEME.accent_steel, "Vehicles": THEME.accent_orange},
            title="People vs. Vehicle Comparison",
        )
        fig_pv.update_layout(height=285)
        st.plotly_chart(style_plotly_figure(fig_pv), width="stretch")

    with col6:
        if filtered_alerts:
            df_al = pd.DataFrame(filtered_alerts)
            df_al["hour"] = df_al["timestamp"].str.slice(11, 13).astype(int)
            crit_hourly = df_al.groupby(["hour", "severity"]).size().reset_index(name="alerts")
            fig_ct = px.bar(
                crit_hourly,
                x="hour",
                y="alerts",
                color="severity",
                color_discrete_map=sev_palette,
                title="Incident Trends by Patrol Hour",
            )
            fig_ct.update_layout(height=285, xaxis_title="Hour of Day", yaxis_title="Incidents Triggered")
            st.plotly_chart(style_plotly_figure(fig_ct), width="stretch")
        else:
            st.info("No alerts in the selected hour/location filter.")

    render_section_title("Vehicle Correlation Ledger", "Strict plate / fleet ID verification across sightings & zones")
    tab_rep, tab_multi = st.tabs(["Confirmed Repeated Vehicles", "Multi-Location Vehicles"])
    with tab_rep:
        if not repeated:
            st.caption("No repeated vehicle identifiers logged.")
        else:
            st.dataframe(pd.DataFrame(repeated), width="stretch", hide_index=True)
    with tab_multi:
        multi_loc = repo.search_multi_location_vehicles(min_locations=2)
        if not multi_loc:
            st.caption("No verified vehicles observed across multiple distinct locations.")
        else:
            st.dataframe(pd.DataFrame(multi_loc), width="stretch", hide_index=True)
