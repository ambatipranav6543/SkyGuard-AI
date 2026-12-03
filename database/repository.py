"""SQLite repository layer providing CRUD and indexed queries for SkyGuard AI.

All database interactions go through SkyGuardRepository so SQL logic stays
isolated, parameterized, and easy to test.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from config import get_db_path
from database.schema import get_connection, init_database


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)


class SkyGuardRepository:
    """Repository for frames, telemetry, detections, events, and alerts."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_db_path()
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a managed SQLite connection that commits and always closes."""
        conn = get_connection(self.db_path)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> Path:
        """Ensure tables and indexes exist."""
        return init_database(self.db_path)

    def clear_all_data(self) -> None:
        """Remove all rows while keeping tables and indexes intact."""
        with self._connect() as conn:
            conn.execute("DELETE FROM alert_frames;")
            conn.execute("DELETE FROM alerts;")
            conn.execute("DELETE FROM events;")
            conn.execute("DELETE FROM detections;")
            conn.execute("DELETE FROM telemetry;")
            conn.execute("DELETE FROM frames;")

    def get_table_counts(self) -> dict[str, int]:
        """Return row counts for every table (useful for health checks and analytics)."""
        tables = ("frames", "telemetry", "detections", "events", "alerts", "alert_frames")
        counts: dict[str, int] = {}
        with self._connect() as conn:
            for table in tables:
                row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table};").fetchone()
                counts[table] = int(row["cnt"]) if row else 0
        return counts

    def get_index_names(self) -> list[str]:
        """Return custom index names defined in SQLite."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'idx_%' ORDER BY name;"
            ).fetchall()
            return [row["name"] for row in rows]

    # ------------------------------------------------------------------
    # Frames CRUD
    # ------------------------------------------------------------------
    def save_frame(self, frame: dict[str, Any]) -> str:
        """Insert or update a simulated drone frame record."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO frames (
                    frame_id, timestamp, camera_id, location, description,
                    event_classification, confidence, is_simulated, raw_metadata
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(frame_id) DO UPDATE SET
                    timestamp = excluded.timestamp,
                    camera_id = excluded.camera_id,
                    location = excluded.location,
                    description = excluded.description,
                    event_classification = excluded.event_classification,
                    confidence = excluded.confidence,
                    is_simulated = excluded.is_simulated,
                    raw_metadata = excluded.raw_metadata;
                """,
                (
                    frame["frame_id"],
                    frame["timestamp"],
                    frame["camera_id"],
                    frame["location"],
                    frame["description"],
                    frame["event_classification"],
                    float(frame["confidence"]),
                    1 if frame.get("is_simulated", True) else 0,
                    _dumps(frame.get("raw_metadata")),
                ),
            )
        return frame["frame_id"]

    def get_frame(self, frame_id: str) -> dict[str, Any] | None:
        """Fetch a single frame by ID, or None if not found."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM frames WHERE frame_id = ?;", (frame_id,)).fetchone()
        return self._decode_frame(row) if row else None

    def list_frames(self, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        """List frames ordered chronologically."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM frames ORDER BY timestamp ASC, frame_id ASC LIMIT ? OFFSET ?;",
                (limit, offset),
            ).fetchall()
        return [self._decode_frame(row) for row in rows]

    def update_frame_classification(
        self,
        frame_id: str,
        event_classification: str,
        confidence: float | None = None,
    ) -> bool:
        """Update a frame's event classification (and optional confidence)."""
        with self._connect() as conn:
            if confidence is None:
                cur = conn.execute(
                    "UPDATE frames SET event_classification = ? WHERE frame_id = ?;",
                    (event_classification, frame_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE frames SET event_classification = ?, confidence = ? WHERE frame_id = ?;",
                    (event_classification, float(confidence), frame_id),
                )
            return cur.rowcount > 0

    def delete_frame(self, frame_id: str) -> bool:
        """Delete a frame and cascade-delete linked telemetry, detections, and events."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM frames WHERE frame_id = ?;", (frame_id,))
            return cur.rowcount > 0

    def delete_frame_derived_records(self, frame_id: str) -> None:
        """Remove prior detections and events for frame_id to keep re-ingestion idempotent."""
        with self._connect() as conn:
            conn.execute("DELETE FROM detections WHERE frame_id = ?;", (frame_id,))
            conn.execute("DELETE FROM events WHERE frame_id = ?;", (frame_id,))

    # ------------------------------------------------------------------
    # Telemetry CRUD
    # ------------------------------------------------------------------
    def save_telemetry(self, telemetry: dict[str, Any]) -> int:
        """Insert or update telemetry linked to a specific frame."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO telemetry (
                    frame_id, timestamp, drone_id, camera_id, location,
                    altitude_m, latitude, longitude, battery_pct,
                    heading_deg, speed_mps, flight_mode
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(frame_id) DO UPDATE SET
                    timestamp = excluded.timestamp,
                    drone_id = excluded.drone_id,
                    camera_id = excluded.camera_id,
                    location = excluded.location,
                    altitude_m = excluded.altitude_m,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude,
                    battery_pct = excluded.battery_pct,
                    heading_deg = excluded.heading_deg,
                    speed_mps = excluded.speed_mps,
                    flight_mode = excluded.flight_mode;
                """,
                (
                    telemetry["frame_id"],
                    telemetry["timestamp"],
                    telemetry.get("drone_id", "SKYGUARD-DRONE-01"),
                    telemetry["camera_id"],
                    telemetry["location"],
                    float(telemetry["altitude_m"]),
                    float(telemetry["latitude"]),
                    float(telemetry["longitude"]),
                    float(telemetry.get("battery_pct", 100.0)),
                    float(telemetry.get("heading_deg", 0.0)),
                    float(telemetry.get("speed_mps", 0.0)),
                    telemetry.get("flight_mode", "AUTONOMOUS_PATROL"),
                ),
            )
            row = conn.execute(
                "SELECT telemetry_id FROM telemetry WHERE frame_id = ?;",
                (telemetry["frame_id"],),
            ).fetchone()
            return int(row["telemetry_id"]) if row else int(cur.lastrowid or 0)

    def get_telemetry_for_frame(self, frame_id: str) -> dict[str, Any] | None:
        """Return telemetry associated with a frame ID."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM telemetry WHERE frame_id = ?;", (frame_id,)).fetchone()
        return dict(row) if row else None

    def list_telemetry(self, limit: int = 200) -> list[dict[str, Any]]:
        """List telemetry rows chronologically."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM telemetry ORDER BY timestamp ASC LIMIT ?;",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Detections CRUD
    # ------------------------------------------------------------------
    def save_detection(self, detection: dict[str, Any]) -> int:
        """Insert a single object detection linked to a frame."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO detections (
                    frame_id, timestamp, location, object_type, object_label,
                    color, identifier, attributes_json, confidence, epistemic_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    detection["frame_id"],
                    detection["timestamp"],
                    detection["location"],
                    detection["object_type"],
                    detection["object_label"],
                    detection.get("color"),
                    detection.get("identifier"),
                    _dumps(detection.get("attributes")),
                    float(detection["confidence"]),
                    detection.get("epistemic_status", "observation"),
                ),
            )
            return int(cur.lastrowid)

    def save_detections_batch(self, detections: list[dict[str, Any]]) -> list[int]:
        """Insert multiple detections in a single transaction."""
        if not detections:
            return []
        ids: list[int] = []
        with self._connect() as conn:
            for det in detections:
                cur = conn.execute(
                    """
                    INSERT INTO detections (
                        frame_id, timestamp, location, object_type, object_label,
                        color, identifier, attributes_json, confidence, epistemic_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        det["frame_id"],
                        det["timestamp"],
                        det["location"],
                        det["object_type"],
                        det["object_label"],
                        det.get("color"),
                        det.get("identifier"),
                        _dumps(det.get("attributes")),
                        float(det["confidence"]),
                        det.get("epistemic_status", "observation"),
                    ),
                )
                ids.append(int(cur.lastrowid))
        return ids

    def get_detections_for_frame(self, frame_id: str) -> list[dict[str, Any]]:
        """Retrieve all detections belonging to a frame."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM detections WHERE frame_id = ? ORDER BY detection_id ASC;",
                (frame_id,),
            ).fetchall()
        return [self._decode_detection(r) for r in rows]

    def list_detections(
        self,
        object_type: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """List detections, optionally filtered by object_type."""
        with self._connect() as conn:
            if object_type:
                rows = conn.execute(
                    "SELECT * FROM detections WHERE LOWER(object_type) = LOWER(?) ORDER BY timestamp ASC LIMIT ?;",
                    (object_type, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM detections ORDER BY timestamp ASC LIMIT ?;",
                    (limit,),
                ).fetchall()
        return [self._decode_detection(r) for r in rows]

    # ------------------------------------------------------------------
    # Events CRUD
    # ------------------------------------------------------------------
    def save_event(self, event: dict[str, Any]) -> int:
        """Insert a security or operational event."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO events (
                    frame_id, timestamp, location, event_type, severity,
                    summary, observation_notes, inference_notes, uncertainty_notes,
                    related_identifier, confidence
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    event["frame_id"],
                    event["timestamp"],
                    event["location"],
                    event["event_type"],
                    event.get("severity", "normal"),
                    event["summary"],
                    event["observation_notes"],
                    event.get("inference_notes"),
                    event.get("uncertainty_notes"),
                    event.get("related_identifier"),
                    float(event["confidence"]),
                ),
            )
            return int(cur.lastrowid)

    def get_events_for_frame(self, frame_id: str) -> list[dict[str, Any]]:
        """Retrieve events associated with a frame."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE frame_id = ? ORDER BY event_id ASC;",
                (frame_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_events(
        self,
        location: str | None = None,
        event_type: str | None = None,
        severity: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """List events with optional filters."""
        clauses: list[str] = []
        params: list[Any] = []
        if location:
            clauses.append("LOWER(location) = LOWER(?)")
            params.append(location)
        if event_type:
            clauses.append("LOWER(event_type) = LOWER(?)")
            params.append(event_type)
        if severity:
            clauses.append("LOWER(severity) = LOWER(?)")
            params.append(severity)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM events {where_sql} ORDER BY timestamp ASC, event_id ASC LIMIT ?;",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Alerts CRUD + Supporting Frame Traceability
    # ------------------------------------------------------------------
    def save_alert(self, alert: dict[str, Any]) -> str:
        """Insert or update an alert and link its supporting frame IDs."""
        frame_ids: list[str] = list(dict.fromkeys(alert.get("supporting_frame_ids", [])))
        last_updated = alert.get("last_updated_at", alert["timestamp"])
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO alerts (
                    alert_id, rule_name, severity, status, title, description,
                    timestamp, last_updated_at, location, reason,
                    recommended_action, dedup_key, supporting_frame_ids_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(alert_id) DO UPDATE SET
                    rule_name = excluded.rule_name,
                    severity = excluded.severity,
                    status = excluded.status,
                    title = excluded.title,
                    description = excluded.description,
                    last_updated_at = excluded.last_updated_at,
                    location = excluded.location,
                    reason = excluded.reason,
                    recommended_action = excluded.recommended_action,
                    dedup_key = excluded.dedup_key,
                    supporting_frame_ids_json = excluded.supporting_frame_ids_json;
                """,
                (
                    alert["alert_id"],
                    alert["rule_name"],
                    alert["severity"],
                    alert.get("status", "open"),
                    alert["title"],
                    alert["description"],
                    alert["timestamp"],
                    last_updated,
                    alert["location"],
                    alert["reason"],
                    alert["recommended_action"],
                    alert["dedup_key"],
                    json.dumps(frame_ids),
                ),
            )
            for fid in frame_ids:
                conn.execute(
                    "INSERT OR IGNORE INTO alert_frames (alert_id, frame_id) VALUES (?, ?);",
                    (alert["alert_id"], fid),
                )
        return alert["alert_id"]

    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        """Fetch an alert by ID including its supporting_frame_ids list."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM alerts WHERE alert_id = ?;", (alert_id,)).fetchone()
        return self._decode_alert(row) if row else None

    def find_active_alert_by_dedup(
        self,
        dedup_key: str,
        since_timestamp: str | None = None,
    ) -> dict[str, Any] | None:
        """Find an open alert matching dedup_key within an optional cooldown cutoff."""
        with self._connect() as conn:
            if since_timestamp:
                row = conn.execute(
                    """
                    SELECT * FROM alerts
                    WHERE dedup_key = ? AND status != 'resolved' AND last_updated_at >= ?
                    ORDER BY last_updated_at DESC LIMIT 1;
                    """,
                    (dedup_key, since_timestamp),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT * FROM alerts
                    WHERE dedup_key = ? AND status != 'resolved'
                    ORDER BY last_updated_at DESC LIMIT 1;
                    """,
                    (dedup_key,),
                ).fetchone()
        return self._decode_alert(row) if row else None

    def append_frame_to_alert(
        self,
        alert_id: str,
        frame_id: str,
        last_updated_at: str,
        description: str | None = None,
    ) -> bool:
        """Attach an additional supporting frame to an existing alert (dedup merge)."""
        existing = self.get_alert(alert_id)
        if not existing:
            return False
        frame_ids = existing["supporting_frame_ids"]
        if frame_id not in frame_ids:
            frame_ids.append(frame_id)
        new_description = description if description is not None else existing["description"]
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE alerts
                SET supporting_frame_ids_json = ?, last_updated_at = ?, description = ?
                WHERE alert_id = ?;
                """,
                (json.dumps(frame_ids), last_updated_at, new_description, alert_id),
            )
            conn.execute(
                "INSERT OR IGNORE INTO alert_frames (alert_id, frame_id) VALUES (?, ?);",
                (alert_id, frame_id),
            )
        return True

    def update_alert_status(self, alert_id: str, status: str) -> bool:
        """Update an alert's workflow status ('open', 'acknowledged', 'resolved')."""
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE alerts SET status = ? WHERE alert_id = ?;",
                (status, alert_id),
            )
            return cur.rowcount > 0

    def list_alerts(
        self,
        severity: str | None = None,
        status: str | None = None,
        location: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """List alerts ordered newest first, with optional filters."""
        clauses: list[str] = []
        params: list[Any] = []
        if severity:
            clauses.append("LOWER(severity) = LOWER(?)")
            params.append(severity)
        if status:
            clauses.append("LOWER(status) = LOWER(?)")
            params.append(status)
        if location:
            clauses.append("LOWER(location) = LOWER(?)")
            params.append(location)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM alerts {where_sql} ORDER BY timestamp DESC, alert_id DESC LIMIT ?;",
                params,
            ).fetchall()
        return [self._decode_alert(r) for r in rows]

    def get_supporting_frames_for_alert(self, alert_id: str) -> list[str]:
        """Return ordered supporting frame IDs for a given alert from alert_frames."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT af.frame_id
                FROM alert_frames af
                JOIN frames f ON f.frame_id = af.frame_id
                WHERE af.alert_id = ?
                ORDER BY f.timestamp ASC, f.frame_id ASC;
                """,
                (alert_id,),
            ).fetchall()
        return [row["frame_id"] for row in rows]

    def get_supporting_frame_records_for_alert(self, alert_id: str) -> list[dict[str, Any]]:
        """Return full frame rows supporting a given alert."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT f.*
                FROM frames f
                JOIN alert_frames af ON af.frame_id = f.frame_id
                WHERE af.alert_id = ?
                ORDER BY f.timestamp ASC, f.frame_id ASC;
                """,
                (alert_id,),
            ).fetchall()
        return [self._decode_frame(r) for r in rows]

    # ------------------------------------------------------------------
    # Indexed Search & Analytics Queries (Section 7 & 9)
    # ------------------------------------------------------------------
    def search_frames_by_time(self, start_time: str, end_time: str) -> list[dict[str, Any]]:
        """Search frames whose ISO timestamp falls inclusively within [start_time, end_time]."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM frames
                WHERE timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp ASC, frame_id ASC;
                """,
                (start_time, end_time),
            ).fetchall()
        return [self._decode_frame(r) for r in rows]

    def search_frames_by_object_type(self, object_type: str) -> list[dict[str, Any]]:
        """Search distinct frames containing at least one detection of object_type."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT f.*
                FROM frames f
                JOIN detections d ON d.frame_id = f.frame_id
                WHERE LOWER(d.object_type) = LOWER(?)
                ORDER BY f.timestamp ASC, f.frame_id ASC;
                """,
                (object_type,),
            ).fetchall()
        return [self._decode_frame(r) for r in rows]

    def search_events_by_location(self, location: str) -> list[dict[str, Any]]:
        """Search security events at a specific location (case-insensitive)."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM events
                WHERE LOWER(location) = LOWER(?)
                ORDER BY timestamp ASC, event_id ASC;
                """,
                (location,),
            ).fetchall()
        return [dict(r) for r in rows]

    def search_repeated_vehicle_observations(
        self,
        min_sightings: int = 2,
        identifier: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search vehicles observed multiple times based on non-empty identifier."""
        vehicle_types = ("car", "truck", "delivery_van", "vehicle", "van", "suv")
        placeholders = ", ".join("?" for _ in vehicle_types)
        params: list[Any] = list(vehicle_types)
        extra_filter = ""
        if identifier:
            extra_filter = "AND LOWER(identifier) = LOWER(?)"
            params.append(identifier)
        params.append(min_sightings)

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    identifier,
                    COUNT(DISTINCT frame_id) AS sighting_count,
                    MIN(timestamp) AS first_seen,
                    MAX(timestamp) AS last_seen,
                    GROUP_CONCAT(DISTINCT frame_id) AS frame_ids,
                    GROUP_CONCAT(DISTINCT location) AS locations,
                    GROUP_CONCAT(DISTINCT object_label) AS labels
                FROM detections
                WHERE LOWER(object_type) IN ({placeholders})
                  AND identifier IS NOT NULL
                  AND TRIM(identifier) != ''
                  {extra_filter}
                GROUP BY identifier
                HAVING COUNT(DISTINCT frame_id) >= ?
                ORDER BY sighting_count DESC, last_seen DESC;
                """,
                params,
            ).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            results.append(
                {
                    "identifier": row["identifier"],
                    "sighting_count": int(row["sighting_count"]),
                    "first_seen": row["first_seen"],
                    "last_seen": row["last_seen"],
                    "frame_ids": row["frame_ids"].split(",") if row["frame_ids"] else [],
                    "locations": row["locations"].split(",") if row["locations"] else [],
                    "labels": row["labels"].split(",") if row["labels"] else [],
                }
            )
        return results

    def get_analytics_summary(self) -> dict[str, Any]:
        """Return core operational metrics, safely returning zeros on an empty DB."""
        vehicle_types = ("car", "truck", "delivery_van", "vehicle", "van", "suv")
        placeholders = ", ".join("?" for _ in vehicle_types)
        with self._connect() as conn:
            frames_cnt = conn.execute("SELECT COUNT(*) AS c FROM frames;").fetchone()["c"]
            detections_cnt = conn.execute("SELECT COUNT(*) AS c FROM detections;").fetchone()["c"]
            person_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM detections WHERE LOWER(object_type) = 'person';"
            ).fetchone()["c"]
            vehicle_cnt = conn.execute(
                f"SELECT COUNT(*) AS c FROM detections WHERE LOWER(object_type) IN ({placeholders});",
                vehicle_types,
            ).fetchone()["c"]
            critical_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE LOWER(severity) = 'critical';"
            ).fetchone()["c"]
            high_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE LOWER(severity) = 'high';"
            ).fetchone()["c"]
            medium_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE LOWER(severity) IN ('medium', 'warning');"
            ).fetchone()["c"]
            low_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE LOWER(severity) = 'low';"
            ).fetchone()["c"]
            info_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE LOWER(severity) IN ('informational', 'normal');"
            ).fetchone()["c"]
            open_alerts_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM alerts WHERE status = 'open';"
            ).fetchone()["c"]

        return {
            "total_frames": int(frames_cnt),
            "total_objects": int(detections_cnt),
            "person_count": int(person_cnt),
            "vehicle_count": int(vehicle_cnt),
            "critical_alerts": int(critical_cnt),
            "warning_alerts": int(high_cnt) + int(medium_cnt),
            "open_alerts": int(open_alerts_cnt),
        }

    def get_alert_severity_breakdown(self) -> dict[str, int]:
        """Return alert counts grouped by the 5-level severity scale."""
        levels = ("Critical", "High", "Medium", "Low", "Informational")
        breakdown = {lvl: 0 for lvl in levels}
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT severity, COUNT(*) AS c FROM alerts GROUP BY severity;"
            ).fetchall()
        for row in rows:
            sev = str(row["severity"]).strip().lower()
            mapping = {
                "critical": "Critical",
                "high": "High",
                "medium": "Medium",
                "warning": "Medium",
                "low": "Low",
                "informational": "Informational",
                "normal": "Informational",
            }
            normalized = mapping.get(sev, "Informational")
            breakdown[normalized] += int(row["c"])
        return breakdown

    def search_events_by_time(self, start_time: str, end_time: str) -> list[dict[str, Any]]:
        """Search events whose ISO timestamp falls inclusively within [start_time, end_time]."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM events
                WHERE timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp ASC, event_id ASC;
                """,
                (start_time, end_time),
            ).fetchall()
        return [dict(r) for r in rows]

    def search_multi_location_vehicles(self, min_locations: int = 2) -> list[dict[str, Any]]:
        """Return identified vehicles observed across multiple distinct property locations."""
        vehicle_types = ("car", "truck", "delivery_van", "vehicle", "van", "suv")
        placeholders = ", ".join("?" for _ in vehicle_types)
        params: list[Any] = [*vehicle_types, min_locations]
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    identifier,
                    COUNT(DISTINCT location) AS location_count,
                    COUNT(DISTINCT frame_id) AS sighting_count,
                    MIN(timestamp) AS first_seen,
                    MAX(timestamp) AS last_seen,
                    GROUP_CONCAT(DISTINCT location) AS locations,
                    GROUP_CONCAT(DISTINCT frame_id) AS frame_ids,
                    GROUP_CONCAT(DISTINCT object_label) AS labels
                FROM detections
                WHERE LOWER(object_type) IN ({placeholders})
                  AND identifier IS NOT NULL
                  AND TRIM(identifier) != ''
                GROUP BY identifier
                HAVING COUNT(DISTINCT location) >= ?
                ORDER BY location_count DESC, sighting_count DESC;
                """,
                params,
            ).fetchall()
        return [
            {
                "identifier": row["identifier"],
                "location_count": int(row["location_count"]),
                "sighting_count": int(row["sighting_count"]),
                "first_seen": row["first_seen"],
                "last_seen": row["last_seen"],
                "locations": row["locations"].split(",") if row["locations"] else [],
                "frame_ids": row["frame_ids"].split(",") if row["frame_ids"] else [],
                "labels": row["labels"].split(",") if row["labels"] else [],
            }
            for row in rows
        ]

    def list_events_paginated(
        self,
        *,
        location: str | None = None,
        event_type: str | None = None,
        severity: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated events and total matching row count."""
        clauses: list[str] = []
        params: list[Any] = []
        if location:
            clauses.append("LOWER(location) = LOWER(?)")
            params.append(location)
        if event_type:
            clauses.append("LOWER(event_type) = LOWER(?)")
            params.append(event_type)
        if severity:
            clauses.append("LOWER(severity) = LOWER(?)")
            params.append(severity)
        if start_time:
            clauses.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            clauses.append("timestamp <= ?")
            params.append(end_time)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) AS c FROM events {where_sql};", params).fetchone()["c"]
            rows = conn.execute(
                f"SELECT * FROM events {where_sql} ORDER BY timestamp ASC, event_id ASC LIMIT ? OFFSET ?;",
                [*params, limit, offset],
            ).fetchall()
        return {"items": [dict(r) for r in rows], "total": int(total)}

    def list_alerts_paginated(
        self,
        *,
        severity: str | None = None,
        status: str | None = None,
        location: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated alerts and total matching row count."""
        clauses: list[str] = []
        params: list[Any] = []
        if severity:
            clauses.append("LOWER(severity) = LOWER(?)")
            params.append(severity)
        if status:
            clauses.append("LOWER(status) = LOWER(?)")
            params.append(status)
        if location:
            clauses.append("LOWER(location) = LOWER(?)")
            params.append(location)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) AS c FROM alerts {where_sql};", params).fetchone()["c"]
            rows = conn.execute(
                f"SELECT * FROM alerts {where_sql} ORDER BY timestamp DESC, alert_id DESC LIMIT ? OFFSET ?;",
                [*params, limit, offset],
            ).fetchall()
        return {"items": [self._decode_alert(r) for r in rows], "total": int(total)}

    # ------------------------------------------------------------------
    # Row decoders
    # ------------------------------------------------------------------
    @staticmethod
    def _decode_frame(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["is_simulated"] = bool(data["is_simulated"])
        data["raw_metadata"] = _loads(data.pop("raw_metadata", None), {})
        return data

    @staticmethod
    def _decode_detection(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["attributes"] = _loads(data.pop("attributes_json", None), {})
        return data

    @staticmethod
    def _decode_alert(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["supporting_frame_ids"] = _loads(data.pop("supporting_frame_ids_json", None), [])
        return data
