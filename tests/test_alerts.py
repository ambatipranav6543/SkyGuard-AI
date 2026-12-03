"""Automated unit tests for Phase 4: SkyGuard AI Security Alert Engine."""

from __future__ import annotations

from pathlib import Path

import pytest

from config import SecurityConfig
from database.repository import SkyGuardRepository
from engine.alert_engine import SecurityAlertEngine, run_patrol_pipeline
from engine.context_tracker import ContextReasoningEngine
from simulator.drone_simulator import generate_simulated_patrol


@pytest.fixture()
def repo(tmp_path: Path) -> SkyGuardRepository:
    return SkyGuardRepository(db_path=tmp_path / "test_alerts.db")


def _make_packet(
    frame_id: str,
    timestamp: str,
    location: str,
    description: str,
    classification: str = "normal_activity",
    confidence: float = 0.92,
) -> dict:
    return {
        "frame": {
            "frame_id": frame_id,
            "timestamp": timestamp,
            "camera_id": "CAM-TEST-01",
            "location": location,
            "description": description,
            "event_classification": classification,
            "confidence": confidence,
            "is_simulated": True,
        },
        "telemetry": {
            "frame_id": frame_id,
            "timestamp": timestamp,
            "camera_id": "CAM-TEST-01",
            "location": location,
            "altitude_m": 22.0,
            "latitude": 12.9718,
            "longitude": 77.5941,
        },
    }


def _assert_valid_alert_fields(alert: dict) -> None:
    for field_name in (
        "alert_id",
        "timestamp",
        "location",
        "severity",
        "description",
        "rule_name",
        "supporting_frame_ids",
        "recommended_action",
    ):
        assert alert.get(field_name), f"Missing required alert field: {field_name}"
    assert alert["severity"] in {"Critical", "High", "Medium", "Low", "Informational"}


def test_midnight_loitering_alert_and_configurable_threshold(tmp_path: Path) -> None:
    # Default config: loitering_min_duration_seconds = 180 (3 minutes)
    repo_default = SkyGuardRepository(db_path=tmp_path / "default_loiter.db")
    packets = [
        _make_packet(
            "FRM-L1",
            "2026-12-03T00:12:00",
            "Main Gate",
            "[SIMULATED] One person in a dark hoodie standing stationary near Main Gate.",
        ),
        _make_packet(
            "FRM-L2",
            "2026-12-03T00:16:00",
            "Main Gate",
            "[SIMULATED] Same Main Gate: person in a dark hoodie still lingering near the gate.",
        ),
    ]
    res = run_patrol_pipeline(packets, repo_default)
    loiter_alerts = [a for a in res["alerts"] if a["rule_name"] == "midnight_loitering"]
    assert len(loiter_alerts) == 1
    alert = loiter_alerts[0]
    _assert_valid_alert_fields(alert)
    assert alert["severity"] == "Critical"
    assert alert["location"] == "Main Gate"
    assert alert["supporting_frame_ids"] == ["FRM-L1", "FRM-L2"]

    # Custom config without modifying engine code: raise threshold to 600s (10 minutes)
    repo_strict = SkyGuardRepository(db_path=tmp_path / "strict_loiter.db")
    strict_cfg = SecurityConfig(loitering_min_duration_seconds=600)
    res_strict = run_patrol_pipeline(packets, repo_strict, config=strict_cfg)
    assert [a for a in res_strict["alerts"] if a["rule_name"] == "midnight_loitering"] == []


def test_restricted_area_entry_person_and_vehicle(repo: SkyGuardRepository) -> None:
    packets = [
        _make_packet(
            "FRM-R1",
            "2026-12-03T02:30:00",
            "Server Annex",
            "[SIMULATED] One person in a black jacket detected inside Server Annex restricted zone.",
        ),
        _make_packet(
            "FRM-R2",
            "2026-12-03T11:00:00",
            "Fuel Depot",
            "[SIMULATED] A grey car enters Fuel Depot restricted perimeter without escort.",
        ),
        # Authorized staff post-shutdown inspection must NOT trigger restricted intrusion
        _make_packet(
            "FRM-R3",
            "2026-12-03T16:15:00",
            "Fuel Depot",
            "[SIMULATED] Two facility technicians in reflective gear inspecting the generator after hazard shutdown.",
        ),
    ]
    res = run_patrol_pipeline(packets, repo)
    restricted_alerts = [a for a in res["alerts"] if a["rule_name"] == "restricted_zone_entry"]
    assert len(restricted_alerts) == 2

    by_loc = {a["location"]: a for a in restricted_alerts}
    assert by_loc["Server Annex"]["severity"] == "Critical"
    assert by_loc["Server Annex"]["supporting_frame_ids"] == ["FRM-R1"]
    assert by_loc["Fuel Depot"]["severity"] == "High"
    assert by_loc["Fuel Depot"]["supporting_frame_ids"] == ["FRM-R2"]


