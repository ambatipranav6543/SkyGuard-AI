"""Unit tests for Phase 3: Simulator, Detection, Telemetry Association & Context Reasoning."""

from __future__ import annotations

from pathlib import Path

import pytest

from database.repository import SkyGuardRepository
from engine.context_tracker import ContextReasoningEngine
from engine.detector import FrameObjectDetector
from simulator.drone_simulator import generate_simulated_patrol


@pytest.fixture()
def repo(tmp_path: Path) -> SkyGuardRepository:
    return SkyGuardRepository(db_path=tmp_path / "test_phase3.db")


@pytest.fixture()
def detector() -> FrameObjectDetector:
    return FrameObjectDetector()


@pytest.fixture()
def engine(repo: SkyGuardRepository) -> ContextReasoningEngine:
    return ContextReasoningEngine(repository=repo)


def test_simulator_generates_30_plus_labeled_frames_and_telemetry() -> None:
    packets = generate_simulated_patrol()
    assert len(packets) >= 30

    for pkt in packets:
        frame = pkt["frame"]
        telemetry = pkt["telemetry"]
        assert frame["frame_id"]
        assert frame["timestamp"]
        assert frame["camera_id"]
        assert frame["location"]
        assert "[SIMULATED]" in frame["description"]
        assert frame["is_simulated"] is True

        assert telemetry["frame_id"] == frame["frame_id"]
        assert telemetry["timestamp"] == frame["timestamp"]
        assert telemetry["location"] == frame["location"]
        assert isinstance(telemetry["latitude"], float)
        assert isinstance(telemetry["longitude"], float)
        assert telemetry["altitude_m"] > 0


def test_correct_blue_truck_and_delivery_detection(detector: FrameObjectDetector) -> None:
    detections = detector.detect(
        frame_id="FRM-T1",
        timestamp="2026-12-03T07:45:00",
        location="Main Gate",
        description="[SIMULATED] A blue truck with plate KA-04-MN-8821 arrives at Main Gate for scheduled freight check-in.",
        base_confidence=0.94,
    )
    assert len(detections) == 1
    det = detections[0]
    assert det["object_type"] == "truck"
    assert det["color"] == "blue"
    assert det["identifier"] == "KA-04-MN-8821"
    assert det["epistemic_status"] == "observation"


def test_correct_person_detection_and_negation_handling(detector: FrameObjectDetector) -> None:
    person_dets = detector.detect(
        frame_id="FRM-T2",
        timestamp="2026-12-03T00:12:00",
        location="Main Gate",
        description="[SIMULATED] One person wearing a dark hoodie and carrying a backpack is standing stationary near Main Gate.",
        base_confidence=0.91,
    )
    assert len(person_dets) == 1
    p = person_dets[0]
    assert p["object_type"] == "person"
    assert p["attributes"]["clothing"] == "dark hoodie"
    assert p["attributes"]["carrying"] == "backpack"
    assert p["attributes"]["behavior"] == "standing"

    empty_dets = detector.detect(
        frame_id="FRM-T3",
        timestamp="2026-12-03T04:10:00",
        location="Fuel Depot",
        description="[SIMULATED] Routine scan; zero people and zero vehicles present.",
        base_confidence=0.97,
    )
    assert empty_dets == []


def test_telemetry_and_frame_timestamp_association(
    engine: ContextReasoningEngine,
    repo: SkyGuardRepository,
) -> None:
    packets = generate_simulated_patrol(limit=1)
    pkt = packets[0]
    result = engine.process_packet(pkt["frame"], pkt["telemetry"])

    saved_frame = repo.get_frame(pkt["frame"]["frame_id"])
    saved_tel = repo.get_telemetry_for_frame(pkt["frame"]["frame_id"])
    assert saved_frame is not None
    assert saved_tel is not None
    assert saved_frame["timestamp"] == saved_tel["timestamp"]
    assert saved_frame["location"] == saved_tel["location"]
    assert result["event"]["observation_notes"]

    # Mismatched telemetry timestamp must be rejected
    bad_tel = dict(pkt["telemetry"])
    bad_tel["timestamp"] = "2026-12-03T23:59:59"
    with pytest.raises(ValueError, match="Timestamp mismatch"):
        engine.process_packet(pkt["frame"], bad_tel)


