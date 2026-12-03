"""Controlled, parameterized SQLite query tools for the SkyGuard AI assistant.

All assistant data retrieval goes through SecurityDataTools. No arbitrary or
LLM-generated SQL is ever executed.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from config import SECURITY_CONFIG, SecurityConfig
from database.repository import SkyGuardRepository

_VEHICLE_TYPES = ("car", "truck", "delivery_van", "vehicle", "van", "suv")


class SecurityDataTools:
    """Read-only, parameterized SQLite query tools for grounded reasoning."""

    def __init__(
        self,
        repository: SkyGuardRepository,
        config: SecurityConfig = SECURITY_CONFIG,
    ) -> None:
        self.repo = repository
        self.config = config

    def get_object_summary(self) -> dict[str, Any]:
        """Return counts and sample evidence for all detected objects."""
        detections = self.repo.list_detections(limit=1000)
        if not detections:
            return {
                "total_detections": 0,
                "counts_by_type": {},
                "records": [],
                "frame_ids": [],
                "locations": [],
                "timestamps": [],
            }

        counts = Counter(d["object_type"] for d in detections)
        frame_ids = list(dict.fromkeys(d["frame_id"] for d in detections))
        locations = list(dict.fromkeys(d["location"] for d in detections))
        timestamps = [d["timestamp"] for d in detections]

        return {
            "total_detections": len(detections),
            "counts_by_type": dict(counts.most_common()),
            "records": detections,
            "frame_ids": frame_ids,
            "locations": locations,
            "timestamps": timestamps,
        }

    def query_detections_by_type(
        self,
        object_type: str,
        color: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve detections and matching frames for an object type (or 'vehicle')."""
        normalized = object_type.strip().lower()
        all_detections = self.repo.list_detections(limit=1000)

        if normalized == "vehicle":
            matched = [d for d in all_detections if d["object_type"].lower() in _VEHICLE_TYPES]
        else:
            matched = [d for d in all_detections if d["object_type"].lower() == normalized]

        if color:
            c_low = color.strip().lower()
            matched = [d for d in matched if (d.get("color") or "").lower() == c_low]

        frame_ids = list(dict.fromkeys(d["frame_id"] for d in matched))
        locations = list(dict.fromkeys(d["location"] for d in matched))
        timestamps = [d["timestamp"] for d in matched]
        frames = [self.repo.get_frame(fid) for fid in frame_ids]
        frames = [f for f in frames if f is not None]

        # Compute exact person count using estimated_count attribute when available
        estimated_total = 0
        for det in matched:
            est = det.get("attributes", {}).get("estimated_count")
            estimated_total += int(est) if isinstance(est, int) else 1

        return {
            "object_type": normalized,
            "color_filter": color,
            "detection_count": len(matched),
            "estimated_total_individuals": estimated_total,
            "records": matched,
            "frames": frames,
            "frame_ids": frame_ids,
            "locations": locations,
            "timestamps": timestamps,
        }

    def query_midnight_alerts(self, include_all_night_hours: bool = False) -> dict[str, Any]:
        """Retrieve alerts occurring around midnight (00:00-03:59) or full night hours."""
        all_alerts = self.repo.list_alerts(limit=500)
        matched: list[dict[str, Any]] = []
        for alert in all_alerts:
            hour = int(alert["timestamp"][11:13])
            is_midnight = 0 <= hour < 4
            is_night = hour >= self.config.night_start_hour or hour < self.config.night_end_hour
            if (is_midnight and not include_all_night_hours) or (is_night and include_all_night_hours):
                matched.append(alert)

        # Fallback: if asking about midnight/night and midnight alerts empty, also surface night alerts
        if not matched and not include_all_night_hours:
            for alert in all_alerts:
                hour = int(alert["timestamp"][11:13])
                if hour >= self.config.night_start_hour or hour < self.config.night_end_hour:
                    matched.append(alert)

        frame_ids: list[str] = []
        for a in matched:
            for fid in a.get("supporting_frame_ids", []):
                if fid not in frame_ids:
                    frame_ids.append(fid)

        return {
            "alert_count": len(matched),
            "records": matched,
            "frame_ids": frame_ids,
            "locations": list(dict.fromkeys(a["location"] for a in matched)),
            "timestamps": [a["timestamp"] for a in matched],
        }

    def query_location_activity(self, location: str) -> dict[str, Any]:
        """Retrieve frames, events, detections, and alerts for a property location."""
        all_frames = self.repo.list_frames(limit=1000)
        loc_low = location.strip().lower()

        matched_frames = [f for f in all_frames if loc_low in f["location"].lower()]
        canonical_location = matched_frames[0]["location"] if matched_frames else location

        events = self.repo.search_events_by_location(canonical_location)
        alerts = self.repo.list_alerts(location=canonical_location, limit=200)
        detections = [
            d
            for d in self.repo.list_detections(limit=1000)
            if d["location"].lower() == canonical_location.lower()
        ]

        return {
            "location": canonical_location,
            "frame_count": len(matched_frames),
            "frames": matched_frames,
            "detections": detections,
            "events": events,
            "alerts": alerts,
            "frame_ids": [f["frame_id"] for f in matched_frames],
            "timestamps": [f["timestamp"] for f in matched_frames],
        }

    def query_alerts(
        self,
        severity: str | None = None,
        alert_id: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve alerts filtered by severity or specific alert_id."""
        if alert_id:
            alert = self.repo.get_alert(alert_id.upper())
            records = [alert] if alert else []
        else:
            records = self.repo.list_alerts(severity=severity, limit=200)

        frame_ids: list[str] = []
        evidence_frames: list[dict[str, Any]] = []
        seen_fids: set[str] = set()
        for alert in records:
            for fid in self.repo.get_supporting_frames_for_alert(alert["alert_id"]):
                if fid not in seen_fids:
                    seen_fids.add(fid)
                    frame_ids.append(fid)
                    frame = self.repo.get_frame(fid)
                    if frame:
                        evidence_frames.append(frame)

        return {
            "severity_filter": severity,
            "alert_id_filter": alert_id,
            "alert_count": len(records),
            "records": records,
            "frame_ids": frame_ids,
            "evidence_frames": evidence_frames,
            "locations": list(dict.fromkeys(a["location"] for a in records)),
            "timestamps": [a["timestamp"] for a in records],
        }

    def query_repeated_vehicles(self) -> dict[str, Any]:
        """Retrieve confirmed repeated vehicles and any unverified lookalike alerts."""
        confirmed = self.repo.search_repeated_vehicle_observations(
            min_sightings=self.config.repeated_vehicle_threshold
        )
        repeat_alerts = [
            a
            for a in self.repo.list_alerts(limit=200)
            if a["rule_name"] == "repeated_vehicle_observation"
        ]
        unverified_alerts = [
            a for a in repeat_alerts if "not confirmed" in a["description"].lower()
        ]

        frame_ids: list[str] = []
        locations: list[str] = []
        timestamps: list[str] = []
        for item in confirmed:
            for fid in item["frame_ids"]:
                if fid not in frame_ids:
                    frame_ids.append(fid)
            for loc in item["locations"]:
                if loc not in locations:
                    locations.append(loc)
            timestamps.extend([item["first_seen"], item["last_seen"]])

        for alert in unverified_alerts:
            for fid in alert.get("supporting_frame_ids", []):
                if fid not in frame_ids:
                    frame_ids.append(fid)
            if alert["location"] not in locations:
                locations.append(alert["location"])
            timestamps.append(alert["timestamp"])

        return {
            "confirmed_repeated_vehicles": confirmed,
            "unverified_lookalike_alerts": unverified_alerts,
            "frame_ids": frame_ids,
            "locations": locations,
            "timestamps": timestamps,
        }

    def get_most_suspicious_location(self) -> dict[str, Any]:
        """Rank property locations by high-severity alerts and non-normal events."""
        alerts = self.repo.list_alerts(limit=500)
        events = self.repo.list_events(limit=1000)

        scores: dict[str, dict[str, Any]] = {}
        weight_map = {
            "Critical": 5,
            "High": 3,
            "Medium": 2,
            "Low": 1,
            "Informational": 0,
        }

        for alert in alerts:
            loc = alert["location"]
            entry = scores.setdefault(
                loc,
                {"location": loc, "risk_score": 0, "alert_count": 0, "frame_ids": [], "timestamps": []},
            )
            entry["risk_score"] += weight_map.get(alert["severity"], 1)
            entry["alert_count"] += 1
            for fid in alert.get("supporting_frame_ids", []):
                if fid not in entry["frame_ids"]:
                    entry["frame_ids"].append(fid)
            entry["timestamps"].append(alert["timestamp"])

        for ev in events:
            if ev["severity"] != "normal" and ev["event_type"] not in {"normal_activity", "delivery_activity", "vehicle_entry"}:
                loc = ev["location"]
                entry = scores.setdefault(
                    loc,
                    {"location": loc, "risk_score": 0, "alert_count": 0, "frame_ids": [], "timestamps": []},
                )
                entry["risk_score"] += 1
                if ev["frame_id"] not in entry["frame_ids"]:
                    entry["frame_ids"].append(ev["frame_id"])
                entry["timestamps"].append(ev["timestamp"])

        ranked = sorted(scores.values(), key=lambda x: (x["risk_score"], x["alert_count"]), reverse=True)
        return {
            "ranked_locations": ranked,
            "top_location": ranked[0] if ranked else None,
        }

    def get_monitoring_summary(self) -> dict[str, Any]:
        """Build a full SQLite-grounded overview of the monitoring session."""
        summary = self.repo.get_analytics_summary()
        severity_breakdown = self.repo.get_alert_severity_breakdown()
        frames = self.repo.list_frames(limit=1000)
        alerts = self.repo.list_alerts(limit=500)
        repeated = self.repo.search_repeated_vehicle_observations(
            min_sightings=self.config.repeated_vehicle_threshold
        )

        locations = list(dict.fromkeys(f["location"] for f in frames))
        timestamps = [f["timestamp"] for f in frames]
        critical_alerts = [a for a in alerts if a["severity"].lower() == "critical"]

        return {
            "metrics": summary,
            "severity_breakdown": severity_breakdown,
            "locations_patrolled": locations,
            "time_range": (timestamps[0], timestamps[-1]) if timestamps else None,
            "critical_alerts": critical_alerts,
            "all_alerts": alerts,
            "repeated_vehicles": repeated,
            "frame_ids": [f["frame_id"] for f in frames],
        }