def test_normal_activity_without_false_alerts(repo: SkyGuardRepository) -> None:
    normal_packets = [
        _make_packet(
            "FRM-N1",
            "2026-12-03T06:20:00",
            "Main Gate",
            "[SIMULATED] Morning security guard in a yellow high-visibility vest inspecting Main Gate booth.",
        ),
        _make_packet(
            "FRM-N2",
            "2026-12-03T08:15:00",
            "Parking Lot East",
            "[SIMULATED] Two employees walking across Parking Lot East alongside a parked grey car.",
        ),
        _make_packet(
            "FRM-N3",
            "2026-12-03T10:50:00",
            "Server Annex",
            "[SIMULATED] External perimeter of Server Annex clear; no personnel nearby.",
        ),
        _make_packet(
            "FRM-N4",
            "2026-12-03T19:30:00",
            "Loading Dock South",
            "[SIMULATED] Evening lockup check at Loading Dock South; no vehicles or personnel detected.",
        ),
    ]
    res = run_patrol_pipeline(normal_packets, repo)
    assert res["alerts"] == []


def test_repeated_vehicle_observations_confirmed_and_unverified(tmp_path: Path) -> None:
    # 1. Confirmed identifier match
    repo_id = SkyGuardRepository(db_path=tmp_path / "repeat_id.db")
    packets_id = [
        _make_packet(
            "FRM-V1",
            "2026-12-03T07:45:00",
            "Main Gate",
            "[SIMULATED] A blue truck with plate KA-04-MN-8821 arrives at Main Gate.",
        ),
        _make_packet(
            "FRM-V2",
            "2026-12-03T09:10:00",
            "Loading Dock South",
            "[SIMULATED] The blue truck with plate KA-04-MN-8821 arrives at Loading Dock South.",
        ),
    ]
    res_id = run_patrol_pipeline(packets_id, repo_id)
    assert len(res_id["alerts"]) == 1
    a_id = res_id["alerts"][0]
    assert a_id["rule_name"] == "repeated_vehicle_observation"
    assert a_id["severity"] == "Informational"
    assert "KA-04-MN-8821" in a_id["description"]
    assert a_id["supporting_frame_ids"] == ["FRM-V1", "FRM-V2"]

    # 2. Attribute-only match without plate -> Informational & explicitly NOT claiming physical identity
    repo_attr = SkyGuardRepository(db_path=tmp_path / "repeat_attr.db")
    packets_attr = [
        _make_packet(
            "FRM-VA1",
            "2026-12-03T09:00:00",
            "Main Gate",
            "[SIMULATED] A blue truck with an obscured license plate passes Main Gate.",
        ),
        _make_packet(
            "FRM-VA2",
            "2026-12-03T10:30:00",
            "North Gate",
            "[SIMULATED] A blue truck without visible plate approaches North Gate.",
        ),
    ]
    res_attr = run_patrol_pipeline(packets_attr, repo_attr)
    repeat_alerts = [a for a in res_attr["alerts"] if a["rule_name"] == "repeated_vehicle_observation"]
    assert len(repeat_alerts) == 1
    assert repeat_alerts[0]["severity"] == "Informational"
    assert "not confirmed" in repeat_alerts[0]["description"].lower()
    assert repeat_alerts[0]["supporting_frame_ids"] == ["FRM-VA1", "FRM-VA2"]


