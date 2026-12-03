"""Text-based object detection engine for simulated drone frame descriptions.

NOTE: SkyGuard AI simulates drone perception using structured text frame
descriptions rather than live computer-vision inference on raw video pixels.
All extracted detections are explicitly tagged as simulated text observations.
"""

from __future__ import annotations

import re
from typing import Any

COLORS = (
    "white",
    "black",
    "blue",
    "red",
    "silver",
    "grey",
    "gray",
    "green",
    "yellow",
    "dark",
    "orange",
    "brown",
)
_COLOR_PATTERN = "|".join(COLORS)

_PLATE_RE = re.compile(r"\b([A-Z]{2}-\d{2}-[A-Z]{1,2}-\d{3,4})\b")
_FLEET_ID_RE = re.compile(r"(?:fleet\s+id|fleet|unit\s+id)\s+([A-Z]{2,6}-\d{2,5})\b", re.IGNORECASE)

_VEHICLE_SPECS: list[tuple[re.Pattern[str], str, dict[str, Any]]] = [
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?(?:ford\s+f-?150|f-?150)\b", re.IGNORECASE),
        "truck",
        {"model": "Ford F150", "role": "pickup"},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?pickup(?:\s+truck)?\b", re.IGNORECASE),
        "truck",
        {"role": "pickup"},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?delivery\s+van\b", re.IGNORECASE),
        "delivery_van",
        {"role": "delivery"},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?delivery\s+truck\b", re.IGNORECASE),
        "truck",
        {"role": "delivery"},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?(?:box\s+|cargo\s+|freight\s+)?truck\b", re.IGNORECASE),
        "truck",
        {},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?(?:minivan|van)\b", re.IGNORECASE),
        "delivery_van",
        {},
    ),
    (
        re.compile(rf"\b(?:({_COLOR_PATTERN})\s+)?(?:car|sedan|suv)\b", re.IGNORECASE),
        "car",
        {},
    ),
]

_PERSON_RE = re.compile(
    r"\b(?:(one|two|three|four|\d+|a|an|unauthorized|the)\s+)?"
    r"(person|people|individual|pedestrian|guard|employees?|driver|technicians?|intruder|suspect|trespasser)\b",
    re.IGNORECASE,
)

_AUTHORIZED_STAFF_ROLES = {"guard", "technician", "technicians", "employee", "employees"}

_COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "a": 1, "an": 1}

_CLOTHING_PATTERNS = (
    "dark hoodie",
    "black jacket",
    "red jacket",
    "grey jacket",
    "gray jacket",
    "yellow high-visibility vest",
    "high-visibility vest",
    "safety vest",
    "reflective gear",
    "blue uniform",
    "dark clothing",
)

_CARRY_PATTERNS = ("backpack", "flashlight", "briefcase", "parcel crates", "pallets")

_BEHAVIOR_PATTERNS = (
    "loitering",
    "lingering",
    "pacing",
    "stationary",
    "standing",
    "crouched",
    "walking",
    "running",
    "climbed",
    "scaling",
    "idles",
    "parked",
)


def _is_negated(text: str, match_start: int) -> bool:
    """Return True if a negative quantifier immediately precedes the matched noun."""
    prefix = text[max(0, match_start - 20) : match_start].lower()
    return bool(re.search(r"\b(?:no|zero|without|neither)\s+(?:\w+\s+){0,2}$", prefix))


def _extract_identifier(text: str) -> tuple[str | None, str]:
    """Extract a license plate or fleet identifier, plus plate visibility status."""
    plate_match = _PLATE_RE.search(text)
    if plate_match:
        return plate_match.group(1).upper(), "visible"

    fleet_match = _FLEET_ID_RE.search(text)
    if fleet_match:
        return fleet_match.group(1).upper(), "visible"

    lowered = text.lower()
    if any(cue in lowered for cue in ("obscured", "unreadable", "no plate", "missing plate")):
        return None, "obscured_or_unreadable"

    return None, "not_observed"


