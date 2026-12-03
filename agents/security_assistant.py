"""Grounded Agentic AI Security Assistant for SkyGuard AI.

Architecture:
1. Intent Identification   -> Maps user question + session context to an intent.
2. Tool Selection          -> Picks a controlled, parameterized SQLite tool.
3. Evidence Retrieval      -> Queries real frames, detections, events, alerts.
4. Response & Context      -> Builds structured, citation-backed responses and
                              updates ConversationContext for follow-up turns.
5. Optional LLM Synthesis  -> Uses OPENAI_API_KEY or GEMINI_API_KEY if present,
                              strictly separating Verified Evidence from AI notes.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import requests

from agents.tools import SecurityDataTools
from config import LLM_CONFIG, SECURITY_CONFIG, LLMConfig, SecurityConfig
from database.repository import SkyGuardRepository

_ALERT_ID_RE = re.compile(r"\b(ALT-\d+)\b", re.IGNORECASE)
_TIME_TOKEN_RE = re.compile(
    r"\b(midnight|noon|\d{1,2}(?::\d{2})?\s*(?:am|pm)|\d{1,2}:\d{2})\b",
    re.IGNORECASE,
)
_COLORS = ("blue", "white", "black", "silver", "grey", "gray", "red", "green", "yellow")

_KNOWN_LOCATION_ALIASES: dict[str, str] = {
    "main gate": "Main Gate",
    "north gate": "North Gate",
    "parking lot east": "Parking Lot East",
    "parking lot": "Parking Lot East",
    "loading dock south": "Loading Dock South",
    "loading dock": "Loading Dock South",
    "server annex": "Server Annex",
    "fuel depot": "Fuel Depot",
    "restricted perimeter west": "Restricted Perimeter West",
    "restricted perimeter": "Restricted Perimeter West",
    "drone dock pad": "Drone Dock Pad",
    "drone dock": "Drone Dock Pad",
    "garage": "Garage",
}


@dataclass
class ConversationContext:
    """Tracks session memory across turns for grounded follow-up questions."""

    last_intent: str | None = None
    last_tool: str | None = None
    last_object_type: str | None = None
    last_location: str | None = None
    last_alert_id: str | None = None
    last_records: list[dict[str, Any]] = field(default_factory=list)
    last_frame_ids: list[str] = field(default_factory=list)
    last_timestamps: list[str] = field(default_factory=list)
    last_locations: list[str] = field(default_factory=list)
    turns: list[dict[str, str]] = field(default_factory=list)

    def clear(self) -> None:
        self.last_intent = None
        self.last_tool = None
        self.last_object_type = None
        self.last_location = None
        self.last_alert_id = None
        self.last_records.clear()
        self.last_frame_ids.clear()
        self.last_timestamps.clear()
        self.last_locations.clear()
        self.turns.clear()


@dataclass
class AssistantResponse:
    """Structured, evidence-grounded response returned by SkyGuardAssistant."""

    answer: str
    evidence: list[str]
    timestamps: list[str]
    locations: list[str]
    supporting_frame_ids: list[str]
    confidence_or_uncertainty: str
    recommendation: str
    tool_used: str
    mode: str = "local_deterministic"
    ai_interpretation: str | None = None

    def format_markdown(self) -> str:
        """Render the structured response with clear evidence vs. AI separation."""
        lines = [f"**Direct Answer:** {self.answer}"]

        if self.evidence:
            lines.append("\n**Verified Database Evidence:**")
            for item in self.evidence[:8]:
                lines.append(f"- {item}")

        ts_text = ", ".join(self.timestamps[:6]) if self.timestamps else "None recorded"
        if len(self.timestamps) > 6:
            ts_text += f" (+{len(self.timestamps) - 6} more)"
        loc_text = ", ".join(self.locations) if self.locations else "None recorded"
        frame_text = ", ".join(self.supporting_frame_ids[:12]) if self.supporting_frame_ids else "None"
        if len(self.supporting_frame_ids) > 12:
            frame_text += f" (+{len(self.supporting_frame_ids) - 12} more)"

        lines.append(f"\n**Timestamps:** {ts_text}")
        lines.append(f"**Locations:** {loc_text}")
        lines.append(f"**Supporting Frame IDs:** {frame_text}")
        lines.append(f"**Confidence / Uncertainty:** {self.confidence_or_uncertainty}")
        lines.append(f"**Recommended Action:** {self.recommendation}")

        if self.ai_interpretation:
            lines.append(f"\n**AI-Generated Interpretation (Optional LLM):** {self.ai_interpretation}")

        lines.append(f"\n*Tool executed: `{self.tool_used}` | Mode: `{self.mode}`*")
        return "\n".join(lines)


class SkyGuardAssistant:
    """SQLite-grounded Agentic Security Analyst with local fallback and optional LLM."""

    def __init__(
        self,
        repository: SkyGuardRepository,
        config: SecurityConfig = SECURITY_CONFIG,
        llm_config: LLMConfig = LLM_CONFIG,
    ) -> None:
        self.repo = repository
        self.config = config
        self.llm_config = llm_config
        self.tools = SecurityDataTools(repository=repository, config=config)
        self.context = ConversationContext()

    def reset_context(self) -> None:
        """Reset multi-turn conversation memory."""
        self.context.clear()

    def ask(self, question: str) -> AssistantResponse:
        """Process a user question end-to-end using verified SQLite evidence."""
        cleaned = question.strip()
        if not cleaned:
            return AssistantResponse(
                answer="Please enter a security monitoring question.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="No query provided.",
                recommendation="Ask about detected objects, alerts, locations, or a session summary.",
                tool_used="none",
            )

        intent, entities = self._identify_intent(cleaned)
        response = self._execute_intent(cleaned, intent, entities)

        if self.llm_config.has_provider and response.supporting_frame_ids:
            ai_note = self._optional_llm_interpret(cleaned, response)
            if ai_note:
                response.ai_interpretation = ai_note
                response.mode = "llm_enhanced"

        self.context.turns.append({"user": cleaned, "assistant": response.answer})
        return response

    # ------------------------------------------------------------------
    # Stage 1: Intent Identification
    # ------------------------------------------------------------------
    def _extract_location(self, q: str) -> str | None:
        for alias, canonical in _KNOWN_LOCATION_ALIASES.items():
            if alias in q:
                return canonical
        for frame in self.repo.list_frames(limit=200):
            loc = frame["location"]
            if loc.lower() in q:
                return loc
        return None

    @staticmethod
    def _parse_clock_token(token: str, is_end: bool = False) -> str | None:
        tok = token.strip().lower()
        if tok == "midnight":
            return "23:59:59" if is_end else "00:00:00"
        if tok == "noon":
            return "12:00:00"
        ampm_match = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$", tok)
        if ampm_match:
            hr = int(ampm_match.group(1))
            mn = int(ampm_match.group(2) or 0)
            mer = ampm_match.group(3)
            if mer == "pm" and hr != 12:
                hr += 12
            elif mer == "am" and hr == 12:
                hr = 0
            return f"{hr:02d}:{mn:02d}:00"
        hhmm_match = re.match(r"^(\d{1,2}):(\d{2})$", tok)
        if hhmm_match:
            hr = int(hhmm_match.group(1))
            mn = int(hhmm_match.group(2))
            if 0 <= hr <= 23 and 0 <= mn <= 59:
                return f"{hr:02d}:{mn:02d}:00"
        return None

    def _identify_intent(self, question: str) -> tuple[str, dict[str, Any]]:
        q = question.lower().strip()
        entities: dict[str, Any] = {}

        # Explicit alert ID lookup
        alert_match = _ALERT_ID_RE.search(question)
        if alert_match:
            entities["alert_id"] = alert_match.group(1).upper()
            return "explain_alert", entities

        if any(
            p in q
            for p in (
                "require further investigation",
                "need investigation",
                "needs investigation",
                "investigate first",
                "areas require",
            )
        ):
            return "investigation_areas", entities

        if any(p in q for p in ("most suspicious", "highest risk", "most alerts", "busiest location", "worst location")):
            return "location_hotspot", entities

        # Multi-location vehicle correlation
        if any(
            p in q
            for p in (
                "multiple locations",
                "different locations",
                "more than one location",
                "across locations",
                "across zones",
            )
        ) and any(v in q for v in ("vehicle", "car", "truck", "van")):
            return "multi_location_vehicles", entities

        # Time-range queries such as "between 10 PM and midnight"
        if any(p in q for p in ("between ", "from ")) and (" and " in q or " to " in q):
            tokens = _TIME_TOKEN_RE.findall(q)
            if len(tokens) >= 2:
                start_clock = self._parse_clock_token(tokens[0], is_end=False)
                end_clock = self._parse_clock_token(tokens[1], is_end=True)
                if start_clock and end_clock:
                    entities["start_clock"] = start_clock
                    entities["end_clock"] = end_clock
                    entities["window_label"] = f"{tokens[0]} to {tokens[1]}"
                    return "time_window_query", entities

        # Check object types (trucks, cars, delivery vans, people, vehicles)
        for c in _COLORS:
            if re.search(rf"\b{c}\b", q):
                entities["color"] = "grey" if c == "gray" else c
                break

        detected_obj: str | None = None
        if "delivery van" in q:
            detected_obj = "delivery_van"
        elif "truck" in q:
            detected_obj = "truck"
        elif re.search(r"\bcars?\b", q):
            detected_obj = "car"
        elif any(w in q for w in ("people", "person", "pedestrian", "how many entered", "intruder")):
            detected_obj = "person"
        elif "vehicle" in q:
            detected_obj = "vehicle"

        if detected_obj and any(p in q for p in ("which location", "what location", "where")) and any(
            m in q for m in ("most", "highest", "top", "mainly")
        ):
            entities["object_type"] = detected_obj
            return "object_location_ranking", entities

        # Contextual location reference ("there", "that location", "that zone")
        loc_ref_used = any(p in q for p in ("there", "that location", "that zone", "at that gate"))
        explicit_loc = self._extract_location(q)
        target_loc = explicit_loc or (self.context.last_location if loc_ref_used else None)

        # Follow-up intent detection when session context exists (short contextual queries)
        if self.context.last_intent is not None:
            if any(p in q for p in ("which location", "what location", "where", "which zone")) and len(q.split()) <= 7:
                entities["rank_top"] = any(m in q for m in ("most", "highest", "top"))
                return "followup_location", entities
            if any(p in q for p in ("what time", "when did", "which timestamp")) and len(q.split()) <= 6:
                return "followup_time", entities
            if any(p in q for p in ("which frame", "what frame", "supporting frame", "show frames")) and len(q.split()) <= 6:
                return "followup_frames", entities
            if (
                q in {"why", "why?", "explain", "tell me more"}
                or "why was this alert" in q
                or "why did that alert" in q
                or "evidence supports this alert" in q
                or "supports this alert" in q
            ):
                return "followup_why", entities

        if any(
            p in q
            for p in (
                "why was this alert",
                "why was that alert",
                "why did this alert",
                "explain alert",
                "evidence supports this alert",
                "supports this alert",
            )
        ):
            return "explain_alert", entities

        if "critical" in q and "alert" in q:
            if target_loc:
                entities["location"] = target_loc
            return "critical_alerts", entities

        if any(p in q for p in ("midnight", "night alert", "after-hours alert", "nighttime alert")):
            entities["midnight_only"] = "midnight" in q
            return "midnight_alerts", entities

        if any(p in q for p in ("multiple times", "repeated", "more than once", "seen twice", "recurring vehicle")):
            return "repeated_vehicles", entities

        if any(p in q for p in ("summarize", "summary", "overview", "monitoring session", "today's drone", "daily report")):
            return "monitoring_summary", entities

        if detected_obj is not None:
            entities["object_type"] = detected_obj
            return "object_type_query", entities

        if any(p in q for p in ("what objects", "objects were detected", "all detections", "detected today")):
            return "all_objects", entities

        if "alert" in q and target_loc:
            entities["location"] = target_loc
            return "all_alerts", entities

        if target_loc:
            entities["location"] = target_loc
            return "location_query", entities

        if "alert" in q:
            return "all_alerts", entities

        return "unknown", entities

    # ------------------------------------------------------------------
    # Stage 2 & 3: Tool Selection, Execution & Grounded Response
    # ------------------------------------------------------------------
    def _execute_intent(
        self,
        question: str,
        intent: str,
        entities: dict[str, Any],
    ) -> AssistantResponse:
        # Handle unknown questions honestly before querying monitoring data
        if intent == "unknown":
            return AssistantResponse(
                answer=(
                    "I cannot answer that question from SkyGuard AI's security database. "
                    "I only answer questions grounded in recorded drone frames, detections, "
                    "telemetry, events, and security alerts."
                ),
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Out-of-scope or unsupported query; no data fabricated.",
                recommendation=(
                    "Try asking: 'What objects were detected?', 'Show all truck events', "
                    "'Were there any midnight alerts?', 'What happened near the Main Gate?', "
                    "or 'Summarize the monitoring session'."
                ),
                tool_used="none",
            )

        # Check empty database first for all monitoring intents
        counts = self.repo.get_table_counts()
        if counts["frames"] == 0 and counts["alerts"] == 0:
            return AssistantResponse(
                answer="No monitoring records exist in the SQLite database yet (0 frames, 0 detections, 0 alerts).",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Empty database: verified 0 rows across all tables; nothing fabricated.",
                recommendation="Run or load the simulated drone patrol before querying security activity.",
                tool_used="get_table_counts",
            )

        # Follow-up intents grounded in previous tool results
        if intent == "followup_location":
            return self._handle_followup_location(rank_top=entities.get("rank_top", False))
        if intent == "followup_time":
            return self._handle_followup_time()
        if intent == "followup_frames":
            return self._handle_followup_frames()
        if intent == "followup_why":
            return self._handle_explain_alert(entities.get("alert_id") or self.context.last_alert_id)

        if intent == "all_objects":
            return self._handle_all_objects()
        if intent == "object_type_query":
            return self._handle_object_type(entities["object_type"], entities.get("color"))
        if intent == "object_location_ranking":
            return self._handle_object_location_ranking(entities["object_type"], entities.get("color"))
        if intent == "midnight_alerts":
            return self._handle_midnight_alerts(entities.get("midnight_only", True))
        if intent == "critical_alerts":
            return self._handle_alerts_by_severity("Critical", location=entities.get("location"))
        if intent == "all_alerts":
            return self._handle_alerts_by_severity(None, location=entities.get("location"))
        if intent == "explain_alert":
            return self._handle_explain_alert(entities.get("alert_id") or self.context.last_alert_id)
        if intent == "location_query":
            return self._handle_location_query(entities["location"])
        if intent == "location_hotspot":
            return self._handle_location_hotspot()
        if intent == "investigation_areas":
            return self._handle_investigation_areas()
        if intent == "multi_location_vehicles":
            return self._handle_multi_location_vehicles()
        if intent == "time_window_query":
            return self._handle_time_window_query(
                entities["start_clock"],
                entities["end_clock"],
                entities["window_label"],
            )
        if intent == "repeated_vehicles":
            return self._handle_repeated_vehicles()
        if intent == "monitoring_summary":
            return self._handle_monitoring_summary()

        return self._handle_monitoring_summary()

    # ------------------------------------------------------------------
    # Handlers for each grounded tool
    # ------------------------------------------------------------------
    def _handle_all_objects(self) -> AssistantResponse:
        data = self.tools.get_object_summary()
        if data["total_detections"] == 0:
            return AssistantResponse(
                answer="Frames are stored in the database, but 0 objects were detected.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified 0 rows in detections table.",
                recommendation="Inspect individual frame descriptions in Frame Explorer.",
                tool_used="SecurityDataTools.get_object_summary",
            )

        breakdown = ", ".join(f"{obj} ({cnt})" for obj, cnt in data["counts_by_type"].items())
        evidence = [
            f"{d['frame_id']} | {d['timestamp']} | {d['location']} | {d['object_label']} (conf {d['confidence']:.2f})"
            for d in data["records"][:8]
        ]

        self._update_context(
            intent="all_objects",
            tool="get_object_summary",
            records=data["records"],
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        return AssistantResponse(
            answer=f"A total of {data['total_detections']} object detection(s) were recorded across {len(data['frame_ids'])} frame(s): {breakdown}.",
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="Verified from simulated frame observations saved in SQLite detections table.",
            recommendation="Filter specific object types (e.g., 'Show all truck events') to inspect details.",
            tool_used="SecurityDataTools.get_object_summary",
        )

    def _handle_object_type(self, object_type: str, color: str | None) -> AssistantResponse:
        data = self.tools.query_detections_by_type(object_type, color=color)
        label = f"{color} {object_type}".strip() if color else object_type

        if data["detection_count"] == 0:
            return AssistantResponse(
                answer=f"No '{label}' detections were found in the SQLite database.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty=f"Verified 0 matching rows for object_type='{object_type}'.",
                recommendation="Check Event Logs or ask 'What objects were detected?' to see recorded classes.",
                tool_used="SecurityDataTools.query_detections_by_type",
            )

        evidence = [
            f"{d['frame_id']} | {d['timestamp']} | {d['location']} | {d['object_label']}"
            + (f" [ID: {d['identifier']}]" if d.get("identifier") else " [no visible ID]")
            for d in data["records"]
        ]

        if object_type == "person":
            answer = (
                f"Found {data['detection_count']} person detection event(s) "
                f"(estimated {data['estimated_total_individuals']} individual observation(s) total) "
                f"across {len(data['frame_ids'])} frame(s)."
            )
        else:
            answer = (
                f"Found {data['detection_count']} '{label}' observation(s) across "
                f"{len(data['frame_ids'])} frame(s)."
            )

        self._update_context(
            intent="object_type_query",
            tool="query_detections_by_type",
            object_type=object_type,
            records=data["records"],
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        has_unidentified = any(not d.get("identifier") for d in data["records"]) and object_type != "person"
        uncertainty = (
            "Some vehicle sightings lacked a visible license plate/fleet ID; physical identity is only confirmed where an ID is shown."
            if has_unidentified
            else "Verified directly from SQLite detections and frames tables."
        )

        return AssistantResponse(
            answer=answer,
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty=uncertainty,
            recommendation="Ask 'Which location?' or 'What vehicles were observed multiple times?' for deeper breakdown.",
            tool_used="SecurityDataTools.query_detections_by_type",
        )

    def _handle_object_location_ranking(self, object_type: str, color: str | None) -> AssistantResponse:
        data = self.tools.query_detections_by_type(object_type, color=color)
        label = f"{color} {object_type}".strip() if color else object_type

        if data["detection_count"] == 0:
            return AssistantResponse(
                answer=f"No '{label}' observations were found in the SQLite database.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty=f"Verified 0 matching rows for object_type='{object_type}'.",
                recommendation="Ask 'What objects were detected?' to view recorded classes.",
                tool_used="SecurityDataTools.query_detections_by_type",
            )

        loc_counts = Counter(r["location"] for r in data["records"] if r.get("location"))
        ranked = loc_counts.most_common()
        top_count = ranked[0][1]
        top_locs = [loc for loc, cnt in ranked if cnt == top_count]
        breakdown = ", ".join(f"{loc} ({cnt})" for loc, cnt in ranked)

        if len(top_locs) == 1:
            answer = (
                f"{top_locs[0]} had the most '{label}' observations "
                f"({top_count} of {data['detection_count']}): {breakdown}."
            )
        else:
            answer = (
                f"{' and '.join(top_locs)} tied for the most '{label}' observations "
                f"({top_count} each out of {data['detection_count']}): {breakdown}."
            )

        evidence = [
            f"{loc}: {cnt} {label} observation(s) — frames: "
            + ", ".join(
                dict.fromkeys(r["frame_id"] for r in data["records"] if r.get("location") == loc)
            )
            for loc, cnt in ranked
        ]

        self._update_context(
            intent="object_location_ranking",
            tool="query_detections_by_type",
            object_type=object_type,
            location=top_locs[0],
            records=data["records"],
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=[loc for loc, _ in ranked],
        )

        return AssistantResponse(
            answer=answer,
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=[loc for loc, _ in ranked],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="Location counts computed directly from SQLite detections rows.",
            recommendation=f"Ask 'What happened near {top_locs[0]}?' to inspect full activity in that zone.",
            tool_used="SecurityDataTools.query_detections_by_type",
        )

    def _handle_midnight_alerts(self, midnight_only: bool) -> AssistantResponse:
        data = self.tools.query_midnight_alerts(include_all_night_hours=not midnight_only)
        if data["alert_count"] == 0:
            return AssistantResponse(
                answer="No midnight or night-hours security alerts were found in the database.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified 0 matching night/midnight rows in alerts table.",
                recommendation="Continue standard night patrol schedule.",
                tool_used="SecurityDataTools.query_midnight_alerts",
            )

        alerts = data["records"]
        evidence = [
            f"{a['alert_id']} [{a['severity']}] | {a['timestamp']} | {a['location']} | {a['title']} (Frames: {', '.join(a['supporting_frame_ids'])})"
            for a in alerts
        ]

        self._update_context(
            intent="midnight_alerts",
            tool="query_midnight_alerts",
            alert_id=alerts[0]["alert_id"],
            records=alerts,
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        return AssistantResponse(
            answer=f"Yes, {data['alert_count']} midnight/night-hours security alert(s) were recorded.",
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="Verified directly from SQLite alerts and alert_frames tables.",
            recommendation=alerts[0]["recommended_action"],
            tool_used="SecurityDataTools.query_midnight_alerts",
        )

    def _handle_alerts_by_severity(
        self,
        severity: str | None,
        location: str | None = None,
    ) -> AssistantResponse:
        if location:
            alerts = self.tools.search_alerts(severity=severity, location=location)
            frame_ids: list[str] = []
            for a in alerts:
                for fid in a.get("supporting_frame_ids", []):
                    if fid not in frame_ids:
                        frame_ids.append(fid)
            data = {
                "alert_count": len(alerts),
                "records": alerts,
                "frame_ids": frame_ids,
                "locations": [location] if alerts else [],
                "timestamps": [a["timestamp"] for a in alerts],
            }
        else:
            data = self.tools.query_alerts(severity=severity)

        label = severity if severity else "security"
        loc_suffix = f" at {location}" if location else ""
        if data["alert_count"] == 0:
            return AssistantResponse(
                answer=f"No {label.lower()} alerts were found{loc_suffix} in the database.",
                evidence=[],
                timestamps=[],
                locations=[location] if location else [],
                supporting_frame_ids=[],
                confidence_or_uncertainty=f"Verified 0 matching alerts{loc_suffix} in SQLite.",
                recommendation="No escalation needed for this filter.",
                tool_used="SecurityDataTools.search_alerts",
            )

        alerts = data["records"]
        evidence = [
            f"{a['alert_id']} [{a['severity']} | {a['status']}] | {a['timestamp']} | {a['location']} | {a['title']} (Frames: {', '.join(a['supporting_frame_ids'])})"
            for a in alerts
        ]

        self._update_context(
            intent="critical_alerts" if severity == "Critical" else "all_alerts",
            tool="search_alerts",
            alert_id=alerts[0]["alert_id"],
            location=location or alerts[0]["location"],
            records=alerts,
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        return AssistantResponse(
            answer=f"Found {data['alert_count']} {label.lower()} alert(s){loc_suffix} in SQLite.",
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="Alert severities and frame links verified from SQLite alerts & alert_frames.",
            recommendation=f"Ask 'Why was {alerts[0]['alert_id']} generated?' to inspect the triggering rule and evidence.",
            tool_used="SecurityDataTools.search_alerts",
        )

    def _handle_explain_alert(self, alert_id: str | None) -> AssistantResponse:
        if alert_id is None:
            latest = self.repo.list_alerts(limit=1)
            if not latest:
                return AssistantResponse(
                    answer="There are no alerts in the database to explain.",
                    evidence=[],
                    timestamps=[],
                    locations=[],
                    supporting_frame_ids=[],
                    confidence_or_uncertainty="Verified 0 rows in alerts table.",
                    recommendation="Ingest patrol frames through the alert engine first.",
                    tool_used="SecurityDataTools.query_alerts",
                )
            alert_id = latest[0]["alert_id"]

        data = self.tools.query_alerts(alert_id=alert_id)
        if data["alert_count"] == 0:
            return AssistantResponse(
                answer=f"Alert '{alert_id}' was not found in the database.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified alert_id lookup returned 0 rows.",
                recommendation="Check Security Alerts page for valid alert IDs.",
                tool_used="SecurityDataTools.query_alerts",
            )

        alert = data["records"][0]
        evidence = [
            f"Alert {alert['alert_id']} | Rule: {alert['rule_name']} | Severity: {alert['severity']} | Status: {alert['status']}",
            f"Trigger reason: {alert['reason']}",
        ]
        for frame in data["evidence_frames"]:
            evidence.append(f"Supporting frame {frame['frame_id']} ({frame['timestamp']}): {frame['description']}")

        self._update_context(
            intent="explain_alert",
            tool="query_alerts",
            alert_id=alert["alert_id"],
            location=alert["location"],
            records=data["records"],
            frame_ids=data["frame_ids"],
            timestamps=[alert["timestamp"]],
            locations=[alert["location"]],
        )

        return AssistantResponse(
            answer=f"Alert {alert['alert_id']} ('{alert['title']}') fired because: {alert['reason']}",
            evidence=evidence,
            timestamps=[alert["timestamp"]],
            locations=[alert["location"]],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="Verified directly against alerts, alert_frames, and frames tables.",
            recommendation=alert["recommended_action"],
            tool_used="SecurityDataTools.query_alerts",
        )

    def _handle_location_query(self, location: str) -> AssistantResponse:
        data = self.tools.query_location_activity(location)
        if data["frame_count"] == 0:
            return AssistantResponse(
                answer=f"No monitoring frames or events were recorded at '{location}'.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty=f"Verified 0 matching frames for location '{location}'.",
                recommendation="Verify location name in Event Logs or Frame Explorer.",
                tool_used="SecurityDataTools.query_location_activity",
            )

        evidence = [
            f"{ev['frame_id']} | {ev['timestamp']} | {ev['event_type']} [{ev['severity']}]: {ev['summary']}"
            for ev in data["events"]
        ]
        for alert in data["alerts"]:
            evidence.append(
                f"Alert {alert['alert_id']} [{alert['severity']}]: {alert['title']} (Frames: {', '.join(alert['supporting_frame_ids'])})"
            )

        self._update_context(
            intent="location_query",
            tool="query_location_activity",
            location=data["location"],
            records=data["events"],
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=[data["location"]],
        )

        return AssistantResponse(
            answer=(
                f"At {data['location']}, {data['frame_count']} frame(s), {len(data['detections'])} object detection(s), "
                f"and {len(data['alerts'])} alert(s) were recorded."
            ),
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=[data["location"]],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="All counts and summaries are grounded in SQLite frames, events, and alerts.",
            recommendation=(
                data["alerts"][0]["recommended_action"]
                if data["alerts"]
                else f"No alerts triggered at {data['location']}; continue routine patrol."
            ),
            tool_used="SecurityDataTools.query_location_activity",
        )

    def _handle_location_hotspot(self) -> AssistantResponse:
        data = self.tools.get_most_suspicious_location()
        top = data["top_location"]
        if top is None:
            return AssistantResponse(
                answer="No suspicious activity or alerts have been recorded at any location.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified 0 suspicious events/alerts across all zones.",
                recommendation="Continue standard perimeter patrols.",
                tool_used="SecurityDataTools.get_most_suspicious_location",
            )

        evidence = [
            f"{item['location']}: risk_score={item['risk_score']}, alerts={item['alert_count']}, frames={', '.join(item['frame_ids'])}"
            for item in data["ranked_locations"]
        ]

        self._update_context(
            intent="location_hotspot",
            tool="get_most_suspicious_location",
            location=top["location"],
            records=data["ranked_locations"],
            frame_ids=top["frame_ids"],
            timestamps=top["timestamps"],
            locations=[item["location"] for item in data["ranked_locations"]],
        )

        return AssistantResponse(
            answer=(
                f"{top['location']} had the highest suspicious activity "
                f"(risk score {top['risk_score']} across {top['alert_count']} alert(s))."
            ),
            evidence=evidence,
            timestamps=top["timestamps"],
            locations=[item["location"] for item in data["ranked_locations"]],
            supporting_frame_ids=top["frame_ids"],
            confidence_or_uncertainty="Risk ranking is computed directly from SQLite alert severities and non-normal events.",
            recommendation=f"Prioritize camera calibration and patrol coverage around {top['location']}.",
            tool_used="SecurityDataTools.get_most_suspicious_location",
        )

    def _handle_repeated_vehicles(self) -> AssistantResponse:
        data = self.tools.query_repeated_vehicles()
        confirmed = data["confirmed_repeated_vehicles"]
        unverified = data["unverified_lookalike_alerts"]

        if not confirmed and not unverified:
            return AssistantResponse(
                answer="No repeated vehicle sightings were found in the SQLite database.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified 0 repeated vehicle identifiers and 0 lookalike alerts.",
                recommendation="Continue logging plate/fleet IDs during gate entries.",
                tool_used="SecurityDataTools.query_repeated_vehicles",
            )

        evidence: list[str] = []
        for item in confirmed:
            evidence.append(
                f"Confirmed ID {item['identifier']}: seen {item['sighting_count']} times "
                f"at {', '.join(item['locations'])} (Frames: {', '.join(item['frame_ids'])})"
            )
        for alert in unverified:
            evidence.append(
                f"Unverified lookalike ({alert['alert_id']}): {alert['description']} "
                f"(Frames: {', '.join(alert['supporting_frame_ids'])})"
            )

        self._update_context(
            intent="repeated_vehicles",
            tool="query_repeated_vehicles",
            object_type="vehicle",
            records=confirmed,
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        return AssistantResponse(
            answer=(
                f"Confirmed {len(confirmed)} vehicle(s) observed multiple times by verified plate/fleet ID"
                + (
                    f", plus {len(unverified)} unverified lookalike observation(s) where plate was missing."
                    if unverified
                    else "."
                )
            ),
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty=(
                "Physical identity is confirmed ONLY for vehicles with matching plate/fleet IDs; "
                "unidentified lookalikes are explicitly flagged as unconfirmed."
            ),
            recommendation="Cross-check confirmed repeated plates against authorized daily delivery manifests.",
            tool_used="SecurityDataTools.query_repeated_vehicles",
        )

    def _handle_monitoring_summary(self) -> AssistantResponse:
        data = self.tools.get_monitoring_summary()
        m = data["metrics"]
        sev = data["severity_breakdown"]
        time_range = (
            f"{data['time_range'][0]} to {data['time_range'][1]}"
            if data["time_range"]
            else "N/A"
        )

        evidence = [
            f"Patrol window: {time_range} | Zones covered: {len(data['locations_patrolled'])}",
            f"Objects: {m['total_objects']} total ({m['person_count']} person detections, {m['vehicle_count']} vehicle detections)",
            (
                "Alerts by severity: "
                f"Critical={sev['Critical']}, High={sev['High']}, Medium={sev['Medium']}, "
                f"Low={sev['Low']}, Informational={sev['Informational']}"
            ),
        ]
        for alert in data["critical_alerts"][:4]:
            evidence.append(
                f"Critical alert {alert['alert_id']} ({alert['timestamp']} @ {alert['location']}): {alert['title']}"
            )

        timestamps = list(data["time_range"]) if data["time_range"] else []
        self._update_context(
            intent="monitoring_summary",
            tool="get_monitoring_summary",
            records=data["all_alerts"],
            frame_ids=data["frame_ids"],
            timestamps=timestamps,
            locations=data["locations_patrolled"],
        )

        return AssistantResponse(
            answer=(
                f"Processed {m['total_frames']} simulated drone frame(s), logged {m['total_objects']} object detection(s), "
                f"and generated {sum(sev.values())} alert(s) including {sev['Critical']} Critical alert(s)."
            ),
            evidence=evidence,
            timestamps=timestamps,
            locations=data["locations_patrolled"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty="All statistics are computed from simulated observations stored in SQLite.",
            recommendation=(
                "Prioritize reviewing open Critical alerts in Security Alerts and verifying restricted-zone access."
                if sev["Critical"] > 0
                else "No critical alerts recorded; maintain routine patrol cadence."
            ),
            tool_used="SecurityDataTools.get_monitoring_summary",
        )

    def _handle_multi_location_vehicles(self) -> AssistantResponse:
        data = self.tools.get_vehicle_history(multi_location_only=True)
        vehicles = data["vehicles"]
        if not vehicles:
            return AssistantResponse(
                answer="No vehicles with verified identifiers were observed across multiple distinct locations.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty=(
                    "Only vehicles with verified plate/fleet IDs can be confirmed across locations; "
                    "unidentified lookalikes are intentionally excluded."
                ),
                recommendation="Check Event Logs for single-location or unverified vehicle sightings.",
                tool_used="SecurityDataTools.get_vehicle_history",
            )

        evidence = [
            f"ID {v['identifier']}: {v['location_count']} locations ({', '.join(v['locations'])}) "
            f"across {v['sighting_count']} sightings (Frames: {', '.join(v['frame_ids'])})"
            for v in vehicles
        ]

        self._update_context(
            intent="multi_location_vehicles",
            tool="get_vehicle_history",
            object_type="vehicle",
            location=vehicles[0]["locations"][0] if vehicles[0]["locations"] else None,
            records=vehicles,
            frame_ids=data["frame_ids"],
            timestamps=data["timestamps"],
            locations=data["locations"],
        )

        return AssistantResponse(
            answer=f"{len(vehicles)} verified vehicle(s) appeared at multiple property locations: "
            + ", ".join(f"{v['identifier']} ({' -> '.join(v['locations'])})" for v in vehicles)
            + ".",
            evidence=evidence,
            timestamps=data["timestamps"],
            locations=data["locations"],
            supporting_frame_ids=data["frame_ids"],
            confidence_or_uncertainty=(
                "Confirmed strictly via matching license plates/fleet IDs; unidentified vehicles are not assumed identical."
            ),
            recommendation="Verify multi-gate transits against authorized logistics schedules.",
            tool_used="SecurityDataTools.get_vehicle_history",
        )

    def _handle_time_window_query(
        self,
        start_clock: str,
        end_clock: str,
        window_label: str,
    ) -> AssistantResponse:
        frames = self.repo.list_frames(limit=500)
        date_prefix = frames[0]["timestamp"][:10] if frames else "2026-12-03"
        start_iso = f"{date_prefix}T{start_clock}"
        end_iso = f"{date_prefix}T{end_clock}"

        matched_frames = self.tools.search_frames(start_time=start_iso, end_time=end_iso)
        matched_events = self.tools.search_events(start_time=start_iso, end_time=end_iso)
        all_alerts = self.tools.search_alerts()
        matched_alerts = [a for a in all_alerts if start_iso <= a["timestamp"] <= end_iso]

        if not matched_frames and not matched_events and not matched_alerts:
            return AssistantResponse(
                answer=f"No frames, events, or alerts were recorded between {window_label} ({start_iso} to {end_iso}).",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty=f"Verified 0 rows in SQLite for {start_iso}..{end_iso}.",
                recommendation="Widen the query time window or ask for a full monitoring summary.",
                tool_used="SecurityDataTools.search_frames",
            )

        frame_ids = [f["frame_id"] for f in matched_frames]
        locations = list(dict.fromkeys(f["location"] for f in matched_frames))
        timestamps = [f["timestamp"] for f in matched_frames]

        evidence = [
            f"{ev['frame_id']} | {ev['timestamp']} | {ev['location']} | [{ev['severity']}] {ev['summary']}"
            for ev in matched_events
        ]
        for alert in matched_alerts:
            evidence.append(
                f"Alert {alert['alert_id']} [{alert['severity']}]: {alert['title']} (Frames: {', '.join(alert['supporting_frame_ids'])})"
            )

        self._update_context(
            intent="time_window_query",
            tool="search_frames",
            location=locations[0] if locations else None,
            alert_id=matched_alerts[0]["alert_id"] if matched_alerts else None,
            records=matched_events or matched_frames,
            frame_ids=frame_ids,
            timestamps=timestamps,
            locations=locations,
        )

        return AssistantResponse(
            answer=(
                f"Between {window_label}, SkyGuard AI recorded {len(matched_frames)} frame(s), "
                f"{len(matched_events)} event(s), and {len(matched_alerts)} alert(s)."
            ),
            evidence=evidence,
            timestamps=timestamps,
            locations=locations,
            supporting_frame_ids=frame_ids,
            confidence_or_uncertainty=f"Queried SQLite indexed timestamps for {start_iso} through {end_iso}.",
            recommendation=(
                matched_alerts[0]["recommended_action"]
                if matched_alerts
                else "No alerts triggered in that window; routine monitoring confirmed."
            ),
            tool_used="SecurityDataTools.search_frames",
        )

    def _handle_investigation_areas(self) -> AssistantResponse:
        data = self.tools.get_most_suspicious_location()
        ranked = data["ranked_locations"]
        open_alerts = self.tools.search_alerts(status="open")
        elevated = [r for r in ranked if r["risk_score"] > 0]

        if not elevated and not open_alerts:
            return AssistantResponse(
                answer="No property zones currently require elevated investigation.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Verified 0 open elevated alerts or suspicious events in SQLite.",
                recommendation="Maintain scheduled routine drone patrols.",
                tool_used="SecurityDataTools.get_most_suspicious_location",
            )

        evidence = [
            f"{item['location']}: risk_score={item['risk_score']}, alerts={item['alert_count']}, frames={', '.join(item['frame_ids'])}"
            for item in elevated[:5]
        ]
        all_fids: list[str] = []
        all_ts: list[str] = []
        for item in elevated:
            for fid in item["frame_ids"]:
                if fid not in all_fids:
                    all_fids.append(fid)
            all_ts.extend(item["timestamps"])

        top_zones = [item["location"] for item in elevated[:3]]
        self._update_context(
            intent="investigation_areas",
            tool="get_most_suspicious_location",
            location=top_zones[0] if top_zones else None,
            records=elevated,
            frame_ids=all_fids,
            timestamps=all_ts,
            locations=[item["location"] for item in elevated],
        )

        return AssistantResponse(
            answer=(
                f"{len(elevated)} area(s) warrant further investigation, led by: {', '.join(top_zones)}."
            ),
            evidence=evidence,
            timestamps=all_ts,
            locations=[item["location"] for item in elevated],
            supporting_frame_ids=all_fids,
            confidence_or_uncertainty="Prioritized directly from open SQLite alert severities and suspicious event scores.",
            recommendation=f"Inspect Security Alerts and dispatch perimeter checks starting with {top_zones[0]}.",
            tool_used="SecurityDataTools.get_most_suspicious_location",
        )

    # ------------------------------------------------------------------
    # Grounded Follow-Up Handlers
    # ------------------------------------------------------------------
    def _handle_followup_location(self, rank_top: bool = False) -> AssistantResponse:
        records = self.context.last_records
        if not records:
            return AssistantResponse(
                answer="No prior query records are available to break down by location.",
                evidence=[],
                timestamps=[],
                locations=[],
                supporting_frame_ids=[],
                confidence_or_uncertainty="Missing prior context; nothing fabricated.",
                recommendation="Ask a primary question first (e.g., 'Show all truck events').",
                tool_used="ConversationContext.followup_location",
            )

        loc_counts = Counter(r["location"] for r in records if r.get("location"))
        if not loc_counts:
            return AssistantResponse(
                answer="The previous records do not contain location fields.",
                evidence=[],
                timestamps=self.context.last_timestamps,
                locations=[],
                supporting_frame_ids=self.context.last_frame_ids,
                confidence_or_uncertainty="Verified from session context records.",
                recommendation="Try querying a specific zone directly.",
                tool_used="ConversationContext.followup_location",
            )

        ranked = loc_counts.most_common()
        top_loc, top_cnt = ranked[0]
        self.context.last_location = top_loc
        breakdown = ", ".join(f"{loc} ({cnt})" for loc, cnt in ranked)
        evidence = [
            f"{loc}: {cnt} record(s) — frames: {', '.join(dict.fromkeys(r['frame_id'] for r in records if r.get('location') == loc and r.get('frame_id')))}"
            for loc, cnt in ranked
        ]
        subj = self.context.last_object_type or "query"
        answer = (
            f"{top_loc} had the most {subj} observations ({top_cnt}): {breakdown}."
            if rank_top
            else f"Location breakdown for the previous {subj} results: {breakdown}."
        )
        return AssistantResponse(
            answer=answer,
            evidence=evidence,
            timestamps=self.context.last_timestamps,
            locations=[loc for loc, _ in ranked],
            supporting_frame_ids=self.context.last_frame_ids,
            confidence_or_uncertainty="Computed strictly from the SQLite rows retrieved in the prior turn.",
            recommendation=f"Ask 'Were there any critical alerts there?' or 'What happened near {top_loc}?'",
            tool_used="ConversationContext.followup_location",
        )

    def _handle_followup_time(self) -> AssistantResponse:
        timestamps = self.context.last_timestamps
        return AssistantResponse(
            answer=(
                f"Those records occurred at: {', '.join(timestamps[:6])}."
                if timestamps
                else "No timestamps were present in the previous query."
            ),
            evidence=[],
            timestamps=timestamps,
            locations=self.context.last_locations,
            supporting_frame_ids=self.context.last_frame_ids,
            confidence_or_uncertainty="Timestamps taken directly from prior SQLite results.",
            recommendation="Inspect Frame Explorer for frame-by-frame telemetry details.",
            tool_used="ConversationContext.followup_time",
        )

    def _handle_followup_frames(self) -> AssistantResponse:
        fids = self.context.last_frame_ids
        return AssistantResponse(
            answer=(
                f"Supporting frame IDs from the previous query: {', '.join(fids)}."
                if fids
                else "No supporting frame IDs were attached to the previous query."
            ),
            evidence=[],
            timestamps=self.context.last_timestamps,
            locations=self.context.last_locations,
            supporting_frame_ids=fids,
            confidence_or_uncertainty="Frame IDs retrieved directly from SQLite.",
            recommendation="Open Frame Explorer to view full telemetry and descriptions for these IDs.",
            tool_used="ConversationContext.followup_frames",
        )

    def _update_context(
        self,
        *,
        intent: str,
        tool: str,
        records: list[dict[str, Any]],
        frame_ids: list[str],
        timestamps: list[str],
        locations: list[str],
        object_type: str | None = None,
        location: str | None = None,
        alert_id: str | None = None,
    ) -> None:
        self.context.last_intent = intent
        self.context.last_tool = tool
        self.context.last_object_type = object_type
        self.context.last_location = location
        if alert_id is not None:
            self.context.last_alert_id = alert_id
        self.context.last_records = records
        self.context.last_frame_ids = frame_ids
        self.context.last_timestamps = timestamps
        self.context.last_locations = locations

    # ------------------------------------------------------------------
    # Stage 5: Optional LLM Interpretation (Env-Var Only, Non-Fabricating)
    # ------------------------------------------------------------------
    def _optional_llm_interpret(self, question: str, response: AssistantResponse) -> str | None:
        """Optionally summarize verified SQLite evidence via OpenAI or Gemini API."""
        payload = {
            "question": question,
            "verified_answer": response.answer,
            "verified_evidence": response.evidence[:6],
            "locations": response.locations,
            "supporting_frame_ids": response.supporting_frame_ids[:10],
        }
        system_prompt = (
            "You are SkyGuard AI, a security analyst. Provide a concise 2-sentence interpretation "
            "using ONLY the provided verified SQLite evidence. Never invent counts, frames, or events."
        )

        try:
            if self.llm_config.openai_api_key:
                res = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.llm_config.openai_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.llm_config.openai_model,
                        "temperature": 0.1,
                        "max_tokens": 140,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": json.dumps(payload)},
                        ],
                    },
                    timeout=8,
                )
                if res.ok:
                    return res.json()["choices"][0]["message"]["content"].strip()

            if self.llm_config.gemini_api_key:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{self.llm_config.gemini_model}:generateContent"
                )
                res = requests.post(
                    url,
                    headers={"x-goog-api-key": self.llm_config.gemini_api_key},
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": f"{system_prompt}\n\nEvidence:\n{json.dumps(payload)}"}
                                ]
                            }
                        ]
                    },
                    timeout=8,
                )
                if res.ok:
                    candidates = res.json().get("candidates", [])
                    if candidates:
                        return candidates[0]["content"]["parts"][0]["text"].strip()
        except Exception:
            return None

        return None
