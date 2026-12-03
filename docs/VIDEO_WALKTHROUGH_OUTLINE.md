# SKYGUARD 2.0 — 5-to-8-Minute Hiring Demo Video Walkthrough Outline

**Target Audience:** FlytBase Engineering & Product Hiring Team<br/>
**Recommended Length:** 6–7 minutes<br/>
**UI Version Covered:** SKYGUARD 2.0 Light Aerospace Operations Platform

---

### 0:00 – 0:45 | Introduction, Mission Framing & Simulation Disclosure
- Introduce **SKYGUARD 2.0 — Autonomous Aerial Intelligence Operations Platform**, built for commercial drone-in-a-box perimeter monitoring.
- Highlight the top **Mission Control Bar** (`POSTURE`, `DRONE LINK`, `SESSION`, open alert notification pill, and `Ambati Pranav` profile) and custom Light Aerospace layout (`#F5F6F3` / `#FFFFFF` / `#F07836` / `#557D99`).
- **Disclose upfront:** Drone observations are clearly labeled `[SIMULATED]` text packets with synthetic GPS/altitude telemetry (`simulator/drone_simulator.py`), not live CV video processing.

---

### 0:45 – 1:45 | Architecture, Database Schema & Reasoning Model
- Open the **Project Architecture & Spec** tab inside **Command Center** to showcase the **6-Stage Operational Pipeline** (`Simulator -> Detector -> Context -> Alert Engine -> SQLite Index -> Agentic AI`).
- Highlight the 6 relational SQLite tables (`frames`, `telemetry`, `detections`, `events`, `alerts`, `alert_frames`) and 19 B-tree `idx_*` indexes.
- Explain strict **Observation vs. Inference vs. Uncertainty** separation and conservative vehicle tracking (`KA-04-MN-8821` / `DLV-204` confirmed vs. obscured-plate lookalikes never falsely merged).

---

### 1:45 – 3:00 | Command Center & Live Drone Operations
- Walk through **Command Center**:
  - Top Posture Hero (`CRITICAL THREAT POSTURE`) & Active Drone Status (`SKYGUARD-DRONE-01 · HOVER_INSPECT`).
  - Compact 6-metric strip (`32` frames, `36` detections, `17` people, `19` vehicles, `17` active alerts, `7` critical).
  - Centerpiece **Property Tactical Map & Threat Overlay** showing `ZONE_MAP` rectangles, restricted perimeter zones, telemetry trajectory, drone marker + GPS coordinates, `Zone-Level Threat Indicators`, and **Mission Timeline**.
- Switch to **Live Drone Operations**:
  - Click **Reset to Frame 0**, step through **`Step +1 Frame`** twice (or run **Start Patrol** / **Stop Patrol**) to demonstrate live 5-card HUD (`Mode`, `Zone`, `Altitude`, `Speed & Heading`, `Battery`), real-time trajectory buildup, and `[SIMULATED]` observation feed, then click **Ingest All 32 Frames**.

---

### 3:00 – 4:15 | Event Intelligence, Security Incidents & Frame Investigation
- Open **Event Intelligence**: filter for `truck` to show the **Epistemic Reasoning Inspector** comparing `Direct Observation`, `Cross-Frame Inference`, and `Uncertainty & Limits`.
- Open **Security Incidents**: inspect `ALT-0017` / `ALT-0002` (`midnight_loitering` deduplicated across supporting frames) and expand **Inspect Supporting Evidence** to view both frame descriptions and extracted **Detection Evidence** with confidence scores. Click **Acknowledge** to prove live SQLite persistence.
- Open **Frame Investigation**: select `FRM-009` (`blue truck`, `KA-04-MN-8821`) to show synchronized GPS/altitude/battery telemetry, detections, associated events, and linked **Related Security Alerts**.

---

### 4:15 – 5:45 | AI Intelligence Workspace & Evidence Panel
- Open **AI Intelligence** and highlight the **LOCAL DETERMINISTIC · SQLITE GROUNDED** (`ZERO FABRICATION`) workspace:
  1. Ask `"Show all truck events."` → point out both the structured response AND the live right-hand **Evidence Panel** populating `Tool Executed`, `Supporting Frame References` (`FRM-009`, `FRM-012`, `FRM-016`, `FRM-020`, `FRM-021`, `FRM-027`), `Retrieved Object Detections`, and `Investigation History`.
  2. Click/enter follow-up `"Which location had the most?"` (`North Gate: 3`) → `"Were there any critical alerts there?"` (`0`).
  3. Ask `"What happened between 10 PM and midnight?"` (`FRM-029`–`FRM-032`).
  4. Click **Clear DB (Empty State)** in the sidebar and ask `"What objects were detected?"` to prove zero fabrication, then restore with **Reload 32-Frame Demo**.

---

### 5:45 – 6:45 | Analytics, System Diagnostics, QA & Roadmap
- Open **Analytics**: adjust `Patrol Hour Filter (24h)` / `Filter Locations` and show the **Zone-Based Threat Heatmap**, Patrol Activity Trend, Detection Distribution, People vs. Vehicle split, and `Confirmed Repeated Vehicles` / `Multi-Location Vehicles` tabs.
- Open **System Diagnostics**: highlight live SQLite connection, 6 table counts, 19 active indexes, `SecurityConfig` rules, health checks, and operational vs. simulated data boundary.
- Close by summarizing **41/41 passing pytest tests**, clean `git diff --check`, live Playwright QA across all 8 modules + `390×844` mobile (`0` horizontal overflow, `0` console/page errors), and production next steps (YOLOv8/ANPR, ByteTrack Re-ID, PostGIS, FlytBase Cloud API).
