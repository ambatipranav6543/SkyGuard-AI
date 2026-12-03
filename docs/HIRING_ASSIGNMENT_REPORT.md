# SKYGUARD 2.0 — Hiring Assignment Engineering Report

**Role:** FlytBase Agentic AI Engineer Hiring Assignment<br/>
**Project:** SKYGUARD 2.0 — Autonomous Aerial Intelligence Operations Platform<br/>
**Developer:** Ambati Ganga Siva Sai Pranav<br/>
**Repository:** https://github.com/ambatipranav6543/SkyGuard-AI<br/>
**Live Demo:** https://skyguard-ai-pranav.streamlit.app/

> **Simulated Perception & Telemetry Disclosure:** SkyGuard simulates commercial drone-in-a-box perception using clearly labeled `[SIMULATED]` text-based frame observations and synthetic GPS/altitude/battery telemetry (`simulator/drone_simulator.py`). It does **not** ingest live drone video streams, perform real-time computer vision / neural detection, or fabricate synthetic imagery. All infrastructure persistence, SQLite queries, incident workflows, AI tool calls, and test results are real and verified.

---

## 1. Executive Summary & Architectural Philosophy

**SKYGUARD 2.0** transforms raw perimeter patrol observations and drone flight telemetry into structured, auditable, SQLite-grounded operational intelligence. Designed with a **Light Aerospace SaaS & Modern Mission Control** aesthetic (`#F5F6F3` off-white canvas, `#FFFFFF` structured panels, `#202522` Deep Graphite typography, `#F07836` Aerospace Orange and `#557D99` Steel Blue accents), the platform separates simulation inputs from deterministic storage, alert generation, and grounded AI investigation.

```text
[32 Simulated Frames + GPS Telemetry]
           │
           ▼
[engine/detector.py]         ──► Negation-aware person/vehicle/plate/attribute extraction
           │
           ▼
[engine/context_tracker.py]  ──► 1:1 telemetry validation + Observation / Inference / Uncertainty
           │
           ├──► [database/repository.py] (SQLite 3: 6 tables, 19 idx_* B-tree indexes)
           │
           ▼
[engine/alert_engine.py]     ──► 5-tier severity rules + dedup_key cooldown merging
           │
           ▼
[agents/tools.py + assistant]──► 9 parameterized SQLite tools + 3-turn memory + zero-fabrication fallback
           │
           ▼
[8-Module SKYGUARD 2.0 UI]   ──► Command Center | Live Ops | Events | Incidents | Frames | AI | Analytics | Diagnostics
```

---

## 2. SQLite Relational Architecture & Telemetry Association

- **Why Python 3.11 + Streamlit + Plotly + SQLite 3:** Zero external DB provisioning ensures deterministic execution locally and on Streamlit Community Cloud, while enforcing foreign keys, cascading deletes, ACID transactions, and Streamlit `AppTest` verification.
- **6 Normalized Tables (`database/schema.py`):**
  1. `frames`: `frame_id` (PK), `timestamp`, `camera_id`, `location`, `description`, `event_classification`, `confidence`, `is_simulated`, `raw_metadata`.
  2. `telemetry`: `telemetry_id` (PK), `frame_id` (UNIQUE FK → `frames`), `timestamp`, `drone_id`, `camera_id`, `location`, `altitude_m`, `latitude`, `longitude`, `battery_pct`, `heading_deg`, `speed_mps`, `flight_mode`.
  3. `detections`: `detection_id` (PK), `frame_id` (FK → `frames`), `timestamp`, `location`, `object_type`, `object_label`, `color`, `identifier`, `attributes_json`, `confidence`, `epistemic_status`.
  4. `events`: `event_id` (PK), `frame_id` (FK → `frames`), `timestamp`, `location`, `event_type`, `severity`, `summary`, `observation_notes`, `inference_notes`, `uncertainty_notes`, `related_identifier`, `confidence`.
  5. `alerts`: `alert_id` (PK), `rule_name`, `severity`, `status` (`open` / `acknowledged` / `resolved`), `title`, `description`, `timestamp`, `last_updated_at`, `location`, `reason`, `recommended_action`, `dedup_key`, `supporting_frame_ids_json`.
  6. `alert_frames`: Composite PK `(alert_id, frame_id)` with cascading deletes for multi-frame evidence traceability.
