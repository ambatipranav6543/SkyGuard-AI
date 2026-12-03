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
