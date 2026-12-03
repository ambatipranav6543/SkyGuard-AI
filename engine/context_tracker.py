"""Multi-frame context reasoning and conservative vehicle correlation engine.

Correlates frame descriptions with drone telemetry timestamps/locations,
maintains cross-frame history, and strictly separates:
  - Observation (what is directly stated/detected in a frame)
  - Inference (cross-frame or rule-based reasoning)
  - Uncertainty (what cannot be confirmed from available evidence)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from config import SECURITY_CONFIG, SecurityConfig
from database.repository import SkyGuardRepository
from engine.detector import FrameObjectDetector

_VEHICLE_TYPES = {"car", "truck", "delivery_van", "vehicle", "van", "suv"}
_LOITERING_CUES = {"loitering", "lingering", "pacing", "stationary", "standing", "crouched"}
_EMERGENCY_CUES = ("emergency", "smoke", "sparks", "fire", "beacon flashing", "medical", "forced entry")
_AUTHORIZED_STAFF_ROLES = {"guard", "technician", "technicians"}


def is_night_hour(timestamp: str, cfg: SecurityConfig = SECURITY_CONFIG) -> bool:
    """Return True if timestamp falls within configured night hours."""
    dt = datetime.fromisoformat(timestamp)
    hour = dt.hour
    if cfg.night_start_hour > cfg.night_end_hour:
        return hour >= cfg.night_start_hour or hour < cfg.night_end_hour
    return cfg.night_start_hour <= hour < cfg.night_end_hour


class ContextReasoningEngine:
    """Maintains multi-frame security context and saves enriched records to SQLite."""

    def __init__(
        self,
        repository: SkyGuardRepository,
        detector: FrameObjectDetector | None = None,
        config: SecurityConfig = SECURITY_CONFIG,
    ) -> None:
        self.repo = repository
        self.detector = detector or FrameObjectDetector()
        self.config = config

        # Cross-frame in-memory state
        self._person_sightings_by_location: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._confirmed_vehicles: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._unidentified_vehicles: dict[tuple[str, str | None], list[dict[str, Any]]] = defaultdict(list)

    def reset_context(self) -> None:
        """Clear in-memory cross-frame tracking buffers."""
        self._person_sightings_by_location.clear()
        self._confirmed_vehicles.clear()
        self._unidentified_vehicles.clear()

    def process_packet(
        self,
        frame: dict[str, Any],
        telemetry: dict[str, Any],
    ) -> dict[str, Any]:
        """Process one (frame, telemetry) pair, correlate context, and persist to SQLite."""
        self._validate_telemetry_association(frame, telemetry)

        frame_id = frame["frame_id"]
        timestamp = frame["timestamp"]
        location = frame["location"]
        description = frame["description"]
        confidence = float(frame["confidence"])

        detections = self.detector.detect(
            frame_id=frame_id,
            timestamp=timestamp,
            location=location,
            description=description,
            base_confidence=confidence,
        )

        event = self._reason_about_frame(
            frame_id=frame_id,
            timestamp=timestamp,
            location=location,
            description=description,
            detections=detections,
            telemetry=telemetry,
            base_confidence=confidence,
        )

        # Persist aligned frame classification, telemetry, detections, and event idempotently
        frame_to_save = dict(frame)
        frame_to_save["event_classification"] = event["event_type"]
        self.repo.save_frame(frame_to_save)
        self.repo.save_telemetry(telemetry)
        self.repo.delete_frame_derived_records(frame_id)
        self.repo.save_detections_batch(detections)
        event_id = self.repo.save_event(event)
        event["event_id"] = event_id

        return {
            "frame": frame_to_save,
            "telemetry": telemetry,
            "detections": detections,
            "event": event,
        }

    def ingest_patrol(self, packets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Process a chronological list of simulated (frame, telemetry) packets."""
        results: list[dict[str, Any]] = []
        for packet in packets:
            results.append(self.process_packet(packet["frame"], packet["telemetry"]))
        return results

    @staticmethod
    def _validate_telemetry_association(frame: dict[str, Any], telemetry: dict[str, Any]) -> None:
        """Verify frame and telemetry correspond to the same frame ID, timestamp, and location."""
        if frame["frame_id"] != telemetry["frame_id"]:
            raise ValueError(
                f"Telemetry frame_id mismatch: frame={frame['frame_id']} vs telemetry={telemetry['frame_id']}"
            )
        if frame["timestamp"] != telemetry["timestamp"]:
            raise ValueError(
                f"Timestamp mismatch for {frame['frame_id']}: "
                f"frame={frame['timestamp']} vs telemetry={telemetry['timestamp']}"
            )
        if frame["location"] != telemetry["location"]:
            raise ValueError(
                f"Location mismatch for {frame['frame_id']}: "
                f"frame={frame['location']} vs telemetry={telemetry['location']}"
            )

    def _reason_about_frame(
        self,
        frame_id: str,
        timestamp: str,
        location: str,
        description: str,
        detections: list[dict[str, Any]],
        telemetry: dict[str, Any],
        base_confidence: float,
    ) -> dict[str, Any]:
        """Build Observation / Inference / Uncertainty notes and classify the event."""
        night = is_night_hour(timestamp, self.config)
        lowered = description.lower()
        dt_now = datetime.fromisoformat(timestamp)

        observations: list[str] = []
        inferences: list[str] = []
        uncertainties: list[str] = []
        related_identifier: str | None = None

        if detections:
            obj_summary = ", ".join(
                f"{d['object_label']}" + (f" [ID: {d['identifier']}]" if d.get("identifier") else "")
                for d in detections
            )
            observations.append(
                f"At {timestamp} ({location}, alt {telemetry['altitude_m']}m), observed: {obj_summary}."
            )
        else:
            observations.append(
                f"At {timestamp} ({location}, alt {telemetry['altitude_m']}m), no people or vehicles observed."
            )

        # Track people & loitering context
        person_dets = [d for d in detections if d["object_type"] == "person"]
        is_loitering = False
        is_restricted_entry = False

        if person_dets:
            self._person_sightings_by_location[location].append(
                {
                    "frame_id": frame_id,
                    "timestamp": timestamp,
                    "dt": dt_now,
                    "attributes": person_dets[0].get("attributes", {}),
                }
            )
            # Keep sightings within last 20 minutes
            recent_people = [
                s
                for s in self._person_sightings_by_location[location]
                if 0 <= (dt_now - s["dt"]).total_seconds() <= 1200
            ]
            self._person_sightings_by_location[location] = recent_people

            attrs = person_dets[0].get("attributes", {})
            role_hint = attrs.get("role_hint", "")
            is_authorized_staff = role_hint in _AUTHORIZED_STAFF_ROLES

            if location in self.config.restricted_zones and not is_authorized_staff:
                is_restricted_entry = True
                inferences.append(
                    f"Person detected inside restricted zone '{location}' without authorized staff role cue."
                )

            if len(recent_people) >= self.config.loitering_frame_threshold and not is_authorized_staff:
                cues_present = any(
                    bool(set(s["attributes"].get("behaviors", [s["attributes"].get("behavior")])) & _LOITERING_CUES)
                    for s in recent_people
                )
                if cues_present:
                    is_loitering = True
                    frame_list = ", ".join(s["frame_id"] for s in recent_people)
                    inferences.append(
                        f"Person remained stationary/lingering at {location} across {len(recent_people)} frames ({frame_list}) -> inferred loitering."
                    )

            uncertainties.append("Individual identity cannot be verified from aerial altitude.")

        # Track vehicles conservatively (Observation vs Inference vs Uncertainty)
        vehicle_dets = [d for d in detections if d["object_type"] in _VEHICLE_TYPES]
        confirmed_repeat = False
        association_level = "single_observation"
        if is_loitering:
            association_level = "repeated_observation"

        for vdet in vehicle_dets:
            ident = vdet.get("identifier")
            if ident:
                self._confirmed_vehicles[ident].append(
                    {"frame_id": frame_id, "timestamp": timestamp, "location": location}
                )
                related_identifier = ident
                sighting_count = len(self._confirmed_vehicles[ident])
                if sighting_count >= self.config.repeated_vehicle_threshold:
                    confirmed_repeat = True
                    association_level = "confirmed_repeated_vehicle_identity"
                    vdet.setdefault("attributes", {})["association_level"] = association_level
                    prev_frames = ", ".join(s["frame_id"] for s in self._confirmed_vehicles[ident])
                    inferences.append(
                        f"Identifier {ident} verified across {sighting_count} sightings ({prev_frames}) -> confirmed repeated vehicle."
                    )
                else:
                    vdet.setdefault("attributes", {})["association_level"] = "single_observation"
            else:
                sig = (vdet["object_type"], vdet.get("color"))
                prior = self._unidentified_vehicles[sig]
                if prior:
                    if association_level == "single_observation":
                        association_level = "uncertain_association"
                    vdet.setdefault("attributes", {})["association_level"] = "uncertain_association"
                    prior_frames = ", ".join(p["frame_id"] for p in prior)
                    uncertainties.append(
                        f"Saw an unidentified {vdet['object_label']} similar in color/type to prior sighting(s) "
                        f"({prior_frames}), but no plate/fleet ID is visible; cannot assume it is the same physical vehicle."
                    )
                else:
                    vdet.setdefault("attributes", {})["association_level"] = "single_observation"
                    uncertainties.append(
                        f"No license plate or fleet ID observed for {vdet['object_label']}; re-identification uncertain."
                    )
                prior.append({"frame_id": frame_id, "timestamp": timestamp, "location": location})

        # Determine classification and severity in priority order
        has_emergency = any(cue in lowered for cue in _EMERGENCY_CUES) and "hazard shutdown" not in lowered
        if has_emergency:
            event_type = "emergency"
            severity = "critical"
            inferences.append("Visual hazard cues (smoke/sparks/beacon) indicate an active emergency condition.")
            summary = f"Emergency hazard indicators detected at {location}."
        elif is_restricted_entry:
            event_type = "restricted_zone_entry"
            severity = "critical"
            summary = f"Unauthorized person detected in restricted zone: {location}."
        elif is_loitering:
            event_type = "loitering"
            severity = "critical" if night else "warning"
            summary = f"Repeated lingering/loitering activity detected at {location}."
        elif confirmed_repeat:
            event_type = "repeated_vehicle_entry"
            severity = "warning"
            summary = f"Confirmed repeated sightings of vehicle {related_identifier} (now at {location})."
        elif night and (person_dets or vehicle_dets):
            event_type = "night_activity"
            severity = "warning"
            inferences.append("Activity occurred during configured night monitoring hours.")
            summary = f"Night-hours activity observed at {location}."
        elif any(d["object_type"] == "delivery_van" or d.get("attributes", {}).get("role") == "delivery" for d in vehicle_dets):
            event_type = "delivery_activity"
            severity = "normal"
            summary = f"Delivery vehicle activity logged at {location}."
        elif vehicle_dets:
            event_type = "vehicle_entry"
            severity = "normal"
            summary = f"Vehicle activity observed at {location}."
        else:
            event_type = "normal_activity"
            severity = "normal"
            summary = f"Normal patrol observation at {location}."

        return {
            "frame_id": frame_id,
            "timestamp": timestamp,
            "location": location,
            "event_type": event_type,
            "severity": severity,
            "summary": summary,
            "observation_notes": " ".join(observations),
            "inference_notes": (
                f"{' '.join(inferences)} [Association: {association_level}]"
                if inferences
                else f"Routine observation; no elevated inference. [Association: {association_level}]"
            ),
            "uncertainty_notes": " ".join(uncertainties) if uncertainties else "No major identification uncertainty.",
            "related_identifier": related_identifier,
            "confidence": round(base_confidence, 3),
        }
