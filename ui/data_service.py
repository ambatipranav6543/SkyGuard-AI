"""Shared database, simulation, and assistant lifecycle helpers for Streamlit."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from agents.security_assistant import SkyGuardAssistant
from config import get_db_path
from database.repository import SkyGuardRepository
from engine.alert_engine import SecurityAlertEngine, run_patrol_pipeline
from engine.context_tracker import ContextReasoningEngine
from simulator.drone_simulator import generate_simulated_patrol


@st.cache_resource(show_spinner=False)
def _cached_repository(db_path_str: str) -> SkyGuardRepository:
    """Create and cache one repository instance per database file path."""
    return SkyGuardRepository(db_path=Path(db_path_str))


def get_repository(db_path: str | Path | None = None) -> SkyGuardRepository:
    """Return the active SkyGuardRepository without duplicate initialization."""
    resolved = str(Path(db_path) if db_path is not None else get_db_path())
    return _cached_repository(resolved)


def initialize_demo_data_safely(repo: SkyGuardRepository) -> bool:
    """Load the 32-frame simulated patrol ONCE if the database is empty.

    Returns True if demo records were newly inserted, False otherwise.
    """
    if not st.session_state.get("allow_auto_seed", True):
        return False

    counts = repo.get_table_counts()
    if counts["frames"] > 0:
        st.session_state["patrol_cursor"] = max(
            st.session_state.get("patrol_cursor", 0),
            counts["frames"],
        )
        return False

    packets = generate_simulated_patrol()
    run_patrol_pipeline(packets, repo)
    st.session_state["patrol_cursor"] = len(packets)
    return True


def reload_full_demo_patrol(repo: SkyGuardRepository) -> int:
    """Clear current data and ingest the complete 32-frame simulated patrol."""
    repo.clear_all_data()
    packets = generate_simulated_patrol()
    result = run_patrol_pipeline(packets, repo)
    st.session_state["allow_auto_seed"] = True
    st.session_state["patrol_cursor"] = result["processed_count"]
    st.session_state["patrol_running"] = False
    reset_live_engines()
    return result["processed_count"]


def clear_database_for_empty_state(repo: SkyGuardRepository) -> None:
    """Clear SQLite tables and disable auto-seed so empty-state behavior can be inspected."""
    repo.clear_all_data()
    st.session_state["allow_auto_seed"] = False
    st.session_state["patrol_cursor"] = 0
    st.session_state["patrol_running"] = False
    reset_live_engines()


def reset_live_engines() -> None:
    """Reset in-session incremental patrol engines and assistant context."""
    for key in ("live_context_engine", "live_alert_engine"):
        if key in st.session_state:
            del st.session_state[key]
    if "assistant" in st.session_state:
        st.session_state["assistant"].reset_context()


def step_live_patrol(repo: SkyGuardRepository, count: int = 1) -> list[dict[str, Any]]:
    """Process the next `count` simulated frames into SQLite incrementally."""
    packets = generate_simulated_patrol()
    cursor = int(st.session_state.get("patrol_cursor", repo.get_table_counts()["frames"]))
    if cursor >= len(packets):
        st.session_state["patrol_running"] = False
        return []

    if "live_context_engine" not in st.session_state:
        st.session_state["live_context_engine"] = ContextReasoningEngine(repository=repo)
    if "live_alert_engine" not in st.session_state:
        st.session_state["live_alert_engine"] = SecurityAlertEngine(repository=repo)

    ctx_engine: ContextReasoningEngine = st.session_state["live_context_engine"]
    alert_engine: SecurityAlertEngine = st.session_state["live_alert_engine"]

    processed_batch: list[dict[str, Any]] = []
    end_idx = min(cursor + count, len(packets))
    for idx in range(cursor, end_idx):
        pkt = packets[idx]
        processed = ctx_engine.process_packet(pkt["frame"], pkt["telemetry"])
        alerts = alert_engine.evaluate(processed)
        processed["alerts"] = alerts
        processed_batch.append(processed)

    st.session_state["patrol_cursor"] = end_idx
    if end_idx >= len(packets):
        st.session_state["patrol_running"] = False
    return processed_batch


def get_assistant(repo: SkyGuardRepository) -> SkyGuardAssistant:
    """Return a session-scoped SkyGuardAssistant bound to the active repository."""
    if (
        "assistant" not in st.session_state
        or str(st.session_state["assistant"].repo.db_path) != str(repo.db_path)
    ):
        st.session_state["assistant"] = SkyGuardAssistant(repository=repo)
    return st.session_state["assistant"]
