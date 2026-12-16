# Architecture & Design Decisions

> Deliverable 5 — Concise architecture rationale, module boundaries, and engineering trade-offs.  
> For visual Module, UML Class, and UML Sequence diagrams, open [`docs/design_documentation.html`](docs/design_documentation.html) in any browser (1-click offline viewer).

---

## 1. System Overview & Requirements Summary

This application is a networked, multi-computer Task Manager supporting **Windows and Linux** (plus macOS for local development). It continuously collects:
- **Host CPU & Memory:** Total CPU %, individual logical-CPU %, and RAM usage (`MB`/`GB` + `%`).
- **Process Monitoring:** Selected processes matched by name or executable path, reporting aggregated CPU % and RAM `MB`/`%` plus an expandable per-PID breakdown.
- **Thresholds & Persistence:** Per-computer, per-logical-CPU, and per-process thresholds with clear red visual warnings and persistent anomaly event history recorded even when all browser tabs are closed.
- **Fault Tolerance:** Independent per-host polling with automatic `Connected` / `Disconnected` status transitions and seamless recovery.

---

## 2. Topology & Technology Trade-Offs

| Decision | Choice | Why This Choice | Scaling Ceiling & Next Step |
| :--- | :--- | :--- | :--- |
| **System Topology** | **3-Tier** (`Agent` → `Central Server + SQLite` → `Web Dashboard`) | Keeping collection, thresholding, and storage inside an always-on Central Server guarantees overnight event recording when the browser is closed and keeps the UI stateless. | Add high-availability Central Server replicas behind a load balancer if single-server uptime SLA demands it. |
| **Server ↔ Agent Protocol** | **Pull over HTTP/JSON** | Maps naturally to adding computers by `Host/IP:Port`, keeps Agents tiny and stateless (zero bidirectional config-sync bugs), and simplifies disconnect detection via HTTP timeouts. | Switch to Agent-initiated Push (gRPC / MQTT) if monitored hosts sit behind NAT firewalls or scale past ~500 nodes. |
| **Backend Language & Stack** | **Python 3.11+ (`FastAPI`, `uvicorn`, `httpx`, `psutil`)** | `psutil` wraps native Win32 APIs and Linux `/proc` behind one C-backed API. `FastAPI` + `uvicorn` run non-blocking `asyncio` I/O, and `Pydantic v2` validates payloads in Rust. | Python's GIL is **not** a bottleneck here (~95%+ I/O-bound; threshold checks take microseconds), comfortably handling ~300–500 nodes at a 2s poll interval. Beyond ~1,000 nodes: shard workers or move collectors to Go/Rust + Kafka/NATS. |
| **Persistence** | **SQLite (`WAL` mode)** in `data/monitor.db` | Zero-setup, C-backed, concurrent readers + writer via Write-Ahead Logging, and composite indexes for instant filtered history queries. Encapsulated behind `Repository`. | Swap `Repository` implementation for PostgreSQL + TimescaleDB for multi-writer horizontal scaling or long-term time-series retention. |
| **Realtime UI Transport** | **REST (CRUD/History) + WebSocket (`/ws/live`)** | REST keeps mutations (`POST`/`PUT`/`DELETE`) and filtered pagination explicit; WebSocket pushes instant live telemetry snapshots and updates with zero client polling overhead. | Add Pub/Sub fan-out (Redis) if running multiple Dashboard API replicas. |
| **Frontend Stack** | **React 18 + TypeScript + Vite** | Strict TypeScript contracts aligned with Pydantic schemas, modular operational UI, lightweight zero-dependency SVG sparklines, and fast dev builds. | Zero extra changes needed until telemetry charts require multi-hour zoomable canvas rendering. |

---

## 3. Module Architecture

- **`agent/` (Stateless Cross-Platform Host Agent):**
  - `collector.py` (`MetricsCollector`): Background sampling thread (`1.0s` default) reading CPU, RAM, and running processes via `psutil` so `GET /metrics` serves a cached snapshot in `<2 ms`.
  - `models.py`: Pydantic v2 schemas (`HealthResponse`, `SystemInfoResponse`, `ProcessSample`, `ProcessSummary`, `MetricsResponse`).
  - `main.py`: FastAPI HTTP endpoints (`GET /health`, `/system-info`, `/processes`, `/metrics`).
  - `start_agent.bat` / `start_agent.sh` / `Dockerfile`: Standalone launchers for Windows LAN PCs, Linux hosts, and Docker containers.
