# SKYGUARD 2.0 — Autonomous Aerial Intelligence Operations Platform

> **FlytBase Agentic AI Engineer Hiring Assignment**<br/>
> **Live Demo:** https://skyguard-ai-pranav.streamlit.app/ | **GitHub:** https://github.com/ambatipranav6543/SkyGuard-AI | **Developer:** Ambati Ganga Siva Sai Pranav
>
> A light-mode Aerospace SaaS & Modern Mission Control platform backed by SQLite telemetry, multi-frame detection & epistemic reasoning, deduplicated security incident rules, a grounded AI Intelligence investigation workspace with live evidence panels, and 8 interactive operational modules.

---

## 1. Project Overview & Problem Statement

Commercial and industrial facilities increasingly rely on docked autonomous drones ("drone-in-a-box") for scheduled perimeter patrols and rapid incident inspection. Raw telemetry and frame logs alone overwhelm human operators: teams need an intelligent analyst that:
1. Correlates every observation with exact drone GPS/altitude telemetry and timestamps.
2. Maintains cross-frame context (for example, detecting loitering across consecutive frames rather than single-frame snapshots).
3. Separates **direct observation**, **cross-frame inference**, and **epistemic uncertainty** (refusing to claim two similar-looking vehicles are physically identical without a verified identifier).
4. Prevents alert fatigue through cooldown windows and active-incident frame aggregation.
5. Answers operator questions from verified database records with supporting frame IDs — **never fabricating events**.

**Important Honesty Notice:** SkyGuard AI simulates drone perception using clearly labeled `[SIMULATED]` text-based frame descriptions and synthetic telemetry (`simulator/drone_simulator.py`). It does **not** run live computer vision on raw video streams.

---

## 2. Feature Specification

- **32-Frame 24-Hour Drone Patrol Simulator (`simulator/drone_simulator.py`):** Covers normal daytime operations, blue trucks, delivery vans/trucks, people, midnight gate loitering (`FRM-002`–`FRM-004`, `FRM-031`–`FRM-032`), unauthorized restricted-zone entries (`Server Annex`, `Fuel Depot`, `Restricted Perimeter West`), verified repeated vehicles (`KA-04-MN-8821`, `DLV-204`), unverified lookalike vehicles with obscured plates, and an emergency hazard (`FRM-022`).
- **Modular Detection & Context Engine (`engine/detector.py`, `engine/context_tracker.py`):** Negation-aware extraction of object types, colors, license plates/fleet IDs, clothing, carried items, and behaviors; strict frame-to-telemetry validation; and Observation / Inference / Uncertainty separation.
- **Configurable Alert Engine (`engine/alert_engine.py`, `config.py`):** 5-level severity scale (`Critical`, `High`, `Medium`, `Low`, `Informational`), configurable thresholds and keywords in `SecurityConfig`, supporting frame traceability (`alert_frames`), and duplicate alert prevention via cooldown windows and incident resolution.
- **Indexed SQLite Persistence & Pagination (`database/schema.py`, `database/repository.py`):** 5 core tables (`frames`, `telemetry`, `detections`, `events`, `alerts`) plus normalized `alert_frames` join table, 19 `idx_*` B-tree indexes, paginated query helpers, multi-location vehicle SQL, and idempotent re-ingestion (`delete_frame_derived_records`).
- **SQLite-Grounded Agentic AI Assistant (`agents/tools.py`, `agents/security_assistant.py`):** Intent identification -> 9 standardized parameterized query tools (`search_frames`, `search_detections`, `search_events`, `search_alerts`, `get_location_activity`, `get_vehicle_history`, `get_telemetry`, `get_monitoring_summary`, `get_alert_evidence`) -> multi-turn `ConversationContext` (e.g., `"Show all truck events."` → `"Which location had the most?"` → `"Were there any critical alerts there?"`) -> natural-language time-range parsing (`"between 10 PM and midnight"`) -> local deterministic fallback + optional `OPENAI_API_KEY` / `GEMINI_API_KEY`.
- **Light Aerospace Mission Control 8-Module Platform (`app.py`, `pages/`, `ui/`):** Editorial off-white (`#F5F6F3`) & pure-white (`#FFFFFF`) workspace with Deep Graphite (`#202522`) typography, Aerospace Orange (`#F07836`) and Steel Blue (`#557D99`) accents, top operational mission bar, SVG iconography, and map-centered **Command Center**, **Live Drone Operations**, **Event Intelligence**, **Security Incidents**, **Frame Investigation**, **AI Intelligence** (with live Evidence & Retrieved Records panel), **Analytics** (7 Plotly charts including Zone-Based Threat Heatmap), and **System Diagnostics**.

