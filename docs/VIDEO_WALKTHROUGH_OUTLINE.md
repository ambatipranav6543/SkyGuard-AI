# SkyGuard AI — 5-to-8-Minute Hiring Demo Video Walkthrough Outline

**Target Audience:** FlytBase Engineering & Product Hiring Team  
**Recommended Length:** 6–7 minutes

---

### 0:00 – 0:45 | Introduction & Problem Framing
- Introduce **SkyGuard AI**, an Agentic Drone Security Analyst prototype for docked commercial property drones.
- Explain the core engineering goal: turning raw frame descriptions + telemetry into **explainable, SQLite-grounded security intelligence** without hallucination or alert fatigue.
- Clearly state that frame observations are simulated text descriptions (not live CV).

### 0:45 – 1:45 | Architecture & Database Walkthrough
- Briefly show the 5-layer architecture in `README.md` (`simulator/` -> `engine/` -> `database/` -> `agents/` -> `pages/`).
- Highlight the 6 SQLite tables (`frames`, `telemetry`, `detections`, `events`, `alerts`, `alert_frames`) and 19 B-tree indexes.
- Point out **Observation vs. Inference vs. Uncertainty** and why two similar-looking vehicles without plates are never blindly merged.

### 1:45 – 3:15 | Dashboard Tour: Overview & Live Monitoring
- Open **Overview**: walk through live SQLite KPIs, the Red `CRITICAL ALERT ACTIVE` status banner, Plotly Event Timeline, and recent alerts.
- Open **Live Monitoring**: click **Reset to Frame 0**, click **Step +1 Frame** twice to show real-time ingestion, GPS scatter plot, altitude/battery telemetry, and latest detections, then click **Ingest All 32 Frames**.

### 3:15 – 4:30 | Security Alerts, Deduplication & Frame Explorer
- Open **Security Alerts**: show the 5-level severity scale (`Critical` to `Informational`), expand `ALT-0002` (`midnight_loitering` at Main Gate) to show how `FRM-002`, `FRM-003`, and `FRM-004` were merged into one alert instead of spamming 3 duplicates.
- Click **Acknowledge** on an alert to demonstrate live SQLite status persistence.
- Jump to **Frame Explorer** and filter for `truck` -> inspect `FRM-009` (`blue truck`, `KA-04-MN-8821`) and its synchronized drone telemetry.

### 4:30 – 6:00 | Grounded Agentic AI Assistant & Empty-DB Honesty
- Open **AI Security Assistant**:
  1. Ask: `"Show all truck events."` -> highlight exact counts and frame IDs (`FRM-009`, `FRM-012`, etc.).
  2. Follow up: `"Which location?"` -> show `ConversationContext` grouping the previous SQLite records by zone.
  3. Ask: `"Were there any midnight alerts?"` -> followed by `"Why was this alert generated?"`.
  4. Click **Clear DB (Empty State)** in the sidebar and ask `"What objects were detected?"` -> prove the assistant reports `0` records instead of fabricating data, then click **Reload 32-Frame Demo**.

### 6:00 – 7:00 | Analytics, System Health, Testing & Production Next Steps
- Briefly show **Analytics** (hour/zone filters + Plotly charts) and **System Health** (19 active indexes, rule thresholds, local fallback mode).
- Mention the **34 passing automated pytest checks** + live headless browser verification.
- Close with production upgrades: YOLOv8 + ANPR OCR, ByteTrack Re-ID, PostGIS geofences, and FlytBase Cloud API dispatch.
