"""Automated tests for Phase 5: SkyGuard AI Agentic Security Assistant."""

from __future__ import annotations

from pathlib import Path

import pytest

from agents.security_assistant import SkyGuardAssistant
from config import LLMConfig
from database.repository import SkyGuardRepository
from engine.alert_engine import run_patrol_pipeline
from simulator.drone_simulator import generate_simulated_patrol


@pytest.fixture()
def populated_repo(tmp_path: Path) -> SkyGuardRepository:
    repo = SkyGuardRepository(db_path=tmp_path / "assistant_populated.db")
    packets = generate_simulated_patrol()
    run_patrol_pipeline(packets, repo)
    return repo


@pytest.fixture()
def empty_repo(tmp_path: Path) -> SkyGuardRepository:
    return SkyGuardRepository(db_path=tmp_path / "assistant_empty.db")


def _offline_assistant(repo: SkyGuardRepository) -> SkyGuardAssistant:
    return SkyGuardAssistant(
        repository=repo,
        llm_config=LLMConfig(openai_api_key=None, gemini_api_key=None),
    )


def test_object_and_person_count_queries(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    res_all = assistant.ask("What objects were detected?")
    expected_total = populated_repo.get_analytics_summary()["total_objects"]
    assert str(expected_total) in res_all.answer
    assert res_all.supporting_frame_ids
    assert res_all.timestamps
    assert res_all.locations

    res_people = assistant.ask("How many people were observed?")
    expected_person_events = populated_repo.get_analytics_summary()["person_count"]
    assert str(expected_person_events) in res_people.answer
    assert res_people.supporting_frame_ids
    assert res_people.mode == "local_deterministic"


def test_vehicle_and_truck_queries_with_evidence(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    res_trucks = assistant.ask("Show all truck events.")
    db_trucks = populated_repo.list_detections(object_type="truck")
    assert str(len(db_trucks)) in res_trucks.answer
    expected_truck_frames = {d["frame_id"] for d in db_trucks}
    assert set(res_trucks.supporting_frame_ids) == expected_truck_frames
    assert "FRM-009" in res_trucks.supporting_frame_ids

    res_repeat = assistant.ask("What vehicles were observed multiple times?")
    assert "KA-04-MN-8821" in "\n".join(res_repeat.evidence)
    assert "DLV-204" in "\n".join(res_repeat.evidence)
    assert "unconfirmed" in res_repeat.confidence_or_uncertainty.lower()

    res_top_truck_loc = assistant.ask("Which location had the most truck observations?")
    assert "North Gate" in res_top_truck_loc.answer
    assert "3 of 6" in res_top_truck_loc.answer
    assert set(res_top_truck_loc.supporting_frame_ids) == expected_truck_frames


def test_midnight_and_critical_alerts_and_explanation(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    res_midnight = assistant.ask("Were there any midnight alerts?")
    assert "yes" in res_midnight.answer.lower()
    assert "Main Gate" in res_midnight.locations
    assert "FRM-002" in res_midnight.supporting_frame_ids

    res_critical = assistant.ask("Which alerts are critical?")
    db_critical = populated_repo.list_alerts(severity="Critical")
    assert str(len(db_critical)) in res_critical.answer
    assert res_critical.supporting_frame_ids

    # Contextual follow-up: why was this alert generated?
    res_why = assistant.ask("Why was this alert generated?")
    assert "ALT-" in res_why.answer
    assert res_why.supporting_frame_ids
    assert res_why.recommendation


def test_location_and_hotspot_queries(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    res_gate = assistant.ask("What happened near the main gate?")
    assert "Main Gate" in res_gate.locations
    assert "FRM-002" in res_gate.supporting_frame_ids
    assert res_gate.timestamps

    res_hotspot = assistant.ask("Which location had the most suspicious activity?")
    assert res_hotspot.locations
    assert res_hotspot.supporting_frame_ids
    assert "risk score" in res_hotspot.answer.lower()


def test_follow_up_conversation_context(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    # Turn 1
    t1 = assistant.ask("Show truck events.")
    assert t1.supporting_frame_ids

    # Turn 2 follow-up: "Which location?"
    t2 = assistant.ask("Which location?")
    assert "Main Gate" in t2.answer
    assert "Loading Dock South" in t2.answer
    assert "North Gate" in t2.answer
    assert set(t2.supporting_frame_ids) == set(t1.supporting_frame_ids)

    # Turn 3 follow-up: "Which frames?"
    t3 = assistant.ask("Which frames?")
    assert set(t3.supporting_frame_ids) == set(t1.supporting_frame_ids)


def test_monitoring_summary_and_markdown_format(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)
    res = assistant.ask("Summarize the monitoring session.")
    md = res.format_markdown()

    assert "32 simulated drone frame(s)" in res.answer
    assert "**Direct Answer:**" in md
    assert "**Verified Database Evidence:**" in md
    assert "**Supporting Frame IDs:**" in md
    assert "**Confidence / Uncertainty:**" in md
    assert "**Recommended Action:**" in md


def test_empty_database_no_fabrication(empty_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(empty_repo)

    for q in (
        "What objects were detected?",
        "Show all truck events.",
        "Were there any midnight alerts?",
        "What happened near the main gate?",
        "Summarize the monitoring session.",
    ):
        res = assistant.ask(q)
        assert "no monitoring records" in res.answer.lower()
        assert res.supporting_frame_ids == []
        assert res.evidence == []
        assert res.timestamps == []
        assert res.locations == []


def test_unknown_question_no_fabricated_results(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    res = assistant.ask("What is the current weather in Tokyo and who won the World Cup?")
    assert "cannot answer" in res.answer.lower()
    assert res.supporting_frame_ids == []
    assert res.evidence == []
    assert res.tool_used == "none"
    assert "no data fabricated" in res.confidence_or_uncertainty.lower()


def test_multi_location_vehicles_time_window_and_investigation(
    populated_repo: SkyGuardRepository,
) -> None:
    assistant = _offline_assistant(populated_repo)

    res_multi = assistant.ask("Which vehicles appeared at multiple locations?")
    assert "KA-04-MN-8821" in res_multi.answer
    assert "DLV-204" in res_multi.answer
    assert res_multi.supporting_frame_ids

    res_window = assistant.ask("What happened between 10 PM and midnight?")
    assert "FRM-029" in res_window.supporting_frame_ids
    assert "FRM-032" in res_window.supporting_frame_ids
    assert res_window.locations

    res_inv = assistant.ask("Which areas require further investigation?")
    assert res_inv.locations
    assert res_inv.supporting_frame_ids

    res_ev = assistant.ask("What evidence supports alert ALT-0002?")
    assert "ALT-0002" in res_ev.answer
    assert {"FRM-002", "FRM-003", "FRM-004"}.issubset(set(res_ev.supporting_frame_ids))


def test_three_turn_contextual_followup_chain(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)

    t1 = assistant.ask("Show all truck events.")
    assert "6" in t1.answer

    t2 = assistant.ask("Which location had the most?")
    assert "North Gate" in t2.answer
    assert "3" in t2.answer

    # North Gate had 0 critical alerts (only Main Gate/Server Annex/Fuel Depot/Restricted Perimeter West did)
    t3 = assistant.ask("Were there any critical alerts there?")
    assert "no critical alerts" in t3.answer.lower()
    assert "north gate" in t3.answer.lower()

    # Now switch context to Main Gate and ask the same contextual follow-up
    assistant.ask("What happened at Main Gate?")
    t4 = assistant.ask("Were there any critical alerts there?")
    assert "main gate" in "\n".join(t4.locations).lower()
    assert "ALT-0002" in "\n".join(t4.evidence) or "ALT-0017" in "\n".join(t4.evidence)


def test_standardized_reusable_tools(populated_repo: SkyGuardRepository) -> None:
    assistant = _offline_assistant(populated_repo)
    tools = assistant.tools

    assert len(tools.search_frames(object_type="truck")) == 6
    assert len(tools.search_detections(object_type="truck", color="blue")) == 4
    assert len(tools.search_events(location="Server Annex")) >= 1
    assert len(tools.search_alerts(severity="Critical")) >= 1
    assert tools.get_location_activity("Main Gate")["frame_count"] >= 1
    assert len(tools.get_vehicle_history(multi_location_only=True)["vehicles"]) == 2
    assert len(tools.get_telemetry(frame_id="FRM-009")) == 1
    ev = tools.get_alert_evidence("ALT-0002")
    assert ev["alert"] is not None
    assert len(ev["telemetry"]) == len(ev["frames"])
