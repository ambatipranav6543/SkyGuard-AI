"""Automated integration tests for the 8-page SkyGuard AI Streamlit dashboard."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database.repository import SkyGuardRepository

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

ALL_PAGES = (
    "Overview",
    "Live Monitoring",
    "Event Logs",
    "Security Alerts",
    "Frame Explorer",
    "AI Security Assistant",
    "Analytics",
    "System Health",
)


def _boot_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[AppTest, Path]:
    db_file = tmp_path / "dashboard_test.db"
    monkeypatch.setenv("SKYGUARD_DB_PATH", str(db_file))
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    return at, db_file


def test_app_boots_and_seeds_once_without_duplicates(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, db_file = _boot_app(monkeypatch, tmp_path)
    assert not at.exception

    repo = SkyGuardRepository(db_path=db_file)
    assert repo.get_table_counts()["frames"] == 32

    # Re-running the app must NOT duplicate demo rows
    at.run()
    assert not at.exception
    assert repo.get_table_counts()["frames"] == 32


def test_all_eight_pages_render_without_errors(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, _ = _boot_app(monkeypatch, tmp_path)
    assert not at.exception

    for page_name in ALL_PAGES:
        at.sidebar.radio("nav_page").set_value(page_name).run()
        assert not at.exception, f"Page '{page_name}' raised exception: {at.exception}"


def test_empty_database_state_across_pages(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, db_file = _boot_app(monkeypatch, tmp_path)
    # Click "Clear DB (Empty State)" in sidebar
    clear_btn = next(b for b in at.sidebar.button if b.label == "Clear DB (Empty State)")
    clear_btn.click().run()
    assert not at.exception

    repo = SkyGuardRepository(db_path=db_file)
    assert repo.get_table_counts()["frames"] == 0

    for page_name in ALL_PAGES:
        at.sidebar.radio("nav_page").set_value(page_name).run()
        assert not at.exception, f"Empty DB failed on '{page_name}': {at.exception}"


def test_live_monitoring_step_simulation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, db_file = _boot_app(monkeypatch, tmp_path)
    at.sidebar.radio("nav_page").set_value("Live Monitoring").run()
    assert not at.exception

    # Reset to Frame 0, then step +1 Frame twice
    reset_btn = next(b for b in at.button if b.label == "Reset to Frame 0")
    reset_btn.click().run()
    repo = SkyGuardRepository(db_path=db_file)
    assert repo.get_table_counts()["frames"] == 0

    step_btn = next(b for b in at.button if b.label == "Step +1 Frame")
    step_btn.click().run()
    assert not at.exception
    assert repo.get_table_counts()["frames"] == 1

    step_btn = next(b for b in at.button if b.label == "Step +1 Frame")
    step_btn.click().run()
    assert not at.exception
    assert repo.get_table_counts()["frames"] == 2


def test_ai_assistant_page_chat_integration(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, _ = _boot_app(monkeypatch, tmp_path)
    at.sidebar.radio("nav_page").set_value("AI Security Assistant").run()
    assert not at.exception

    at.chat_input[0].set_value("Show all truck events.").run()
    assert not at.exception
    assistant_msgs = [m for m in at.chat_message if m.name == "assistant"]
    assert assistant_msgs
    text = "\n".join(md.value for md in assistant_msgs[-1].markdown)
    assert "FRM-009" in text

    # Follow-up question in the UI chat
    at.chat_input[0].set_value("Which location?").run()
    assert not at.exception
    assistant_msgs = [m for m in at.chat_message if m.name == "assistant"]
    followup_text = "\n".join(md.value for md in assistant_msgs[-1].markdown)
    assert "Main Gate" in followup_text


def test_security_alerts_acknowledge_updates_sqlite(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, db_file = _boot_app(monkeypatch, tmp_path)
    at.sidebar.radio("nav_page").set_value("Security Alerts").run()
    assert not at.exception

    ack_btn = next(b for b in at.button if b.label == "Acknowledge")
    alert_id = ack_btn.key.replace("ack_", "")
    ack_btn.click().run()
    assert not at.exception

    repo = SkyGuardRepository(db_path=db_file)
    updated = repo.get_alert(alert_id)
    assert updated is not None
    assert updated["status"] == "acknowledged"


def test_redesigned_skyguard_identity_and_components(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, _ = _boot_app(monkeypatch, tmp_path)
    assert not at.exception

    sidebar_html = "\n".join(m.value for m in at.sidebar.markdown)
    main_html = "\n".join(m.value for m in at.markdown)
    assert "SKYGUARD" in sidebar_html
    assert "Autonomous Aerial Intelligence" in sidebar_html
    assert "POSTURE" in main_html
    assert "DRONE LINK" in main_html
    assert "Property Tactical Map &amp; Threat Overlay" in main_html
    assert "Zone-Level Threat Indicators" in main_html
    assert "Mission Timeline" in main_html

    at.sidebar.radio("nav_page").set_value("Analytics").run()
    assert not at.exception
    analytics_html = "\n".join(m.value for m in at.markdown)
    assert "Zone-Based Threat Heatmap" in analytics_html


def test_ai_intelligence_evidence_panel_and_frame_alerts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, _ = _boot_app(monkeypatch, tmp_path)
    at.sidebar.radio("nav_page").set_value("AI Security Assistant").run()
    assert not at.exception

    at.chat_input[0].set_value("Show all truck events.").run()
    assert not at.exception
    panel_html = "\n".join(m.value for m in at.markdown)
    assert "Evidence Panel" in panel_html
    assert "Supporting Frame References" in panel_html
    assert "Investigation History" in panel_html
    assert "FRM-009" in panel_html

    at.sidebar.radio("nav_page").set_value("Frame Explorer").run()
    assert not at.exception
    frame_html = "\n".join(m.value for m in at.markdown)
    assert "Related Security Alerts" in frame_html


def test_custom_simulated_frame_and_one_sentence_summary(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    at, db_file = _boot_app(monkeypatch, tmp_path)
    overview_html = "\n".join(m.value for m in at.markdown)
    assert "One-Sentence AI Executive Summary" in overview_html
    assert "Across 32 simulated patrol frame(s)" in overview_html

    at.sidebar.radio("nav_page").set_value("Live Monitoring").run()
    assert not at.exception
    preset_btn = next(b for b in at.button if b.label == "Preset: Blue Ford F150")
    preset_btn.click().run()
    proc_btn = next(b for b in at.button if b.label == "Process Custom Frame")
    proc_btn.click().run()
    assert not at.exception

    repo = SkyGuardRepository(db_path=db_file)
    assert repo.get_table_counts()["frames"] == 33
    frm33 = repo.get_frame("FRM-033")
    assert frm33 is not None
    assert "Ford F150" in frm33["description"]
    f150_dets = repo.get_detections_for_frame("FRM-033")
    assert any(d["object_label"] == "blue Ford F150" for d in f150_dets)