- **19 `idx_*` B-Tree Indexes & Idempotency:** Indexed over frame timestamps, locations, object types, vehicle identifiers, event filters, alert deduplication `(dedup_key, status)`, and alert-frame mappings. `delete_frame_derived_records()` ensures re-running or stepping frames updates records idempotently without duplicating detections or alerts.
- **Strict Frame–Telemetry Binding (`engine/context_tracker.py`):** `_validate_telemetry_association()` enforces matching `frame_id`, `timestamp`, and `location` before persistence; mismatches raise `ValueError`.

---

## 3. Contextual Reasoning & Security Alert Investigation Workflow

1. **Epistemic Separation:** Every record in `events` stores **Direct Observation** (raw extracted objects/actions), **Cross-Frame Inference** (multi-frame behavioral or movement correlation), and **Uncertainty & Limits** (missing plate IDs, simulated text bounds, zone-only tracking limits). Association levels (`single_observation`, `repeated_observation`, `confirmed_repeated_vehicle_identity`, `uncertain_association`) prevent false identity claims.
2. **Conservative Vehicle Tracking:** Repeated sightings sharing an observed license plate or fleet ID (`KA-04-MN-8821` across `Main Gate` → `Loading Dock South`, `DLV-204` across `North Gate` → `Main Gate`) confirm cross-location continuity. Unidentified lookalikes (`silver car` with obscured plates) emit explicit uncertainty warnings.
3. **5-Tier Severity Hierarchy & Deduplication (`engine/alert_engine.py`):**
   - `Critical`: `midnight_loitering` (non-staff lingering across `>= 2` frames / `>= 180s` during `22:00`–`06:00`), `restricted_zone_entry` (`Server Annex`, `Fuel Depot`, `Restricted Perimeter West`, `Rooftop Helipad`), `emergency_activity` (`smoke`/`sparks`, excluding post-incident `hazard shutdown`).
   - `High` / `Medium` / `Low` / `Informational`: Suspicious cues, night activity, identifiable gate transits, and repeated/unverified vehicle logs.
   - `Loading Dock South` is excluded from `restricted_zones` and negation patterns (`zero people and zero vehicles present`) suppress false alarms.
   - Continuing frames within `cooldown_minutes` append onto active incidents via `_save_or_dedup()` (e.g., `FRM-002`–`FRM-004` → `ALT-0002`; `FRM-031`–`FRM-032` → `ALT-0017`). Operators review trigger reasons, expanded detection evidence, and persist **Acknowledge** / **Resolve** state transitions directly to SQLite.

---

## 4. Grounded AI Evidence Retrieval & Contextual Follow-Ups

`SkyGuardAssistant` (`agents/security_assistant.py`) follows a strict **tool-first architecture**:
1. **Intent & Follow-Up Resolution:** `_identify_intent()` + `ConversationContext` support 3-turn contextual chains (e.g., *"Show all truck events."* → *"Which location had the most?"* → *"Were there any critical alerts there?"*) and natural-language time ranges (*"between 10 PM and midnight"*).
2. **9 Parameterized SQLite Query Tools (`agents/tools.py`):** `search_frames`, `search_detections`, `search_events`, `search_alerts`, `get_location_activity`, `get_vehicle_history`, `get_telemetry`, `get_monitoring_summary`, and `get_alert_evidence`. **No LLM-generated SQL is ever executed.**
3. **Zero-Fabrication Local Mode + Evidence Panel (`pages/ai_assistant.py`):** Works 100% offline without API keys (`local_deterministic` mode); optional `OPENAI_API_KEY` or `GEMINI_API_KEY` only formats already-retrieved JSON. Every UI turn updates the side-by-side **Evidence Panel** (`Latest Tool Verification`, `Supporting Frame References`, `Retrieved Object Detections`, and `Investigation History`), and empty database states explicitly report `0` matching records.