def test_multi_frame_midnight_loitering_and_restricted_zone_reasoning(
    engine: ContextReasoningEngine,
) -> None:
    packets = generate_simulated_patrol()
    # Ingest FRM-002 and FRM-003 (midnight Main Gate loitering across 2 frames)
    res_1 = engine.process_packet(packets[1]["frame"], packets[1]["telemetry"])
    res_2 = engine.process_packet(packets[2]["frame"], packets[2]["telemetry"])

    assert res_1["event"]["event_type"] == "night_activity"
    assert res_2["event"]["event_type"] == "loitering"
    assert res_2["event"]["severity"] == "critical"
    assert "FRM-002" in res_2["event"]["inference_notes"]
    assert "FRM-003" in res_2["event"]["inference_notes"]
    assert res_2["event"]["uncertainty_notes"]

    # Ingest FRM-006 (Server Annex restricted zone)
    res_restricted = engine.process_packet(packets[5]["frame"], packets[5]["telemetry"])
    assert res_restricted["event"]["event_type"] == "restricted_zone_entry"
    assert res_restricted["event"]["severity"] == "critical"


def test_conservative_repeated_vehicle_correlation(
    engine: ContextReasoningEngine,
    repo: SkyGuardRepository,
) -> None:
    # Two blue trucks WITHOUT identifiers must NOT be merged as the same physical vehicle
    f1 = {
        "frame_id": "FRM-U1",
        "timestamp": "2026-12-03T09:00:00",
        "camera_id": "CAM-GATE-01",
        "location": "Main Gate",
        "description": "[SIMULATED] A blue truck with an obscured license plate passes Main Gate.",
        "event_classification": "vehicle_entry",
        "confidence": 0.88,
        "is_simulated": True,
    }
    t1 = {
        "frame_id": "FRM-U1",
        "timestamp": "2026-12-03T09:00:00",
        "camera_id": "CAM-GATE-01",
        "location": "Main Gate",
        "altitude_m": 22.0,
        "latitude": 12.9718,
        "longitude": 77.5941,
    }
    f2 = {
        "frame_id": "FRM-U2",
        "timestamp": "2026-12-03T11:00:00",
        "camera_id": "CAM-GATE-02",
        "location": "North Gate",
        "description": "[SIMULATED] A blue truck without visible plate drives past North Gate.",
        "event_classification": "vehicle_entry",
        "confidence": 0.87,
        "is_simulated": True,
    }
    t2 = {
        "frame_id": "FRM-U2",
        "timestamp": "2026-12-03T11:00:00",
        "camera_id": "CAM-GATE-02",
        "location": "North Gate",
        "altitude_m": 24.0,
        "latitude": 12.9724,
        "longitude": 77.5943,
    }

    engine.process_packet(f1, t1)
    r2 = engine.process_packet(f2, t2)
    assert r2["event"]["event_type"] != "repeated_vehicle_entry"
    assert "cannot assume it is the same physical vehicle" in r2["event"]["uncertainty_notes"].lower()
    assert repo.search_repeated_vehicle_observations(min_sightings=2) == []

    # Now two sightings WITH matching plate MUST be correlated as repeated_vehicle_entry
    f3 = dict(f1, frame_id="FRM-C1", description="[SIMULATED] A blue truck with plate KA-04-MN-8821 enters Main Gate.")
    t3 = dict(t1, frame_id="FRM-C1")
    f4 = dict(f2, frame_id="FRM-C2", description="[SIMULATED] A blue truck with plate KA-04-MN-8821 arrives at North Gate.")
    t4 = dict(t2, frame_id="FRM-C2")

    engine.process_packet(f3, t3)
    r4 = engine.process_packet(f4, t4)
    assert r4["event"]["event_type"] == "repeated_vehicle_entry"
    assert r4["event"]["related_identifier"] == "KA-04-MN-8821"
    repeated = repo.search_repeated_vehicle_observations(min_sightings=2)
    assert len(repeated) == 1
    assert repeated[0]["identifier"] == "KA-04-MN-8821"
    assert repeated[0]["sighting_count"] == 2