def test_duplicate_alert_prevention_cooldown_and_resolved_reopen(repo: SkyGuardRepository) -> None:
    ctx_engine = ContextReasoningEngine(repository=repo)
    alert_engine = SecurityAlertEngine(repository=repo)

    # Frame 1 & 2 -> creates single midnight_loitering alert
    p1 = _make_packet(
        "FRM-D1",
        "2026-12-03T00:10:00",
        "Main Gate",
        "[SIMULATED] One person in a dark hoodie standing near Main Gate.",
    )
    p2 = _make_packet(
        "FRM-D2",
        "2026-12-03T00:14:00",
        "Main Gate",
        "[SIMULATED] Person in a dark hoodie still lingering near Main Gate.",
    )
    p3 = _make_packet(
        "FRM-D3",
        "2026-12-03T00:18:00",
        "Main Gate",
        "[SIMULATED] Person in a dark hoodie still pacing near Main Gate.",
    )

    for pkt in (p1, p2, p3):
        processed = ctx_engine.process_packet(pkt["frame"], pkt["telemetry"])
        alert_engine.evaluate(processed)

    loiter_alerts = [a for a in repo.list_alerts() if a["rule_name"] == "midnight_loitering"]
    assert len(loiter_alerts) == 1
    first_alert_id = loiter_alerts[0]["alert_id"]
    assert repo.get_supporting_frames_for_alert(first_alert_id) == ["FRM-D1", "FRM-D2", "FRM-D3"]

    # Resolve the incident, then observe another frame -> MUST allow a new alert
    assert repo.update_alert_status(first_alert_id, "resolved") is True
    p4 = _make_packet(
        "FRM-D4",
        "2026-12-03T00:22:00",
        "Main Gate",
        "[SIMULATED] Person in a dark hoodie returned and standing near Main Gate.",
    )
    processed_4 = ctx_engine.process_packet(p4["frame"], p4["telemetry"])
    alert_engine.evaluate(processed_4)

    loiter_alerts_after_resolve = [a for a in repo.list_alerts() if a["rule_name"] == "midnight_loitering"]
    assert len(loiter_alerts_after_resolve) == 2

    # Advance past 30-minute cooldown while second alert is still open -> MUST allow a 3rd alert
    p5 = _make_packet(
        "FRM-D5",
        "2026-12-03T01:05:00",
        "Main Gate",
        "[SIMULATED] Another person loitering near Main Gate after cooldown.",
    )
    processed_5 = ctx_engine.process_packet(p5["frame"], p5["telemetry"])
    # Ensure recent sightings include p5 + one more frame after cooldown
    p6 = _make_packet(
        "FRM-D6",
        "2026-12-03T01:09:00",
        "Main Gate",
        "[SIMULATED] Person still loitering near Main Gate.",
    )
    processed_6 = ctx_engine.process_packet(p6["frame"], p6["telemetry"])
    alert_engine.evaluate(processed_5)
    alert_engine.evaluate(processed_6)

    loiter_alerts_after_cooldown = [a for a in repo.list_alerts() if a["rule_name"] == "midnight_loitering"]
    assert len(loiter_alerts_after_cooldown) == 3


def test_alert_evidence_frame_linking_and_severity_levels(repo: SkyGuardRepository) -> None:
    packets = [
        # Critical: Emergency
        _make_packet(
            "FRM-S1",
            "2026-12-03T15:40:00",
            "Fuel Depot",
            "[SIMULATED] EMERGENCY: Visible smoke plume and sparks near Fuel Depot.",
        ),
        # High: Night suspicious activity at non-restricted zone
        _make_packet(
            "FRM-S2",
            "2026-12-03T22:05:00",
            "Parking Lot East",
            "[SIMULATED] A black car with headlights off and obscured plate idles in Parking Lot East.",
        ),
        # Medium: Night activity (person) at non-restricted zone
        _make_packet(
            "FRM-S3",
            "2026-12-03T23:30:00",
            "Parking Lot East",
            "[SIMULATED] One person walking across Parking Lot East late at night.",
        ),
        # Low: Routine after-hours vehicle with visible plate at gate
        _make_packet(
            "FRM-S4",
            "2026-12-03T22:15:00",
            "Main Gate",
            "[SIMULATED] A white car with plate KA-01-ZZ-9012 idles briefly outside Main Gate.",
        ),
        # Informational: Repeated vehicle with plate
        _make_packet(
            "FRM-S5",
            "2026-12-03T08:00:00",
            "Main Gate",
            "[SIMULATED] A blue truck with plate KA-04-MN-8821 enters Main Gate.",
        ),
        _make_packet(
            "FRM-S6",
            "2026-12-03T08:30:00",
            "Loading Dock South",
            "[SIMULATED] The blue truck with plate KA-04-MN-8821 parks at Loading Dock South.",
        ),
    ]
    run_patrol_pipeline(packets, repo)

    breakdown = repo.get_alert_severity_breakdown()
    assert breakdown["Critical"] >= 1
    assert breakdown["High"] >= 1
    assert breakdown["Medium"] >= 1
    assert breakdown["Low"] >= 1
    assert breakdown["Informational"] >= 1

    # Verify supporting frame linking in alert_frames table for every stored alert
    for alert in repo.list_alerts():
        _assert_valid_alert_fields(alert)
        linked_ids = repo.get_supporting_frames_for_alert(alert["alert_id"])
        assert linked_ids == alert["supporting_frame_ids"]
        linked_records = repo.get_supporting_frame_records_for_alert(alert["alert_id"])
        assert [r["frame_id"] for r in linked_records] == linked_ids


def test_full_32_frame_simulated_patrol_with_alerts(repo: SkyGuardRepository) -> None:
    packets = generate_simulated_patrol()
    result = run_patrol_pipeline(packets, repo)

    assert result["processed_count"] == len(packets)
    alerts = result["alerts"]
    assert len(alerts) >= 6

    rule_names = {a["rule_name"] for a in alerts}
    assert {
        "midnight_loitering",
        "restricted_zone_entry",
        "emergency_activity",
        "repeated_vehicle_observation",
    }.issubset(rule_names)
