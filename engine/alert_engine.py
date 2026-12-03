"""Configurable Security Alert Engine for SkyGuard AI.

Evaluates enriched frame/detection/event context against declarative security
rules defined in config.SecurityConfig, supports 5-level severity grading
(Critical, High, Medium, Low, Informational), links supporting frame IDs, and
prevents duplicate alerts via cooldown windows and incident resolution checks.

AI-Assisted Design Note:
The rule-priority and deduplication matrix in this module was drafted with AI
assistance, then manually reviewed for edge cases (authorized staff vs.
intruders, configurable loitering duration thresholds, conservative
unidentified-vehicle reporting, and cooldown vs. resolved-incident reopening)
and verified against automated unit tests in tests/test_alerts.py.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from config import SECURITY_CONFIG, SecurityConfig
from database.repository import SkyGuardRepository
from engine.context_tracker import ContextReasoningEngine, is_night_hour

_VEHICLE_TYPES = {"car", "truck", "delivery_van", "vehicle", "van", "suv"}
_LOITERING_CUES = {"loitering", "lingering", "pacing", "stationary", "standing", "crouched"}
_AUTHORIZED_STAFF_ROLES = {"guard", "technician", "technicians"}


class SecurityAlertEngine:
    """Rule-based alert generator with deduplication and SQLite persistence."""

    def __init__(
        self,
        repository: SkyGuardRepository,
        config: SecurityConfig = SECURITY_CONFIG,
    ) -> None:
        self.repo = repository
        self.config = config
        self._alert_seq = self._init_sequence_counter()

        # Chronological buffers for multi-frame rule evaluation
        self._gate_person_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._vehicle_id_history: dict[str, list[str]] = defaultdict(list)
        self._vehicle_attr_history: dict[tuple[str, str], list[str]] = defaultdict(list)

    def _init_sequence_counter(self) -> int:
        existing = self.repo.list_alerts(limit=1000)
        return len(existing)

    def reset_state(self) -> None:
        """Reset in-memory evaluation buffers (does not erase SQLite records)."""
        self._gate_person_history.clear()
        self._vehicle_id_history.clear()
        self._vehicle_attr_history.clear()
        self._alert_seq = self._init_sequence_counter()

    def _next_alert_id(self) -> str:
        self._alert_seq += 1
        return f"ALT-{self._alert_seq:04d}"

    def evaluate(self, processed_packet: dict[str, Any]) -> list[dict[str, Any]]:
        """Evaluate one processed frame packet and create/update alerts in SQLite."""
        frame = processed_packet["frame"]
        detections = processed_packet["detections"]
        event = processed_packet["event"]

        frame_id = frame["frame_id"]
        timestamp = frame["timestamp"]
        location = frame["location"]
        description = frame["description"]
        lowered = description.lower()
        night = is_night_hour(timestamp, self.config)
        dt_now = datetime.fromisoformat(timestamp)

        person_dets = [d for d in detections if d["object_type"] == "person"]
        vehicle_dets = [d for d in detections if d["object_type"] in _VEHICLE_TYPES]
        is_authorized_staff = bool(
            person_dets
            and person_dets[0].get("attributes", {}).get("role_hint", "") in _AUTHORIZED_STAFF_ROLES
        )

        triggered_alerts: list[dict[str, Any]] = []
        primary_hazard_fired = False

        # 1. Emergency hazard rule (Critical)
        emergency_rule = self.config.rules.get("emergency_activity")
        if emergency_rule and emergency_rule.enabled:
            has_emergency = (
                event.get("event_type") == "emergency"
                or (
                    any(kw in lowered for kw in self.config.emergency_keywords)
                    and "hazard shutdown" not in lowered
                )
            )
            if has_emergency:
                primary_hazard_fired = True
                alert = self._save_or_dedup(
                    rule_name="emergency_activity",
                    severity=emergency_rule.default_severity,
                    title=f"Emergency hazard detected at {location}",
                    description=f"Emergency visual cues observed at {location}: {description}",
                    timestamp=timestamp,
                    location=location,
                    reason="Frame description matched configured emergency hazard keywords.",
                    recommended_action=emergency_rule.recommended_action,
                    dedup_key=f"emergency_activity:{location}",
                    supporting_frame_ids=[frame_id],
                    cooldown_minutes=emergency_rule.cooldown_minutes,
                )
                triggered_alerts.append(alert)

        # 2. Restricted zone entry rule (person OR vehicle inside configured restricted zones)
        restricted_rule = self.config.rules.get("restricted_zone_entry")
        if restricted_rule and restricted_rule.enabled and location in self.config.restricted_zones:
            unauthorized_person = bool(person_dets and not is_authorized_staff)
            vehicle_present = bool(vehicle_dets)
            if (unauthorized_person or vehicle_present) and not primary_hazard_fired:
                primary_hazard_fired = True
                severity = "Critical" if (night or unauthorized_person) else "High"
                actor = "person" if unauthorized_person else vehicle_dets[0]["object_label"]
                alert = self._save_or_dedup(
                    rule_name="restricted_zone_entry",
                    severity=severity,
                    title=f"Restricted zone entry at {location}",
                    description=f"Unauthorized {actor} detected inside restricted zone {location}.",
                    timestamp=timestamp,
                    location=location,
                    reason=(
                        f"{actor.capitalize()} observed inside configured restricted zone "
                        f"'{location}' ({'night hours' if night else 'daytime'})."
                    ),
                    recommended_action=restricted_rule.recommended_action,
                    dedup_key=f"restricted_zone_entry:{location}",
                    supporting_frame_ids=[frame_id],
                    cooldown_minutes=restricted_rule.cooldown_minutes,
                )
                triggered_alerts.append(alert)

        # 3. Midnight loitering rule (person lingering near gate beyond configurable duration at night)
        loiter_rule = self.config.rules.get("midnight_loitering")
        if person_dets and not is_authorized_staff:
            self._gate_person_history[location].append(
                {
                    "frame_id": frame_id,
                    "timestamp": timestamp,
                    "dt": dt_now,
                    "attributes": person_dets[0].get("attributes", {}),
                }
            )
            window_cutoff = dt_now - timedelta(seconds=self.config.loitering_window_seconds)
            recent_sightings = [
                s for s in self._gate_person_history[location] if window_cutoff <= s["dt"] <= dt_now
            ]
            self._gate_person_history[location] = recent_sightings

            if (
                loiter_rule
                and loiter_rule.enabled
                and night
                and location in self.config.gate_zones
                and len(recent_sightings) >= self.config.loitering_frame_threshold
            ):
                elapsed_seconds = int((dt_now - recent_sightings[0]["dt"]).total_seconds())
                has_loitering_cue = any(
                    bool(
                        set(s["attributes"].get("behaviors", [s["attributes"].get("behavior")]))
                        & _LOITERING_CUES
                    )
                    for s in recent_sightings
                )
                if elapsed_seconds >= self.config.loitering_min_duration_seconds and has_loitering_cue:
                    primary_hazard_fired = True
                    supporting_ids = [s["frame_id"] for s in recent_sightings]
                    alert = self._save_or_dedup(
                        rule_name="midnight_loitering",
                        severity=loiter_rule.default_severity,
                        title=f"Midnight loitering near {location}",
                        description=(
                            f"Person remained near {location} for {elapsed_seconds // 60}m "
                            f"{elapsed_seconds % 60}s during night hours."
                        ),
                        timestamp=timestamp,
                        location=location,
                        reason=(
                            f"Person observed across {len(supporting_ids)} frames "
                            f"({', '.join(supporting_ids)}) exceeding configured duration "
                            f"threshold ({self.config.loitering_min_duration_seconds}s) during night hours."
                        ),
                        recommended_action=loiter_rule.recommended_action,
                        dedup_key=f"midnight_loitering:{location}",
                        supporting_frame_ids=supporting_ids,
                        cooldown_minutes=loiter_rule.cooldown_minutes,
                    )
                    triggered_alerts.append(alert)

        # 4. Configurable suspicious activity rule (High / Medium)
        suspicious_rule = self.config.rules.get("suspicious_activity")
        if suspicious_rule and suspicious_rule.enabled and not primary_hazard_fired:
            matched_cues = [kw for kw in self.config.suspicious_keywords if kw in lowered]
            # Exclude benign public-road glare mentions when outside property perimeter
            is_public_road_only = "public road" in lowered and "outside" in lowered
            if matched_cues and not is_public_road_only:
                primary_hazard_fired = True
                severity = "High" if (night or len(matched_cues) >= 2) else "Medium"
                alert = self._save_or_dedup(
                    rule_name="suspicious_activity",
                    severity=severity,
                    title=f"Suspicious activity at {location}",
                    description=f"Suspicious indicators ({', '.join(matched_cues)}) observed at {location}.",
                    timestamp=timestamp,
                    location=location,
                    reason=(
                        f"Matched configurable suspicious cues: {', '.join(matched_cues)} "
                        f"({'night hours' if night else 'daytime'})."
                    ),
                    recommended_action=suspicious_rule.recommended_action,
                    dedup_key=f"suspicious_activity:{location}",
                    supporting_frame_ids=[frame_id],
                    cooldown_minutes=suspicious_rule.cooldown_minutes,
                )
                triggered_alerts.append(alert)

        # 5. Night activity rule (Low / Medium when not covered by higher-priority alert)
        night_rule = self.config.rules.get("night_activity")
        if (
            night_rule
            and night_rule.enabled
            and night
            and not primary_hazard_fired
            and not is_authorized_staff
            and (person_dets or vehicle_dets)
        ):
            # Identifiable vehicle idling briefly -> Low; unidentified person at night -> Medium
            has_identified_vehicle_only = bool(
                vehicle_dets and not person_dets and all(v.get("identifier") for v in vehicle_dets)
            )
            severity = "Low" if has_identified_vehicle_only else night_rule.default_severity
            alert = self._save_or_dedup(
                rule_name="night_activity",
                severity=severity,
                title=f"After-hours activity at {location}",
                description=f"Object activity observed at {location} during night hours ({timestamp}).",
                timestamp=timestamp,
                location=location,
                reason=(
                    "Activity occurred within configured night hours "
                    f"({self.config.night_start_hour:02d}:00-{self.config.night_end_hour:02d}:00)."
                ),
                recommended_action=night_rule.recommended_action,
                dedup_key=f"night_activity:{location}",
                supporting_frame_ids=[frame_id],
                cooldown_minutes=night_rule.cooldown_minutes,
            )
            triggered_alerts.append(alert)

        # 6. Repeated vehicle observations rule (Informational; conservative identity handling)
        repeat_rule = self.config.rules.get("repeated_vehicle_observation")
        if repeat_rule and repeat_rule.enabled and vehicle_dets:
            for vdet in vehicle_dets:
                ident = vdet.get("identifier")
                if ident:
                    if frame_id not in self._vehicle_id_history[ident]:
                        self._vehicle_id_history[ident].append(frame_id)
                    seen_frames = list(self._vehicle_id_history[ident])
                    if len(seen_frames) >= self.config.repeated_vehicle_threshold:
                        alert = self._save_or_dedup(
                            rule_name="repeated_vehicle_observation",
                            severity=repeat_rule.default_severity,
                            title=f"Repeated sightings of vehicle {ident}",
                            description=(
                                f"Confirmed repeated observation of {vdet['object_label']} with "
                                f"identifier {ident} across {len(seen_frames)} frames (latest at {location})."
                            ),
                            timestamp=timestamp,
                            location=location,
                            reason=(
                                f"Verified identifier '{ident}' matched across {len(seen_frames)} "
                                f"frames ({', '.join(seen_frames)})."
                            ),
                            recommended_action=repeat_rule.recommended_action,
                            dedup_key=f"repeated_vehicle:id:{ident}",
                            supporting_frame_ids=seen_frames,
                            cooldown_minutes=repeat_rule.cooldown_minutes,
                        )
                        triggered_alerts.append(alert)
                elif vdet.get("color"):
                    attr_key = (vdet["object_type"], vdet["color"])
                    if frame_id not in self._vehicle_attr_history[attr_key]:
                        self._vehicle_attr_history[attr_key].append(frame_id)
                    seen_attr_frames = list(self._vehicle_attr_history[attr_key])
                    if len(seen_attr_frames) >= self.config.repeated_vehicle_threshold:
                        alert = self._save_or_dedup(
                            rule_name="repeated_vehicle_observation",
                            severity=repeat_rule.default_severity,
                            title=f"Multiple unverified {vdet['object_label']} sightings",
                            description=(
                                f"Observed {vdet['object_label']} with matching color/type attributes "
                                f"across {len(seen_attr_frames)} frames, without a visible plate/fleet ID. "
                                "Physical identity is NOT confirmed."
                            ),
                            timestamp=timestamp,
                            location=location,
                            reason=(
                                f"Matching attributes ({vdet['color']} {vdet['object_type']}) observed "
                                f"in {len(seen_attr_frames)} frames ({', '.join(seen_attr_frames)}), "
                                "but reliable identifier is missing so vehicles may be distinct."
                            ),
                            recommended_action=repeat_rule.recommended_action,
                            dedup_key=f"repeated_vehicle:attr:{vdet['color']}_{vdet['object_type']}",
                            supporting_frame_ids=seen_attr_frames,
                            cooldown_minutes=repeat_rule.cooldown_minutes,
                        )
                        triggered_alerts.append(alert)

        return triggered_alerts

    def _save_or_dedup(
        self,
        *,
        rule_name: str,
        severity: str,
        title: str,
        description: str,
        timestamp: str,
        location: str,
        reason: str,
        recommended_action: str,
        dedup_key: str,
        supporting_frame_ids: list[str],
        cooldown_minutes: int,
    ) -> dict[str, Any]:
        """Insert a new alert or attach new frame evidence to an active non-expired alert."""
        dt_now = datetime.fromisoformat(timestamp)
        cutoff = (dt_now - timedelta(minutes=cooldown_minutes)).isoformat(timespec="seconds")
        active = self.repo.find_active_alert_by_dedup(dedup_key, since_timestamp=cutoff)

        if active is not None:
            for fid in supporting_frame_ids:
                self.repo.append_frame_to_alert(
                    alert_id=active["alert_id"],
                    frame_id=fid,
                    last_updated_at=timestamp,
                    description=description,
                )
            updated = self.repo.get_alert(active["alert_id"])
            if updated is None:
                raise RuntimeError(f"Failed to reload updated alert {active['alert_id']}")
            updated["dedup_action"] = "merged"
            return updated

        alert_record = {
            "alert_id": self._next_alert_id(),
            "rule_name": rule_name,
            "severity": severity,
            "status": "open",
            "title": title,
            "description": description,
            "timestamp": timestamp,
            "last_updated_at": timestamp,
            "location": location,
            "reason": reason,
            "recommended_action": recommended_action,
            "dedup_key": dedup_key,
            "supporting_frame_ids": supporting_frame_ids,
        }
        self.repo.save_alert(alert_record)
        saved = self.repo.get_alert(alert_record["alert_id"])
        if saved is None:
            raise RuntimeError(f"Failed to reload saved alert {alert_record['alert_id']}")
        saved["dedup_action"] = "created"
        return saved


def run_patrol_pipeline(
    packets: list[dict[str, Any]],
    repository: SkyGuardRepository,
    config: SecurityConfig = SECURITY_CONFIG,
) -> dict[str, Any]:
    """Run Phase 3 (context/detection) + Phase 4 (alert evaluation) on patrol packets."""
    context_engine = ContextReasoningEngine(repository=repository, config=config)
    alert_engine = SecurityAlertEngine(repository=repository, config=config)

    processed_frames: list[dict[str, Any]] = []
    alert_events: list[dict[str, Any]] = []
    for packet in packets:
        processed = context_engine.process_packet(packet["frame"], packet["telemetry"])
        processed_frames.append(processed)
        alert_events.extend(alert_engine.evaluate(processed))

    return {
        "processed_count": len(processed_frames),
        "alerts": repository.list_alerts(limit=500),
        "alert_evaluations": alert_events,
    }
