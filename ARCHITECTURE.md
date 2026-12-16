# Architecture & Design Decisions

> Updated collaboratively before implementation. Keep in sync with `SPEC.md`, `CLAUDE.md`, and `GEMINI.md`.

## 1. Problem Restatement (No Hidden Assumptions)
Build a networked, real-time **Computer Resource Monitoring System** (similar to Windows Task Manager across multiple machines) supporting **Windows and Linux** (plus macOS for local development):
- Monitor multiple computers simultaneously: overall CPU %, per-logical-CPU %, total RAM (used MB/GB + %), and selected processes (matched by name or executable path, reporting aggregated CPU % and RAM MB/% plus per-PID breakdown).
- Support independent per-computer configurations (monitored processes, polling interval, total CPU threshold, per-logical-CPU thresholds, computer RAM threshold, per-process CPU & RAM thresholds).
- Detect threshold violations in real time, show clear visual warnings in the UI, and persist anomaly events (time, computer, process/CPU, anomaly type, measured/peak value) even when the dashboard is closed.
- Provide Overview and Computer Details views plus filterable Event History (by computer, process, anomaly type, and time range).
- Handle network disconnections and automatic reconnections cleanly (`Connected` / `Disconnected` status).
- Deliver source code, run instructions, a 2+ computer demo with a triggered anomaly, Module/Class/Sequence diagrams, architecture rationale, and AI interaction records.

## 2. Language & Tech Stack Choice (and Why)
- **Topology:** 3-tier (**Stateless Agent** on each monitored host → **Central Server** with collector, anomaly detector & DB → **Web Dashboard**).
  - *Why 3-tier:* Guarantees overnight anomaly persistence when the browser/dashboard is closed, keeps the UI stateless, and centralizes all configuration.
- **Communication (Server ↔ Agent):** **Pull** over HTTP (JSON).
  - *Why Pull:* Maps directly to "Add computers for monitoring" (Name + Host/IP:Port), keeps agents stateless and tiny (no bidirectional config-sync bugs), and makes disconnect/reconnect detection straightforward via request timeouts and retry loops.
- **Agent & Central Server:** **Python 3.11+ (`FastAPI` + `uvicorn` + `httpx` + `psutil`)**
  - *Under the hood & rationale:* `psutil` is C-backed and calls native Win32 APIs on Windows and `/proc` on Linux with an identical cross-platform API. `FastAPI` runs on async ASGI (`Starlette`/`uvicorn`) with Rust-backed `Pydantic v2` validation — ideal for I/O-bound concurrent polling and real-time UI updates.
  - *GIL & Scalability trade-off:* Python's GIL limits multi-threaded pure-Python CPU work, which is not a bottleneck here because polling, DB I/O, and JSON/WebSocket push are ~95%+ I/O-bound and threshold math takes microseconds. A single async process comfortably monitors ~300–500 nodes at a 2s interval. Scaling beyond ~500–1,000 nodes or sub-second telemetry would shift to Push + message broker (Kafka/NATS), multi-process/Go/Rust collectors, and a time-series DB (TimescaleDB/Prometheus).
- **Persistence:** **SQLite (WAL mode)** stored locally inside the project data directory.
  - *Trade-off:* Zero external setup, C-backed, fast indexed filtering for event history, self-contained in the repo folder. Isolated behind a Repository layer so it can be swapped for PostgreSQL/TimescaleDB at higher scale.
- **Frontend Dashboard:** **React + TypeScript (Vite)**
  - *Trade-off:* Strong typing aligned with backend schemas, clean real-time component updates, fast hot-reload for live interview edits.

## 3. Modules & Interfaces (High-Level)
- **`agent/` (Cross-platform Monitoring Agent):**
  - `MetricsCollector` (`psutil` wrapper): collects total CPU %, per-logical-CPU %, total/used/percent RAM, and process list (name, exe path, PID, normalized CPU %, RAM MB & %).
  - HTTP API (`FastAPI`): `GET /health`, `GET /system-info`, `GET /processes`, `GET /metrics`.
- **`server/` (Central Monitoring Server):**
  - `PollerService`: async background loop polling each configured computer concurrently (`asyncio` + `httpx`), tracking `Connected`/`Disconnected` state and auto-reconnecting.
  - `AnomalyDetector`: evaluates per-computer, per-core, and per-process thresholds using **edge-triggered episodes** (opens an anomaly event on breach, updates peak value while active, closes/recovers when metric drops below threshold).
  - `Repository` (SQLite): persists computer configs, monitored process configs, thresholds, and anomaly event history with filtered queries.
  - `Api & Realtime Hub`: REST API for CRUD (computers, processes, thresholds, event history) + live push to dashboard (transport TBD: WebSocket recommended).
- **`frontend/` (Web Dashboard):**
  - Overview page (computer cards/table, connection status, live CPU/RAM, active anomaly badges, Add Computer modal).
  - Computer Details page (overall + per-core CPU bars/charts, RAM gauge, monitored processes table with expandable PID breakdown, threshold editor, active anomalies, scoped event history).
  - Event History page (filterable by computer, process, anomaly type, and time range).

## 4. Data Structures, Complexity & Constraints
- **Process Aggregation:** Processes matched by `name` or `executable` (case-insensitive on Windows). Multiple PIDs matching a rule are aggregated (`sum(cpu_percent)`, `sum(ram_mb)`, `instance_count`, `pids[]`) in O(P) per poll where P is running process count.
- **CPU Normalization:** Task-Manager convention — per-process CPU normalized to `0–100%` of total machine capacity across Windows and Linux (to be empirically verified on target OSes).
- **Anomaly State Map:** In-memory dictionary keyed by `(computer_id, metric_key)` tracking active episode ID and peak value — O(1) lookup per metric check, preventing overnight alert storms.
- **Event History Indexes:** SQLite composite indexes on `(computer_id, timestamp)`, `(anomaly_type, timestamp)`, and `(process_name, timestamp)` for fast filtered queries.

## 5. Edge Cases & Verification Plan
- **Process not running:** Display `Not Running` (`0% CPU`, `0 MB RAM`), do not crash or emit false threshold alerts.
- **Process restarts (PID change):** Matching by name/executable survives PID changes seamlessly.
- **Network disconnect / agent crash:** After timeout/failure threshold, mark computer `Disconnected` in UI without blocking other computers' polling; automatically flip back to `Connected` when agent responds.
- **Dashboard closed overnight:** Verify Central Server continues polling and logging anomaly events while zero browser tabs are open, then verify events appear on reopen.
- **CPU normalization verification:** Cross-check `psutil` process CPU calculation on both Linux and Windows (and macOS) using a controlled CPU stress script to ensure 0–100% Task-Manager normalization is accurate.
- **Multi-Machine Runtime & Demo Setup:** Mac runs Central Server + Dashboard + 1–2 real Linux Agent containers via OrbStack (`docker-compose.yml`), while a Windows PC on the same home Wi-Fi runs the portable `agent/` folder via `start_agent.bat` (monitored by LAN IP:port). Native `.venv` supports zero-install local dev on Mac. Includes `scripts/stress.py` to trigger controlled CPU/RAM threshold violations on demand. See `docs/demo_architecture.md`.
- **Realtime Server → Dashboard Transport:** WebSocket push (with REST endpoints for CRUD and initial load). 