---

## 3. System Architecture

```mermaid
flowchart TD
    SIM["Drone Patrol Simulator\n(32 labeled frames + GPS/altitude telemetry)"] --> DET["Object Detector\n(engine/detector.py)"]
    DET --> CTX["Context Reasoning Engine\n(Observation / Inference / Uncertainty)"]
    CTX --> ALERT["Configurable Alert Engine\n(5-level severity + dedup cooldowns)"]
    CTX --> DB[("SQLite Database\nframes | telemetry | detections | events | alerts | alert_frames")]
    ALERT --> DB
    DB --> TOOLS["Parameterized Query Tools\n(agents/tools.py)"]
    TOOLS --> AGENT["Agentic AI Security Assistant\n(Local Fallback + Optional Env LLM)"]
    DB --> UI["8-Page Dark SOC Streamlit Dashboard\n(app.py + pages/ + Plotly)"]
    AGENT --> UI
```

### Project Layout

```text
SkyGuard-AI/
├── app.py                        # Streamlit entry point & custom dark SOC sidebar
├── config.py                     # Declarative SecurityConfig, ThemePalette, LLMConfig
├── requirements.txt              # Runtime & test dependencies
├── pytest.ini                    # Clean pytest configuration
├── .streamlit/
│   ├── config.toml               # Dark navy/charcoal theme + custom nav setting
│   └── secrets.toml.example      # Template for optional API keys
├── simulator/
│   └── drone_simulator.py        # 32 simulated patrol frames & synchronized telemetry
├── database/
│   ├── schema.py                 # DDL for 6 tables + 19 B-tree indexes
│   └── repository.py             # CRUD, deduplication & indexed search queries
├── engine/
│   ├── detector.py               # Negation-aware text observation parser
│   ├── context_tracker.py        # Telemetry alignment & multi-frame reasoning
│   └── alert_engine.py           # Configurable rules & duplicate prevention
├── agents/
│   ├── tools.py                  # Controlled, parameterized SQLite tools
│   └── security_assistant.py     # Intent planner, follow-up context & grounded Q&A
├── pages/
│   ├── overview.py               # Page 1: KPIs, status banner, timeline & incidents
│   ├── live_monitoring.py        # Page 2: Start/Stop/Step patrol & GPS telemetry
│   ├── event_logs.py             # Page 3: Searchable event & reasoning logs
│   ├── security_alerts.py        # Page 4: 5-level alert triage & evidence frames
│   ├── frame_explorer.py         # Page 5: Indexed frame, telemetry & detection view
│   ├── ai_assistant.py           # Page 6: Chat-based grounded AI analyst
│   ├── analytics.py              # Page 7: Plotly charts with hour & zone filters
│   └── system_health.py          # Page 8: DB, index, rule & LLM diagnostics
├── ui/
│   ├── styles.py                 # Enterprise dark navy/charcoal CSS & Plotly styling
│   └── data_service.py           # Safe single-boot DB init & incremental stepping
├── docs/
│   ├── HIRING_ASSIGNMENT_REPORT.md
│   ├── SkyGuard_AI_Hiring_Assignment_Report.pdf
│   └── VIDEO_WALKTHROUGH_OUTLINE.md
└── tests/
    ├── test_database.py          # 6 tests
    ├── test_engine.py            # 7 tests
    ├── test_alerts.py            # 7 tests
    ├── test_assistant.py         # 8 tests
    └── test_dashboard.py         # 6 tests
```

---

## 4. Technology Stack & Justification

| Component | Choice | Why Chosen |
|---|---|---|
| Language | Python 3.11 | Rich ecosystem for data, testing, and AI agent orchestration |
| UI & Visualization | Streamlit + Plotly | Rapid multi-page SOC dashboard with interactive dark charts |
| Persistence | SQLite 3 | Zero-config ACID relational DB with foreign keys and B-tree indexes |
| Analytics | Pandas | Clean tabular filtering, time grouping, and Plotly integration |
| AI / Agent Layer | Deterministic Tool Pipeline + Optional OpenAI/Gemini | Guarantees zero hallucination and 100% offline execution without paid keys |
| Testing | Pytest + Streamlit `AppTest` + Playwright | Verifies DB, engine, alerts, assistant, and live browser UI end-to-end |

---

## 5. Database Design (`database/schema.py`)

