# SKYGUARD 2.0 — Video Walkthrough Outline (Subtitle-Guided · Music-Only)

**Target Audience:** FlytBase Engineering & Product Hiring Team<br/>
**Developer:** Ambati Ganga Siva Sai Pranav<br/>
**Final Video Asset:** `SKYGUARD_FINAL_SUBMISSION/SKYGUARD_2_0_Walkthrough_FINAL.mp4` (`1920×1080`, 16:9, 30 fps, `03:40.43` / `220.43s`)<br/>
**Narration Mode:** No voiceover or microphone recording required — continuous bottom-center burned-in English subtitles + synchronized [skyguard_2_0_subtitles.srt](../SKYGUARD_FINAL_SUBMISSION/skyguard_2_0_subtitles.srt) + comfortable ambient background music<br/>
**UI Version Covered:** SKYGUARD 2.0 Light Aerospace Operations Platform (Updated UI without redundant sidebar Mission Profile card)

---

### 0:00.0 – 0:37.8 | Animated 3-Slide Assignment Introduction (Title -> Challenge -> Solution)
- **Slide 1 (`0:00 – 0:10`):** Light Aerospace animated title (`#F5F6F3`, `#F07836`, `#557D99`, white card) displaying **SKYGUARD 2.0 | Autonomous Aerial Intelligence Command Center | FlytBase – Agentic AI Engineer Hiring Assignment | Developed by: Ambati Ganga Siva Sai Pranav**.
- **Slide 2 (`0:10 – 0:27`, 17s):** **THE CHALLENGE** — design an Agentic AI-powered drone security monitoring system to analyze patrol observations and telemetry, detect suspicious activities, generate alerts, and provide a grounded AI investigation assistant.
- **Slide 3 (`0:27 – 0:38`, 11s):** **OUR SOLUTION — SKYGUARD 2.0** — integrated security command center featuring real-time-style patrol monitoring, event investigation, intelligent alert management, SQLite evidence tracking, and a grounded AI assistant (with `[SIMULATED]` perception disclosure).

---

### 0:37.4 – 1:17.3 | Command Center & Live Drone Operations (40.2s)
- Walk through **Command Center**: top Mission Control bar, Threat Posture + Drone Status hero, 6-metric strip, **One-Sentence AI Executive Summary**, **Property Tactical Map & Threat Overlay**, `Zone-Level Threat Indicators`, and **Mission Timeline**.
- Switch to **Live Drone Operations**: click **Reset to Frame 0**, **Step +1 Frame**, **Start Patrol** / **Stop Patrol**, and **Ingest All 32 Frames** to demonstrate live 5-card telemetry HUD (`Mode`, `Zone`, `Altitude`, `Speed & Heading`, `Battery`) and SQLite trajectory indexing.

---

### 1:17.3 – 1:45.9 | Event Intelligence, Security Incidents & Frame Investigation (29.0s)
- Open **Event Intelligence**: filter `truck` events and inspect **Direct Observation**, **Cross-Frame Inference**, and **Uncertainty & Limits** in the 3-column epistemic inspector.
- Open **Security Incidents**: demonstrate 5-tier severity rules and cooldown deduplication (`ALT-0017` midnight loitering), expand **Inspect Supporting Evidence**, and persist live **Acknowledge** state to SQLite.
- Open **Frame Investigation**: filter `truck` -> inspect `FRM-009` simulated text alongside synchronized GPS coordinates, altitude/battery telemetry, detections, and **Related Security Alerts**.

---

### 1:45.9 – 2:22.9 | Custom Simulated Frame Testing (`Ford F150`) & AI Intelligence (37.5s)
- Expand **Custom Simulated Frame Testing** inside **Live Drone Operations**: trigger `Preset: Blue Ford F150` (`FRM-033`) and `Preset: Midnight Intruder` (`FRM-034`, triggering a Critical restricted-zone alert).
- Open **AI Intelligence** (`LOCAL DETERMINISTIC · SQLITE GROUNDED`):
  1. Ask `"Show all truck events."` → inspect the live right-hand **Evidence Panel** (`Tool Executed`, `Supporting Frame References`, `Retrieved Object Detections`, `Investigation History`).
  2. Resolve multi-turn follow-ups `"Which location had the most?"` (`North Gate: 3`) → `"Were there any critical alerts there?"` (`0`).
  3. Trigger **Clear DB (Empty State)** and verify honest `0`-record reporting before reloading the 32-frame patrol.

---

### 2:22.9 – 2:46.5 | Analytics & System Diagnostics (24.0s)
- Open **Analytics**: explore `Patrol Hour Filter (24h)`, location filters, **Zone-Based Threat Heatmap**, Light Aerospace Plotly breakdowns, and conservative `Multi-Location Vehicles` table (`KA-04-MN-8821`, `DLV-204`).
- Open **System Diagnostics**: inspect live SQLite connection, 6 table counts, 19 `idx_*` B-tree indexes, `SecurityConfig` rules, and explicit Runtime vs. Simulated checks.

---

### 2:46.5 – 3:29.4 | Architecture & Antigravity IDE Development Process (43.3s)
- Review **Project Architecture & Spec** 6-stage pipeline and Simulation Boundary cards.
- Transition smoothly into the Light Aerospace Antigravity IDE workspace (`C:\SkyGuard-AI`): inspect modular architecture (`simulator/`, `engine/`, `database/`, `agents/`, `ui/`, `pages/`, `tests/`), initial schema-first prompt, manual bug fixes (`Loading Dock South` exclusion, `guard + intruder` fix, `Ford F150` parser, empty-DB honesty), and live `python -m pytest -v` passing **43/43 checks**.

---

### 3:29.4 – 3:40.4 | Closing Card (11.0s)
- Display the Light Aerospace closing card (**SKYGUARD 2.0 | Autonomous Aerial Intelligence | Designed and Developed by Ambati Ganga Siva Sai Pranav | Thank you for watching.**) with continuous final summary subtitles.