def test_full_patrol_ingestion_into_sqlite(
    engine: ContextReasoningEngine,
    repo: SkyGuardRepository,
) -> None:
    packets = generate_simulated_patrol()
    results = engine.ingest_patrol(packets)
    assert len(results) == len(packets)

    counts = repo.get_table_counts()
    assert counts["frames"] == len(packets)
    assert counts["telemetry"] == len(packets)
    assert counts["events"] == len(packets)
    assert counts["detections"] > 20

    truck_frames = repo.search_frames_by_object_type("truck")
    assert any("blue truck" in f["description"].lower() for f in truck_frames)

    repeated = repo.search_repeated_vehicle_observations(min_sightings=2)
    identifiers = {r["identifier"] for r in repeated}
    assert {"KA-04-MN-8821", "DLV-204"}.issubset(identifiers)


def test_idempotent_reingestion_and_association_levels(
    engine: ContextReasoningEngine,
    repo: SkyGuardRepository,
) -> None:
    packets = generate_simulated_patrol(limit=4)
    engine.ingest_patrol(packets)
    counts_first = repo.get_table_counts()

    # Re-ingesting the same frames must NOT create duplicate detections or events
    engine.reset_context()
    engine.ingest_patrol(packets)
    counts_second = repo.get_table_counts()
    assert counts_second == counts_first

    # Verify explicit association_level annotation on loitering frame FRM-003
    frm3_events = repo.get_events_for_frame("FRM-003")
    assert len(frm3_events) == 1
    assert "[Association: repeated_observation]" in (frm3_events[0]["inference_notes"] or "")


def test_ford_f150_pickup_and_multi_person_guard_intruder(
    engine: ContextReasoningEngine,
    repo: SkyGuardRepository,
) -> None:
    from engine.alert_engine import SecurityAlertEngine

    dets_f150 = engine.detector.detect(
        frame_id="FRM-F1",
        timestamp="2026-12-03T12:00:00",
        location="Garage",
        description="Blue Ford F150 spotted at garage, 12:00.",
    )
    assert len(dets_f150) == 1
    assert dets_f150[0]["object_type"] == "truck"
    assert dets_f150[0]["color"] == "blue"
    assert dets_f150[0]["object_label"] == "blue Ford F150"
    assert dets_f150[0]["attributes"]["model"] == "Ford F150"

    # Guard + intruder co-occurring inside restricted zone must NOT be suppressed as staff-only
    frame_sec = {
        "frame_id": "FRM-GI1",
        "timestamp": "2026-12-03T23:40:00",
        "camera_id": "CAM-SEC-02",
        "location": "Fuel Depot",
        "description": "[SIMULATED] A security guard spotted an intruder near Fuel Depot perimeter.",
        "event_classification": "suspicious",
        "confidence": 0.92,
    }
    tel_sec = {
        "frame_id": "FRM-GI1",
        "timestamp": "2026-12-03T23:40:00",
        "drone_id": "SKYGUARD-DRONE-01",
        "camera_id": "CAM-SEC-02",
        "location": "Fuel Depot",
        "altitude_m": 21.0,
        "latitude": 12.9708,
        "longitude": 77.5939,
        "battery_pct": 88.0,
        "heading_deg": 90.0,
        "speed_mps": 0.5,
        "flight_mode": "HOVER_INSPECT",
    }
    processed = engine.process_packet(frame_sec, tel_sec)
    alert_engine = SecurityAlertEngine(repository=repo)
    alerts = alert_engine.evaluate(processed)
    assert any(a["severity"] == "Critical" and a["rule_name"] == "restricted_zone_entry" for a in alerts)