- **`frames`**: `frame_id` (PK), `timestamp`, `camera_id`, `location`, `description`, `event_classification`, `confidence`, `is_simulated`, `raw_metadata`.
- **`telemetry`**: `telemetry_id` (PK), `frame_id` (UNIQUE FK -> `frames`), `timestamp`, `drone_id`, `camera_id`, `location`, `altitude_m`, `latitude`, `longitude`, `battery_pct`, `heading_deg`, `speed_mps`, `flight_mode`.
- **`detections`**: `detection_id` (PK), `frame_id` (FK -> `frames`), `timestamp`, `location`, `object_type`, `object_label`, `color`, `identifier`, `attributes_json`, `confidence`, `epistemic_status`.
- **`events`**: `event_id` (PK), `frame_id` (FK -> `frames`), `timestamp`, `location`, `event_type`, `severity`, `summary`, `observation_notes`, `inference_notes`, `uncertainty_notes`, `related_identifier`, `confidence`.
- **`alerts`**: `alert_id` (PK), `rule_name`, `severity` (`Critical`/`High`/`Medium`/`Low`/`Informational`), `status` (`open`/`acknowledged`/`resolved`), `title`, `description`, `timestamp`, `last_updated_at`, `location`, `reason`, `recommended_action`, `dedup_key`, `supporting_frame_ids_json`.
- **`alert_frames`**: Composite PK `(alert_id, frame_id)` linking alerts to exact supporting frames with cascading deletes.
- **Indexes:** 19 `idx_*` indexes covering timestamps, locations, classifications, object types, vehicle identifiers, deduplication keys, and alert-frame joins.

---

## 6. Detection, Reasoning & Alert Rules

### Detection Logic (`engine/detector.py`)
- Matches specific vehicle patterns (`delivery van`, `delivery truck`, `truck`, `car`/`sedan`/`suv`) before generic terms, and extracts people (`person`, `guard`, `employee`, `driver`, `technician`, `intruder`).
- Enforces **negation awareness** (`no people`, `zero vehicles`) to prevent false positives.
- Extracts license plates (`[A-Z]{2}-\d{2}-[A-Z]{1,2}-\d{3,4}`), fleet IDs (`DLV-204`), clothing, carried items, and behavior cues sorted by text occurrence.

### Alert Rules (`config.py` + `engine/alert_engine.py`)
1. **Emergency Activity (`Critical`):** Matches configured emergency keywords (`smoke`, `sparks`, `fire`, `beacon flashing`, `emergency`), excluding post-incident `"hazard shutdown"` inspections.
2. **Restricted Zone Entry (`Critical` / `High`):** Unauthorized person or vehicle entering configured `restricted_zones` (`Server Annex`, `Fuel Depot`, `Rooftop Helipad`, `Restricted Perimeter West`).
3. **Midnight Loitering (`Critical`):** Non-staff person near configured `gate_zones` (`Main Gate`, `North Gate`) during `22:00`–`06:00` across `>= 2` frames spanning `>= 180` seconds with lingering cues.
4. **Suspicious Activity (`High` / `Medium`):** Configurable suspicious cues (`obscured`, `unreadable`, `headlights off`, `flashlight`, `climbed`, `scaling`, `crouched`, `forced entry`), excluding benign public-road glare.
5. **Night Activity (`Medium` / `Low`):** Routine after-hours activity not already escalated (`Low` for identifiable gate vehicles, `Medium` otherwise).
6. **Repeated Vehicle Observation (`Informational`):** Confirms physical repeat sightings **only** when a plate/fleet ID matches; attribute-only matches (`silver car` without a plate) are logged with `"Physical identity is NOT confirmed"`.

**Duplicate Prevention:** Active non-resolved alerts matching `dedup_key` within `cooldown_minutes` absorb new supporting frame IDs instead of creating duplicate alerts. Once resolved or after cooldown expiry, a new incident creates a new alert.

---

## 7. Agentic AI Assistant & AI Tool Usage

- **Pipeline:** `Intent Identification` -> `Controlled Tool Selection` -> `Parameterized SQLite Queries` -> `ConversationContext Follow-up Resolution` -> `Structured Response` -> `Optional LLM Synthesis`.
- **Safety:** The LLM never writes or runs SQL. When `OPENAI_API_KEY` or `GEMINI_API_KEY` is absent, the local deterministic engine handles 100% of queries without network calls.
- **AI-Assisted Engineering Review:** AI assistance was used to draft the initial alert rule priority/deduplication structure (`engine/alert_engine.py`), followed by manual engineering review of edge cases (removing `Loading Dock South` from `restricted_zones` to avoid false delivery alerts, enforcing `loitering_min_duration_seconds`, and verifying obscured-plate uncertainty handling) and full unit test coverage.