---

## 5. Observed 32-Frame Patrol Metrics & 8-Module Platform Tour

Running `run_patrol_pipeline()` over the 32 simulated frames (`FRM-001`–`FRM-032`) yields:
- **Frames & Telemetry:** 32 frames, 32 synchronized telemetry records across 8 sectors
- **Detections:** 36 objects (17 person sightings, 19 vehicle detections including `KA-04-MN-8821`, `DLV-204`, `KA-09-EF-1190`, `KA-02-GH-5502`)
- **Events & Alerts:** 32 contextual events and 17 alerts linked across 28 `alert_frames` rows (`7` Critical, `0` High in default 24h cycle, `3` Medium, `1` Low, `6` Informational)

| # | Module | Operational Capabilities |
|---|---|---|
| 1 | **Command Center** (`pages/overview.py`) | Posture + Drone Status hero, 6-metric strip, interactive Property Tactical Map (`ui/map_view.py`), Zone Threat Indicators, Critical Incidents, Mission Timeline, and Architecture tab |
| 2 | **Live Drone Operations** (`pages/live_monitoring.py`) | 5-card telemetry HUD (`Mode`, `Zone`, `Altitude`, `Speed & Heading`, `Battery`), Live Flight-Path Map, `[SIMULATED]` observation feed, and `Start` / `Stop` / `Step +1` / `Reset` / `Ingest All 32` |
| 3 | **Event Intelligence** (`pages/event_logs.py`) | Keyword, location, event type, severity, object, and ISO time filters, pagination, and 3-column Epistemic Reasoning Inspector |
| 4 | **Security Incidents** (`pages/security_alerts.py`) | Severity counts, filters, deduplication metadata, expanded frame + detection evidence, `Acknowledge` / `Resolve`, and Incident History |
| 5 | **Frame Investigation** (`pages/frame_explorer.py`) | Searchable frames, extracted detections table, synchronized GPS telemetry, associated events, and Related Security Alerts |
| 6 | **AI Intelligence** (`pages/ai_assistant.py`) | Investigation suggestions, multi-turn chat, follow-up shortcuts, local zero-fabrication badge, and live SQLite Evidence Panel |
| 7 | **Analytics** (`pages/analytics.py`) | Hour/location filters powering 7 light-aerospace Plotly charts including `Zone-Based Threat Heatmap` and repeated/multi-location vehicle tables |
| 8 | **System Diagnostics** (`pages/system_health.py`) | SQLite connectivity, table counts, 19 `idx_*` indexes, `SecurityConfig` rules, health checks, and Runtime vs. Simulated boundary |

---

## 6. Verification Results (43/43 Tests + Live Browser QA)

- **One-Sentence AI Executive Summary & Dynamic Custom Testing:** `SecurityDataTools.get_one_sentence_summary()` surfaces an SQLite-backed summary across Command Center & AI Intelligence; `Live Drone Operations` includes a dynamic custom frame testing drawer (`Ford F150` / midnight alerts / multi-person `guard + intruder` scenes).
- **Automated Pytest Suite (`python -m pytest -v`):** **43 passed, 0 failed, 0 skipped** in `23.94s`:
  - `tests/test_database.py`: 7 passed
  - `tests/test_engine.py`: 9 passed
  - `tests/test_alerts.py`: 7 passed
  - `tests/test_assistant.py`: 11 passed
  - `tests/test_dashboard.py`: 9 passed