def _extract_person_attributes(text: str) -> dict[str, Any]:
    """Extract clothing, carried items, and observed behavior for a person."""
    lowered = text.lower()
    attrs: dict[str, Any] = {}

    for item in _CLOTHING_PATTERNS:
        if item in lowered:
            attrs["clothing"] = item
            break

    for item in _CARRY_PATTERNS:
        if item in lowered:
            attrs["carrying"] = item
            break

    matched_behaviors: list[tuple[int, str]] = []
    for b in _BEHAVIOR_PATTERNS:
        m = re.search(rf"\b{re.escape(b)}\b", lowered)
        if m:
            matched_behaviors.append((m.start(), b))
    if matched_behaviors:
        matched_behaviors.sort(key=lambda item: item[0])
        ordered_behaviors = [b for _, b in matched_behaviors]
        attrs["behavior"] = ordered_behaviors[0]
        attrs["behaviors"] = ordered_behaviors

    if "unauthorized" in lowered or "climbed" in lowered or "scaling" in lowered:
        attrs["entry_cue"] = "unauthorized_or_forced"

    return attrs


class FrameObjectDetector:
    """Extracts structured object detections from simulated frame descriptions."""

    def detect(
        self,
        frame_id: str,
        timestamp: str,
        location: str,
        description: str,
        base_confidence: float = 0.9,
    ) -> list[dict[str, Any]]:
        """Parse a simulated text frame description into structured detection dicts."""
        detections: list[dict[str, Any]] = []
        occupied_spans: list[tuple[int, int]] = []
        identifier, plate_status = _extract_identifier(description)
        lowered = description.lower()

        # 1. Detect vehicles first (most specific patterns before generic ones)
        vehicle_count = 0
        for pattern, obj_type, extra_attrs in _VEHICLE_SPECS:
            for match in pattern.finditer(description):
                span = match.span()
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in occupied_spans):
                    continue
                if _is_negated(description, span[0]):
                    continue

                occupied_spans.append(span)
                vehicle_count += 1
                raw_color = match.group(1).lower() if match.group(1) else None
                if raw_color == "gray":
                    raw_color = "grey"

                label_name = extra_attrs.get("model") or obj_type.replace("_", " ")
                label_parts = [p for p in (raw_color, label_name) if p]
                attrs: dict[str, Any] = dict(extra_attrs)
                attrs["plate_status"] = plate_status
                if "headlights off" in lowered:
                    attrs["headlights"] = "off"
                if "idles" in lowered or "parked" in lowered or "stationary" in lowered:
                    attrs["motion"] = "stationary"

                # Only assign a single extracted plate/fleet ID to the primary vehicle
                assigned_id = identifier if vehicle_count == 1 else None

                detections.append(
                    {
                        "frame_id": frame_id,
                        "timestamp": timestamp,
                        "location": location,
                        "object_type": obj_type,
                        "object_label": " ".join(label_parts),
                        "color": raw_color,
                        "identifier": assigned_id,
                        "attributes": attrs,
                        "confidence": round(min(max(base_confidence, 0.5), 0.99), 3),
                        "epistemic_status": "observation",
                    }
                )

        # 2. Detect people (avoiding double-counting while prioritizing unauthorized roles over co-occurring staff)
        person_matches = [m for m in _PERSON_RE.finditer(description) if not _is_negated(description, m.start())]
        if person_matches:
            all_roles = [m.group(2).lower() for m in person_matches]
            non_staff = [m for m in person_matches if m.group(2).lower() not in _AUTHORIZED_STAFF_ROLES]
            primary_match = non_staff[0] if non_staff else person_matches[0]

            count_token = (primary_match.group(1) or "").lower()
            if count_token.isdigit():
                est_count = int(count_token)
            else:
                est_count = _COUNT_WORDS.get(count_token, 1)

            person_attrs = _extract_person_attributes(description)
            person_attrs["estimated_count"] = est_count
            person_attrs["role_hint"] = primary_match.group(2).lower()
            person_attrs["all_roles"] = list(dict.fromkeys(all_roles))

            color = None
            clothing = person_attrs.get("clothing", "")
            for c in COLORS:
                if c in clothing:
                    color = "grey" if c == "gray" else c
                    break

            detections.append(
                {
                    "frame_id": frame_id,
                    "timestamp": timestamp,
                    "location": location,
                    "object_type": "person",
                    "object_label": f"{clothing} person".strip() if clothing else primary_match.group(2).lower(),
                    "color": color,
                    "identifier": None,
                    "attributes": person_attrs,
                    "confidence": round(min(max(base_confidence, 0.5), 0.99), 3),
                    "epistemic_status": "observation",
                }
            )

        return detections