---

## 8. Test Cases & Actual Results

All **43 automated tests** across 5 test modules pass with **0 failures** and **0 warnings**:

- `tests/test_database.py` (7 tests): Schema/index creation, empty DB handling, frame/telemetry CRUD + cascades, time/object/location searches, conservative vehicle query, alert frame linking, pagination, time-range search, and multi-location vehicle queries.
- `tests/test_engine.py` (9 tests): 32-frame patrol generation, blue truck & `Ford F150` / pickup detection + negation & `guard + intruder` handling, telemetry timestamp validation, midnight loitering & restricted zones, conservative vehicle correlation, full SQLite ingestion, idempotent re-ingestion, and cross-frame association levels.
- `tests/test_alerts.py` (7 tests): Configurable midnight loitering, restricted zones, normal activity zero-false-alerts, confirmed vs. unverified repeated vehicles, cooldown & resolved-incident reopening, evidence linking, 5 severity levels, 32-frame pipeline.
- `tests/test_assistant.py` (11 tests): Object/person counts, truck/repeated/multi-location vehicle queries, midnight & critical alerts + evidence/explanation, location/hotspot/investigation queries, 10 PM–midnight time window, 3-turn contextual follow-up chain, standardized reusable tools, one-sentence summary, empty DB honesty, out-of-scope refusal.
- `tests/test_dashboard.py` (9 tests): Single-seed non-duplication, all 8 pages rendering without exceptions, empty-DB resilience across all 8 pages, Live Drone Operations step & custom frame simulation, One-Sentence Executive Summary, AI Intelligence chat + Evidence Panel, Alert Acknowledge SQLite update, SKYGUARD 2.0 Light Aerospace Command Center & Zone-Based Threat Heatmap, and Frame Investigation alert linkage.

Additionally, live headless Microsoft Edge + Playwright verification against `streamlit run app.py` confirmed all 8 operational modules, `Project Architecture & Spec` tab, top mission control bar, interactive property map, Live Drone Operations controls, Event Intelligence pagination, Security Incidents Acknowledge/Resolve + detection evidence, Frame Investigation, Analytics (7 Plotly charts including Zone-Based Threat Heatmap), 5 live AI Intelligence prompts + Evidence Panel, System Diagnostics, and mobile viewport (`390x844`, `0px` horizontal overflow) rendered with `0` page/console errors.

---

## 9. Limitations, Assumptions & Future Improvements

### Limitations & Assumptions
- Frame descriptions are simulated text inputs, not outputs from a live vision-language or YOLO model.
- Multi-frame loitering relies on zone-level continuity rather than biometric/re-ID embeddings.
- SQLite is single-node local storage, ideal for single-site edge/prototype deployments.

### Scalability & Future Production Improvements
1. **Real Vision Pipeline:** Replace `FrameObjectDetector` with YOLOv8/RT-DETR + ANPR (license plate OCR) + VLM scene captioning on RTSP/WebRTC drone feeds.
2. **Spatial & Re-ID Tracking:** Add DeepSORT/ByteTrack tracklets and geofence polygons (Shapely/PostGIS) instead of zone names.
3. **Production Storage & Streaming:** Migrate from local SQLite to PostgreSQL/TimescaleDB + Redis Streams / Kafka for multi-drone fleets.
4. **FlytBase SDK Integration:** Connect directly to FlytBase Cloud APIs for real-time telemetry WebSockets and automated return-to-dock / spot-hover dispatch.

---

## 10. Local Setup & Streamlit Community Cloud Deployment

### Run Locally
```powershell
git clone <your-repo-url>
cd SkyGuard-AI
python -m pip install -r requirements.txt
python -m pytest -v
python -m streamlit run app.py
```

### Optional LLM API Keys (Environment Variables)
The app works completely without any API key. To optionally enable LLM summaries:
```powershell
$env:OPENAI_API_KEY="your-key"   # or $env:GEMINI_API_KEY="your-key"
python -m streamlit run app.py
```

### Deploy to Streamlit Community Cloud
1. Push the repository to GitHub (ensure `.gitignore` excludes `data/*.db` and `.streamlit/secrets.toml`).
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
3. Select your GitHub repository, branch (`main`), and set **Main file path** to `app.py`.
4. *(Optional)* In **App settings -> Secrets**, add `OPENAI_API_KEY` or `GEMINI_API_KEY` (see `.streamlit/secrets.toml.example`).
5. Click **Deploy**. On first boot, `initialize_demo_data_safely()` populates a fresh SQLite database automatically once without duplicating rows across refreshes.