- **`server/` (Always-On Central Monitoring Server):**
  - `db/database.py` (`Database`) & `db/repository.py` (`Repository`): Thread-safe SQLite WAL persistence (`computers`, `monitored_processes`, `anomaly_events`), normalized UTC timestamps, and paginated multi-filter queries.
  - `services/poller.py` (`PollerService`): Runs one independent `asyncio.Task` per computer (serialized per-host via `asyncio.Lock`), auto-discovers OS/CPU/RAM on first connect, and tracks consecutive failures → `Disconnected` / `Connected`.
  - `services/process_matcher.py` (`match_and_aggregate`): OS-aware process matching (`name` or `executable`) and `O(P)` multi-PID aggregation.
  - `services/anomaly_detector.py` (`AnomalyDetector`): Edge-triggered episode detector tracking active breaches in memory backed by SQLite.
  - `services/ws_manager.py` (`ConnectionManager`): Broadcasts live `snapshot`, `computer_update`, and `computer_deleted` frames over `/ws/live`.
  - `api/` (`computers.py`, `events.py`, `ws.py`) & `main.py`: REST CRUD, filtered history API, input validators, and application lifespan.
- **`frontend/src/` (Web Dashboard):**
  - `pages/OverviewPage.tsx`: Fleet KPIs, computer status cards, active anomaly indicators, `AddComputerModal`.
  - `pages/ComputerDetailPage.tsx`: Overall CPU & RAM gauges + SVG sparklines, composed with `CoreGridSection.tsx` (per-logical-CPU thresholds + bulk apply), `MonitoredProcessesSection.tsx` (inline thresholds + expandable PID table), `AddProcessModal.tsx` (live Agent process picker + manual rule entry), and scoped `EventTable.tsx`.
  - `pages/EventHistoryPage.tsx`: Paginated anomaly log filterable by computer, process name, anomaly type, status, and ISO time range.

---

## 4. Core Engineering Semantics & Edge Cases

1. **Task-Manager CPU Normalization (`0–100%` Total Capacity):**
   - `psutil` reports raw per-process CPU on a `0 .. 100 × logical_cpus` scale. `normalize_cpu_percent(raw_cpu, logical_cpus)` divides by `logical_cpus` so a single-core 100% burn on a 12-core Linux host reports `~8.3%` process CPU while its active core shows `100%` (empirically verified: `8.31%` on Linux and `8.58%` on macOS).
2. **PID Reuse & Ephemeral Process Resilience:**
   - Agent's process cache keys `psutil.Process` handles by `(pid, create_time)` to prevent CPU spikes if the OS recycles a PID, and cleanly handles `NoSuchProcess`, `AccessDenied` (falling back to empty `exe`/`cmdline`), and `ZombieProcess`.
3. **OS-Aware Process Aggregation & `Not Running` State:**
   - Matching is case-insensitive with slash normalization (`\` → `/`) on Windows, and case-sensitive on Linux/macOS. Multiple matching PIDs sum CPU %, RAM MB, and RAM % (`Running (N)` with expandable PID rows); 0 matching PIDs safely report `Not Running` (`0%` / `0 MB`) without crashing or firing false alerts.
4. **Edge-Triggered Anomaly Episodes (Anti-Alert-Storm):**
   - Keyed by `(computer_id, metric_key)` (`total_cpu`, `core_cpu:<idx>`, `total_ram`, `process_cpu:<id>`, `process_ram:<id>`). Crossing a threshold opens **one** `active` row in SQLite; subsequent breached polls update only `peak_value`; recovery (`measured <= threshold`), process exit, or host disconnect marks the episode `resolved` with `ended_at`. Active rows reload from SQLite on server startup.
5. **Timestamp & Poll Concurrency Safety:**
   - All `from_time`/`to_time` filter bounds normalize via `normalize_iso_utc()` (handles browser `.toISOString()` `Z` suffixes alongside `+00:00`), backed by composite indexes on `(computer_id, started_at DESC)`, `(anomaly_type, started_at DESC)`, `(process_name, started_at DESC)`, `(started_at DESC)`, and `(status)`.
   - Per-computer `asyncio.Lock` prevents REST-triggered immediate polls and background loop ticks from racing or double-counting disconnect failures.

---

## 5. Verification Coverage

- **Automated Suite (`11/11` passing via `.venv/bin/pytest -v tests/`):** Unit and FastAPI integration tests covering CPU normalization, PID-reuse & `AccessDenied` resilience, Windows/Linux process matching, edge-triggered episode peak/recovery, SQLite CRUD + UTC filtering, offline rule updates, disconnect/reconnect, WebSocket snapshots/updates, and 0-WebSocket-client DB persistence.
- **Live Multi-OS Verification:** Verified simultaneously monitoring 2 Linux Docker containers (`monitor-linux-node-1`, `monitor-linux-node-2`) and a real Windows laptop over Wi-Fi, including real threshold violations (`Core 8` at `100%` on Linux, RAM `86.3%` on Windows), multi-PID `chrome.exe` aggregation (`14` instances), and live container disconnect/auto-reconnect.