- **Patch Hygiene (`git diff --check`):** Exited `0` with zero trailing-whitespace or patch errors and zero secrets/`.db` files exposed.
- **Live Browser QA (Headless Edge + Playwright against `http://localhost:8501`):**
  - Verified all 8 SKYGUARD 2.0 modules + `Project Architecture & Spec` tab, `Reset -> Start -> Stop -> Ingest All 32 -> Refresh` persistence, Custom Simulated Frame Testing (`Ford F150`, Midnight Intruder), Event/Frame filtering, Security Incidents evidence inspection, Analytics (`7` charts), AI 5-turn follow-up queries + Evidence Panel, and `390×844` mobile layout (`0px` horizontal overflow) with `PAGE ERRORS: []` and `CONSOLE ERRORS: []`.
- **Walkthrough Video Package (`SKYGUARD_FINAL_SUBMISSION/SKYGUARD_2_0_Walkthrough_FINAL.mp4`):** Continuous `1920×1080` (`16:9`, `30 fps`, `03:40.43`) Light Aerospace walkthrough matching the cleaned sidebar UI (`MISSION PROFILE` card removed), featuring a 3-slide animated assignment sequence (Title -> `THE CHALLENGE` -> `OUR SOLUTION — SKYGUARD 2.0`), subtitle-driven walkthrough across all 8 modules and Antigravity IDE/`pytest`, comfortable ambient background music (no voiceover required), synchronized [skyguard_2_0_subtitles.srt](../SKYGUARD_FINAL_SUBMISSION/skyguard_2_0_subtitles.srt), thumbnail, and [VIDEO_WALKTHROUGH_OUTLINE.md](VIDEO_WALKTHROUGH_OUTLINE.md).

---

## 7. AI Tool Usage, Prompts & Manual Engineering Interventions

Per the FlytBase evaluation rubric, AI tools were directed step-by-step across schema design, modular implementation, debugging, and verification:
- **Initial Architecture Prompt:** Focused on schema-first SQLite design (`frames`, `telemetry`, `detections`, `events`, `alerts`, `alert_frames`), deterministic local `SecurityDataTools` before optional LLM phrasing, and strict separation between `Observation`, `Inference`, and `Uncertainty`.
- **Where AI Generated Draft Code & Where I Manually Intervened:**
  1. **Alert Rules & False-Alarm Suppression (`engine/alert_engine.py`):** Removed `Loading Dock South` from `restricted_zones` so daytime fleet deliveries do not trigger false intrusions, and added `loitering_min_duration_seconds` (`180s`) so transient walks do not falsely escalate.
  2. **Multi-Person Intrusion Security Fix (`engine/detector.py`):** Fixed an early loop return where `"security guard spotted an intruder"` classified only `"guard"` and suppressed intrusion escalation.
  3. **Ford F150 & Pickup Parsing (`engine/detector.py`):** Added specific `Ford F150` / `F-150` / `pickup` vehicle specs so FlytBase-style inputs match cleanly while keeping unknown lookalike vehicles conservatively unconfirmed.
  4. **Zero-Fabrication Guardrails (`agents/security_assistant.py`, `pages/ai_assistant.py`):** Enforced SQLite-only tool retrieval, live Evidence Panel citation display, and honest `0`-record reporting when the database is empty.

---

## 8. Known Limitations & Production Roadmap

- **Current Scope Limitations:**
  1. Simulated text descriptions substitute for live CV/VLM inference; no synthetic drone images or video feeds are generated.
  2. Multi-frame loitering relies on zone continuity and temporal rules rather than visual Re-ID tracklets.
  3. Single-node SQLite targets edge/prototype deployments rather than concurrent multi-drone clusters.
- **Production Evolution:** YOLOv8/RT-DETR + ANPR OCR + VLM captioning on live RTSP/WebRTC feeds; ByteTrack Re-ID + PostGIS polygons; PostgreSQL/TimescaleDB + Redis/Kafka streaming; native FlytBase Cloud API dispatch.
