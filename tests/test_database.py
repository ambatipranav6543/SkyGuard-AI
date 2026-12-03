"""Unit tests for the SkyGuard AI SQLite database layer (Phase 2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from database.repository import SkyGuardRepository


@pytest.fixture()
def repo(tmp_path: Path) -> SkyGuardRepository:
    """Create a fresh isolated SQLite repository per test."""
    db_file = tmp_path / "test_skyguard.db"
    return SkyGuardRepository(db_path=db_file)


def _sample_frame(
    frame_id: str = "FRM-001",
    timestamp: str = "2026-12-03T09:00:00",
    location: str = "Main Gate",
    classification: str = "normal_activity",
) -> dict:
    return {
        "frame_id": frame_id,
        "timestamp": timestamp,
        "camera_id": "CAM-DOCK-01",
        "location": location,
        "description": f"Simulated drone view at {location} ({frame_id}).",
        "event_classification": classification,
        "confidence": 0.92,
        "is_simulated": True,
        "raw_metadata": {"source": "unit_test"},
    }


def test_schema_and_indexes_created(repo: SkyGuardRepository) -> None:
    counts = repo.get_table_counts()
    assert set(counts.keys()) == {
        "frames",
        "telemetry",
        "detections",
        "events",
        "alerts",
        "alert_frames",
    }
    assert all(v == 0 for v in counts.values())

    indexes = repo.get_index_names()
    expected_indexes = {
        "idx_frames_timestamp",
        "idx_frames_location",
        "idx_detections_object_type",
        "idx_detections_identifier",
        "idx_events_location",
        "idx_alerts_dedup",
        "idx_alert_frames_alert",
    }
    assert expected_indexes.issubset(set(indexes))


def test_empty_database_handling(repo: SkyGuardRepository) -> None:
    assert repo.get_frame("NON-EXISTENT") is None
    assert repo.list_frames() == []
    assert repo.search_frames_by_object_type("truck") == []
    assert repo.search_frames_by_time("2026-12-03T00:00:00", "2026-12-03T23:59:59") == []
    assert repo.search_events_by_location("Main Gate") == []
    assert repo.search_repeated_vehicle_observations() == []
    assert repo.get_supporting_frames_for_alert("ALT-NONE") == []

    summary = repo.get_analytics_summary()
    assert summary == {
        "total_frames": 0,
        "total_objects": 0,
        "person_count": 0,
        "vehicle_count": 0,
        "critical_alerts": 0,
        "warning_alerts": 0,
        "open_alerts": 0,
    }


def test_frame_telemetry_and_cascade_crud(repo: SkyGuardRepository) -> None:
    repo.save_frame(_sample_frame("FRM-001", "2026-12-03T10:00:00", "Main Gate"))
    repo.save_telemetry(
        {
            "frame_id": "FRM-001",
            "timestamp": "2026-12-03T10:00:00",
            "camera_id": "CAM-DOCK-01",
            "location": "Main Gate",
            "altitude_m": 28.5,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "battery_pct": 94.0,
            "heading_deg": 180.0,
            "speed_mps": 4.2,
        }
    )

    frame = repo.get_frame("FRM-001")
    assert frame is not None
    assert frame["location"] == "Main Gate"
    assert frame["is_simulated"] is True
    assert frame["raw_metadata"] == {"source": "unit_test"}

    telemetry = repo.get_telemetry_for_frame("FRM-001")
    assert telemetry is not None
    assert telemetry["timestamp"] == frame["timestamp"]
    assert telemetry["altitude_m"] == pytest.approx(28.5)

    # Update frame classification
    updated = repo.update_frame_classification("FRM-001", "vehicle_entry", 0.96)
    assert updated is True
    frame_after = repo.get_frame("FRM-001")
    assert frame_after is not None
    assert frame_after["event_classification"] == "vehicle_entry"
    assert frame_after["confidence"] == pytest.approx(0.96)

    # Delete frame and verify cascade deletes telemetry
    deleted = repo.delete_frame("FRM-001")
    assert deleted is True
    assert repo.get_frame("FRM-001") is None
    assert repo.get_telemetry_for_frame("FRM-001") is None


def test_search_frames_by_time_object_and_location(repo: SkyGuardRepository) -> None:
    repo.save_frame(_sample_frame("FRM-010", "2026-12-03T08:30:00", "Main Gate"))
    repo.save_frame(_sample_frame("FRM-011", "2026-12-03T12:15:00", "Loading Dock South"))
    repo.save_frame(_sample_frame("FRM-012", "2026-12-03T23:45:00", "Server Annex"))

    repo.save_detections_batch(
        [
            {
                "frame_id": "FRM-010",
                "timestamp": "2026-12-03T08:30:00",
                "location": "Main Gate",
                "object_type": "truck",
                "object_label": "white box truck",
                "color": "white",
                "identifier": "KA-01-TR-4421",
                "attributes": {"role": "delivery"},
                "confidence": 0.94,
            },
            {
                "frame_id": "FRM-012",
                "timestamp": "2026-12-03T23:45:00",
                "location": "Server Annex",
                "object_type": "person",
                "object_label": "person in dark hoodie",
                "color": "dark",
                "identifier": None,
                "attributes": {"carrying": "backpack"},
                "confidence": 0.91,
            },
        ]
    )

    repo.save_event(
        {
            "frame_id": "FRM-012",
            "timestamp": "2026-12-03T23:45:00",
            "location": "Server Annex",
            "event_type": "restricted_zone_entry",
            "severity": "critical",
            "summary": "Person detected in Server Annex during night patrol.",
            "observation_notes": "Individual in dark hoodie near Server Annex door.",
            "inference_notes": "Unauthorized after-hours restricted entry.",
            "uncertainty_notes": "Identity unknown.",
            "confidence": 0.91,
        }
    )

    truck_frames = repo.search_frames_by_object_type("truck")
    assert [f["frame_id"] for f in truck_frames] == ["FRM-010"]

    person_frames = repo.search_frames_by_object_type("person")
    assert [f["frame_id"] for f in person_frames] == ["FRM-012"]

    midday_frames = repo.search_frames_by_time("2026-12-03T08:00:00", "2026-12-03T13:00:00")
    assert [f["frame_id"] for f in midday_frames] == ["FRM-010", "FRM-011"]

    annex_events = repo.search_events_by_location("server annex")
    assert len(annex_events) == 1
    assert annex_events[0]["event_type"] == "restricted_zone_entry"


def test_repeated_vehicle_observations_requires_identifier(repo: SkyGuardRepository) -> None:
    repo.save_frame(_sample_frame("FRM-020", "2026-12-03T09:00:00", "Main Gate"))
    repo.save_frame(_sample_frame("FRM-021", "2026-12-03T11:30:00", "North Gate"))
    repo.save_frame(_sample_frame("FRM-022", "2026-12-03T14:00:00", "Main Gate"))

    repo.save_detections_batch(
        [
            # Same verified identifier seen twice
            {
                "frame_id": "FRM-020",
                "timestamp": "2026-12-03T09:00:00",
                "location": "Main Gate",
                "object_type": "truck",
                "object_label": "white truck",
                "color": "white",
                "identifier": "KA-01-TR-4421",
                "confidence": 0.93,
            },
            {
                "frame_id": "FRM-021",
                "timestamp": "2026-12-03T11:30:00",
                "location": "North Gate",
                "object_type": "truck",
                "object_label": "white truck",
                "color": "white",
                "identifier": "KA-01-TR-4421",
                "confidence": 0.91,
            },
            # Unidentified white cars must NOT be falsely grouped as one vehicle
            {
                "frame_id": "FRM-020",
                "timestamp": "2026-12-03T09:00:00",
                "location": "Main Gate",
                "object_type": "car",
                "object_label": "silver sedan",
                "color": "silver",
                "identifier": None,
                "confidence": 0.85,
            },
            {
                "frame_id": "FRM-022",
                "timestamp": "2026-12-03T14:00:00",
                "location": "Main Gate",
                "object_type": "car",
                "object_label": "silver sedan",
                "color": "silver",
                "identifier": None,
                "confidence": 0.84,
            },
        ]
    )

    repeated = repo.search_repeated_vehicle_observations(min_sightings=2)
    assert len(repeated) == 1
    assert repeated[0]["identifier"] == "KA-01-TR-4421"
    assert repeated[0]["sighting_count"] == 2
    assert set(repeated[0]["frame_ids"]) == {"FRM-020", "FRM-021"}


def test_alerts_crud_supporting_frames_and_append(repo: SkyGuardRepository) -> None:
    repo.save_frame(_sample_frame("FRM-030", "2026-12-03T00:10:00", "Main Gate"))
    repo.save_frame(_sample_frame("FRM-031", "2026-12-03T00:14:00", "Main Gate"))

    alert_id = repo.save_alert(
        {
            "alert_id": "ALT-001",
            "rule_name": "gate_loitering",
            "severity": "critical",
            "status": "open",
            "title": "Midnight loitering near Main Gate",
            "description": "Person lingering near Main Gate.",
            "timestamp": "2026-12-03T00:10:00",
            "location": "Main Gate",
            "reason": "Person present across consecutive frames during night hours.",
            "recommended_action": "Dispatch security patrol and verify gate lock.",
            "dedup_key": "gate_loitering:Main Gate",
            "supporting_frame_ids": ["FRM-030"],
        }
    )
    assert alert_id == "ALT-001"

    # Append continuing frame instead of creating duplicate alert
    appended = repo.append_frame_to_alert(
        alert_id="ALT-001",
        frame_id="FRM-031",
        last_updated_at="2026-12-03T00:14:00",
    )
    assert appended is True

    frames = repo.get_supporting_frames_for_alert("ALT-001")
    assert frames == ["FRM-030", "FRM-031"]

    active = repo.find_active_alert_by_dedup("gate_loitering:Main Gate", "2026-12-03T00:00:00")
    assert active is not None
    assert active["alert_id"] == "ALT-001"
    assert active["supporting_frame_ids"] == ["FRM-030", "FRM-031"]

    assert repo.update_alert_status("ALT-001", "acknowledged") is True
    updated_alert = repo.get_alert("ALT-001")
    assert updated_alert is not None
    assert updated_alert["status"] == "acknowledged"

    summary = repo.get_analytics_summary()
    assert summary["total_frames"] == 2
    assert summary["critical_alerts"] == 1
    assert summary["open_alerts"] == 0


def test_pagination_time_search_and_multi_location_vehicles(repo: SkyGuardRepository) -> None:
    repo.save_frame(_sample_frame("FRM-101", "2026-12-03T08:00:00", "Main Gate"))
    repo.save_frame(_sample_frame("FRM-102", "2026-12-03T10:00:00", "Loading Dock South"))
    repo.save_frame(_sample_frame("FRM-103", "2026-12-03T22:30:00", "Main Gate"))

    repo.save_detections_batch(
        [
            {
                "frame_id": "FRM-101",
                "timestamp": "2026-12-03T08:00:00",
                "location": "Main Gate",
                "object_type": "truck",
                "object_label": "blue truck",
                "color": "blue",
                "identifier": "KA-04-MN-8821",
                "confidence": 0.94,
            },
            {
                "frame_id": "FRM-102",
                "timestamp": "2026-12-03T10:00:00",
                "location": "Loading Dock South",
                "object_type": "truck",
                "object_label": "blue truck",
                "color": "blue",
                "identifier": "KA-04-MN-8821",
                "confidence": 0.95,
            },
            {
                "frame_id": "FRM-103",
                "timestamp": "2026-12-03T22:30:00",
                "location": "Main Gate",
                "object_type": "car",
                "object_label": "white car",
                "color": "white",
                "identifier": "KA-01-ZZ-9012",
                "confidence": 0.91,
            },
        ]
    )

    for fid, ts, loc in (
        ("FRM-101", "2026-12-03T08:00:00", "Main Gate"),
        ("FRM-102", "2026-12-03T10:00:00", "Loading Dock South"),
        ("FRM-103", "2026-12-03T22:30:00", "Main Gate"),
    ):
        repo.save_event(
            {
                "frame_id": fid,
                "timestamp": ts,
                "location": loc,
                "event_type": "vehicle_entry",
                "severity": "normal",
                "summary": f"Event at {loc}",
                "observation_notes": "Observed vehicle.",
                "confidence": 0.92,
            }
        )

    multi = repo.search_multi_location_vehicles(min_locations=2)
    assert len(multi) == 1
    assert multi[0]["identifier"] == "KA-04-MN-8821"
    assert multi[0]["location_count"] == 2

    night_evs = repo.search_events_by_time("2026-12-03T22:00:00", "2026-12-03T23:59:59")
    assert [e["frame_id"] for e in night_evs] == ["FRM-103"]

    page1 = repo.list_events_paginated(limit=2, offset=0)
    page2 = repo.list_events_paginated(limit=2, offset=2)
    assert page1["total"] == 3
    assert [e["frame_id"] for e in page1["items"]] == ["FRM-101", "FRM-102"]
    assert [e["frame_id"] for e in page2["items"]] == ["FRM-103"]
