"""Central configuration for SkyGuard AI.

All runtime paths, security rule thresholds, and optional LLM environment
settings live here so components share a single source of truth.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "skyguard.db"


def get_db_path() -> Path:
    """Return the configured SQLite database path."""
    override = os.getenv("SKYGUARD_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


@dataclass(frozen=True)
class AlertRuleSpec:
    """Declarative specification for a configurable security alert rule."""

    rule_name: str
    enabled: bool
    default_severity: str  # Critical, High, Medium, Low, Informational
    cooldown_minutes: int
    recommended_action: str


@dataclass(frozen=True)
class SecurityConfig:
    """Configurable thresholds for detection, tracking, and security alerts."""

    # Night hours in 24-hour local time (22:00 to 05:59)
    night_start_hour: int = 22
    night_end_hour: int = 6

    # Property zones with distinct security policies
    restricted_zones: tuple[str, ...] = (
        "Server Annex",
        "Fuel Depot",
        "Rooftop Helipad",
        "Restricted Perimeter West",
    )
    gate_zones: tuple[str, ...] = (
        "Main Gate",
        "North Gate",
    )

    # Multi-frame thresholds, durations, and deduplication windows
    loitering_frame_threshold: int = 2
    loitering_min_duration_seconds: int = 180  # 3 minutes
    loitering_window_seconds: int = 1200       # 20 minutes
    repeated_vehicle_threshold: int = 2
    alert_cooldown_minutes: int = 30

    # Configurable suspicious cues for frame-description & context analysis
    suspicious_keywords: tuple[str, ...] = (
        "obscured",
        "unreadable",
        "headlights off",
        "flashlight",
        "climbed",
        "scaling",
        "crouched",
        "forced entry",
    )
    emergency_keywords: tuple[str, ...] = (
        "emergency",
        "smoke",
        "sparks",
        "fire",
        "beacon flashing",
        "medical",
    )

    # Declarative alert rule definitions (modifiable without touching engine code)
    rules: dict[str, AlertRuleSpec] = field(
        default_factory=lambda: {
            "midnight_loitering": AlertRuleSpec(
                rule_name="midnight_loitering",
                enabled=True,
                default_severity="Critical",
                cooldown_minutes=30,
                recommended_action=(
                    "Dispatch on-site guard to verify the gate perimeter, "
                    "issue an audio warning if safe, and inspect gate access logs."
                ),
            ),
            "restricted_zone_entry": AlertRuleSpec(
                rule_name="restricted_zone_entry",
                enabled=True,
                default_severity="Critical",
                cooldown_minutes=30,
                recommended_action=(
                    "Trigger immediate security response, verify authorization "
                    "for the restricted zone, and lock down adjacent access doors."
                ),
            ),
            "emergency_activity": AlertRuleSpec(
                rule_name="emergency_activity",
                enabled=True,
                default_severity="Critical",
                cooldown_minutes=30,
                recommended_action=(
                    "Alert facility emergency response / fire safety team immediately, "
                    "maintain drone safe-standoff hover, and evacuate nearby personnel."
                ),
            ),
            "suspicious_activity": AlertRuleSpec(
                rule_name="suspicious_activity",
                enabled=True,
                default_severity="High",
                cooldown_minutes=30,
                recommended_action=(
                    "Keep drone on targeted observation, cross-check nearby camera "
                    "feeds, and assign security operator review."
                ),
            ),
            "night_activity": AlertRuleSpec(
                rule_name="night_activity",
                enabled=True,
                default_severity="Medium",
                cooldown_minutes=30,
                recommended_action=(
                    "Log after-hours presence, verify against night shift/visitor schedule, "
                    "and monitor subsequent patrol frames."
                ),
            ),
            "repeated_vehicle_observation": AlertRuleSpec(
                rule_name="repeated_vehicle_observation",
                enabled=True,
                default_severity="Informational",
                cooldown_minutes=60,
                recommended_action=(
                    "Review gate entry logs to confirm whether repeated visits match "
                    "authorized fleet/delivery schedules."
                ),
            ),
        }
    )


@dataclass(frozen=True)
class ThemePalette:
    """Industrial Graphite + Tactical Olive + Signal Lime aerospace SOC palette."""

    # Core tactical surface & accent tokens
    bg_primary: str = "#171B17"
    bg_secondary: str = "#202720"
    bg_elevated: str = "#293229"
    border_tactical: str = "#3A4539"
    accent_lime: str = "#C5F36A"
    accent_amber: str = "#D68A43"
    text_primary: str = "#F0F1E8"
    text_muted: str = "#A5B09E"
    status_normal: str = "#91D6A2"
    status_warning: str = "#D68A43"
    status_critical: str = "#FF625C"

    # Backward-compatible attribute aliases referenced across existing modules
    background_navy: str = "#171B17"
    surface_charcoal: str = "#202720"
    card_slate: str = "#293229"
    border_subtle: str = "#3A4539"
    accent_cyan: str = "#C5F36A"


def _get_env_or_secret(key: str, default: str | None = None) -> str | None:
    """Read configuration from environment variables or optional Streamlit secrets."""
    val = os.getenv(key)
    if val:
        return val
    try:
        import streamlit as st

        secret_val = st.secrets.get(key)
        if secret_val:
            return str(secret_val)
    except Exception:
        pass
    return default


@dataclass(frozen=True)
class LLMConfig:
    """Optional LLM configuration loaded strictly from environment variables or secrets."""

    openai_api_key: str | None = field(default_factory=lambda: _get_env_or_secret("OPENAI_API_KEY"))
    gemini_api_key: str | None = field(default_factory=lambda: _get_env_or_secret("GEMINI_API_KEY"))
    openai_model: str = field(
        default_factory=lambda: _get_env_or_secret("SKYGUARD_OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini"
    )
    gemini_model: str = field(
        default_factory=lambda: _get_env_or_secret("SKYGUARD_GEMINI_MODEL", "gemini-2.0-flash") or "gemini-2.0-flash"
    )

    @property
    def has_provider(self) -> bool:
        """Return True if at least one optional LLM API key is configured."""
        return bool(self.openai_api_key or self.gemini_api_key)


SECURITY_CONFIG = SecurityConfig()
THEME = ThemePalette()
LLM_CONFIG = LLMConfig()
