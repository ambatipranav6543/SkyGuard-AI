# SkyGuard AI — Hiring Assignment Engineering Report

**Role:** FlytBase Agentic AI Engineer Hiring Assignment<br/>
**Project:** SkyGuard AI (Agentic Drone Security Analyst)<br/>
**Developer:** Ambati Ganga Siva Sai Pranav<br/>
**Repository:** https://github.com/ambatipranav6543/SkyGuard-AI<br/>
**Live Demo:** https://skyguard-ai-pranav.streamlit.app/

---

## 1. Executive Summary & Approach

SkyGuard AI was built incrementally across 7 engineering phases, prioritizing **reliability, explainability, strict grounding, and modular architecture** over surface-level UI mockups. Every dashboard metric, alert, and AI assistant response traces directly back to indexed SQLite records populated from a 32-frame 24-hour simulated drone patrol.

---

## 2. Key Technical Decisions

### Why Python, Streamlit, and SQLite?
- **Python 3.11:** Provides unified tooling across simulation, NLP pattern detection, stateful rule engines, SQLite access, and Pytest verification.
- **Streamlit + Plotly:** Enables rapid delivery of an 8-page dark Security Operations Center (SOC) dashboard with native session state, responsive layouts, and interactive charts—plus `AppTest` integration testing.
- **SQLite 3:** Requires zero external database provisioning (critical for reproducible local and Streamlit Community Cloud demos) while supporting foreign keys, cascading deletes, transactional writes, and 19 B-tree indexes.

### How Telemetry and Frame Data Are Associated
In `engine/context_tracker.py`, `ContextReasoningEngine._validate_telemetry_association()` enforces a strict 1-to-1 contract before persistence: `frame_id`, `timestamp`, and `location` must match between the frame packet and telemetry packet (`telemetry` holds a `UNIQUE` foreign key on `frames(frame_id)`). Mismatches raise `ValueError` rather than silently storing misaligned drone coordinates.

### How Context Is Maintained Across Frames
1. **Person Gate Tracking:** `ContextReasoningEngine` and `SecurityAlertEngine` retain recent non-staff person sightings per zone inside a configurable 20-minute (`1200s`) sliding window. A single night sighting produces an informational/medium `night_activity` notice; consecutive sightings spanning `>= 180s` with stationary/lingering cues escalate to `Critical` `midnight_loitering`.
2. **Observation vs. Inference vs. Uncertainty:** Every event row in SQLite records all three layers explicitly.
3. **Conservative Vehicle Correlation:** Vehicles with verified identifiers (`KA-04-MN-8821`, `DLV-204`) are correlated as confirmed repeated visits. Vehicles sharing only visual attributes (`silver car`, `blue truck`) without visible plates are **never** merged as identical physical vehicles; instead, uncertainty notes and `Informational` alerts explicitly state that physical identity is not confirmed.

### How the Agent Retrieves Database Evidence
`SkyGuardAssistant` (`agents/security_assistant.py`) follows a **tool-first architecture**:
1. Identify intent (`_identify_intent` + `ConversationContext` for 3-turn follow-ups such as *"Show all truck events."* → *"Which location had the most?"* → *"Were there any critical alerts there?"* plus natural-language time ranges like *"between 10 PM and midnight"*).
2. Dispatch to 9 standardized parameterized methods in `SecurityDataTools` (`search_frames`, `search_detections`, `search_events`, `search_alerts`, `get_location_activity`, `get_vehicle_history`, `get_telemetry`, `get_monitoring_summary`, `get_alert_evidence`). **No LLM-generated SQL is ever executed.**
3. Return structured responses citing exact timestamps, locations, supporting frame IDs (`FRM-...`), confidence/uncertainty, and recommended actions.
4. Works 100% locally without API keys; optional `OPENAI_API_KEY` or `GEMINI_API_KEY` only summarizes already-verified SQLite JSON.

### How False Alerts and Duplicate Alerts Are Handled
- **False-Alert Prevention:**
  - Negation-aware regex in `FrameObjectDetector` prevents `"zero people and zero vehicles present"` from emitting detections.
  - Authorized staff cues (`guard`, `technicians`) and post-incident `"hazard shutdown"` inspections do not trigger intrusion or emergency alerts.
  - `Loading Dock South` is excluded from `restricted_zones` so legitimate daytime deliveries produce zero false restricted-zone alerts.
- **Duplicate Prevention:**
  - `SecurityAlertEngine._save_or_dedup()` checks `alerts` via indexed `(dedup_key, status)` within `cooldown_minutes`.
  - Continuing frames (e.g., `FRM-002`, `FRM-003`, `FRM-004` during midnight loitering) append to `alert_frames` on the existing alert instead of creating duplicate alerts.
  - Marking an alert `resolved` or waiting past the cooldown window allows subsequent incidents to open fresh alerts.

---

## 3. Experiments & Observed Patrol Metrics

Running `run_patrol_pipeline()` over the 32 simulated frames (`FRM-001`–`FRM-032`) produced the following verified SQLite outputs:
- **Frames & Telemetry Stored:** 32 frames, 32 synchronized telemetry rows
- **Objects Detected:** 36 total detections (17 person detection events, 19 vehicle detections including blue trucks, delivery vans, and cars)
- **Events Logged:** 32 contextual events
- **Alerts Triggered:** 17 alerts linked via 28 `alert_frames` evidence records:
  - `Critical`: 7 (2 midnight loitering clusters at Main Gate, 4 restricted-zone entries, 1 Fuel Depot emergency)
  - `High`: 0 in default 24h patrol (verified separately in daytime restricted-vehicle & night suspicious unit tests)
  - `Medium`: 3
  - `Low`: 1
  - `Informational`: 6 (confirmed repeated plate/fleet IDs + unconfirmed lookalike warnings)

---

## 4. Verification Summary

- **Automated Test Suite (`python -m pytest -v`):** **39 passed, 0 failed, 0 warnings** across database (7), engine (8), alert (7), assistant (11), and Streamlit `AppTest` dashboard (6) suites.
- **Live Browser Verification (Headless Edge + Playwright against `streamlit run app.py`):** Verified all 8 redesigned SOC pages + `Project Architecture & Spec` tab, Live Monitoring `Reset -> Start -> Stop -> Ingest All 32 -> Refresh`, Event Logs pagination & filters, Security Alerts deduplication & evidence inspection, Frame Explorer, 6 Analytics Plotly charts, 5 live AI Assistant queries (including 3-turn follow-up memory & time-window filtering), System Health diagnostics, and mobile viewport responsiveness (`390x844`, `0px` horizontal overflow) with `0` console/page errors.
- **Engineering Hardening Completed:** Added idempotent frame re-ingestion (`delete_frame_derived_records`), explicit cross-frame association levels (`single_observation`, `repeated_observation`, `confirmed_repeated_vehicle_identity`, `uncertain_association`), paginated SQLite queries, and glassmorphic dark-navy SOC UI components.

---

## 5. Limitations & Production Roadmap

- **Current Limitation:** Text-based simulated descriptions substitute for real computer vision; tracking is zone-scoped rather than pixel/re-ID tracklet-based.
- **Production Upgrades:**
  1. Real-time YOLOv8/RT-DETR + ANPR OCR + VLM frame captioning on drone RTSP streams.
  2. Multi-object Re-ID tracking (ByteTrack) and GPS geofence polygons (PostGIS).
  3. PostgreSQL/TimescaleDB + async message broker (Redis/Kafka) for multi-drone concurrency.
  4. FlytBase Cloud API integration for automated dock dispatch and mission rerouting.
