"""SQLite schema definition and database initialization for SkyGuard AI.

Creates the 5 core tables (frames, telemetry, detections, events, alerts),
a relational join table (alert_frames) for alert-to-frame traceability, and
B-tree indexes for common time, object, location, and vehicle queries.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from config import get_db_path

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS frames (
    frame_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    camera_id TEXT NOT NULL,
    location TEXT NOT NULL,
    description TEXT NOT NULL,
    event_classification TEXT NOT NULL,
    confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    is_simulated INTEGER NOT NULL DEFAULT 1,
    raw_metadata TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS telemetry (
    telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id TEXT NOT NULL UNIQUE,
    timestamp TEXT NOT NULL,
    drone_id TEXT NOT NULL DEFAULT 'SKYGUARD-DRONE-01',
    camera_id TEXT NOT NULL,
    location TEXT NOT NULL,
    altitude_m REAL NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    battery_pct REAL NOT NULL DEFAULT 100.0,
    heading_deg REAL NOT NULL DEFAULT 0.0,
    speed_mps REAL NOT NULL DEFAULT 0.0,
    flight_mode TEXT NOT NULL DEFAULT 'AUTONOMOUS_PATROL',
    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detections (
    detection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    location TEXT NOT NULL,
    object_type TEXT NOT NULL,
    object_label TEXT NOT NULL,
    color TEXT,
    identifier TEXT,
    attributes_json TEXT,
    confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    epistemic_status TEXT NOT NULL DEFAULT 'observation',
    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    location TEXT NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'normal',
    summary TEXT NOT NULL,
    observation_notes TEXT NOT NULL,
    inference_notes TEXT,
    uncertainty_notes TEXT,
    related_identifier TEXT,
    confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    rule_name TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (
        severity IN (
            'Critical', 'High', 'Medium', 'Low', 'Informational',
            'critical', 'high', 'medium', 'low', 'informational',
            'warning', 'normal'
        )
    ),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    last_updated_at TEXT NOT NULL,
    location TEXT NOT NULL,
    reason TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    supporting_frame_ids_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS alert_frames (
    alert_id TEXT NOT NULL,
    frame_id TEXT NOT NULL,
    PRIMARY KEY (alert_id, frame_id),
    FOREIGN KEY (alert_id) REFERENCES alerts(alert_id) ON DELETE CASCADE,
    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE
);

-- Indexes for fast time-range, object, location, vehicle, and alert lookups
CREATE INDEX IF NOT EXISTS idx_frames_timestamp ON frames(timestamp);
CREATE INDEX IF NOT EXISTS idx_frames_location ON frames(location);
CREATE INDEX IF NOT EXISTS idx_frames_classification ON frames(event_classification);

CREATE INDEX IF NOT EXISTS idx_telemetry_frame_id ON telemetry(frame_id);
CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry(timestamp);

CREATE INDEX IF NOT EXISTS idx_detections_frame_id ON detections(frame_id);
CREATE INDEX IF NOT EXISTS idx_detections_object_type ON detections(object_type);
CREATE INDEX IF NOT EXISTS idx_detections_timestamp ON detections(timestamp);
CREATE INDEX IF NOT EXISTS idx_detections_identifier ON detections(identifier);

CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_location ON events(location);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_identifier ON events(related_identifier);

CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON alerts(timestamp);
CREATE INDEX IF NOT EXISTS idx_alerts_location ON alerts(location);
CREATE INDEX IF NOT EXISTS idx_alerts_status_severity ON alerts(status, severity);
CREATE INDEX IF NOT EXISTS idx_alerts_dedup ON alerts(dedup_key, status);

CREATE INDEX IF NOT EXISTS idx_alert_frames_alert ON alert_frames(alert_id);
CREATE INDEX IF NOT EXISTS idx_alert_frames_frame ON alert_frames(frame_id);
"""


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    target = Path(db_path) if db_path is not None else get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_database(db_path: str | Path | None = None) -> Path:
    """Initialize all tables and indexes in the target SQLite database."""
    target = Path(db_path) if db_path is not None else get_db_path()
    conn = get_connection(target)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()
    return target
