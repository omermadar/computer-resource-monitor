# Design Diagrams (Mermaid Source — Deliverable 4)

> For the 1-click, presentation-ready offline HTML report with clean UML diagrams, open **[`docs/design_documentation.html`](design_documentation.html)** in any browser.  
> See [ARCHITECTURE.md](../ARCHITECTURE.md) for architecture trade-offs and design rationale.

---

## 1. Module Diagram

```mermaid
flowchart TB
    subgraph Dashboard["Web Dashboard (frontend/src/)"]
        UI_Pages["Pages: OverviewPage, ComputerDetailPage, EventHistoryPage"]
        UI_Comps["Components: CoreGridSection, MonitoredProcessesSection, AddComputerModal, AddProcessModal, EventTable"]
        UI_API["api/client.ts (REST) + api/useLiveMetrics.ts (WS)"]
        UI_Pages --> UI_Comps
        UI_Pages --> UI_API
    end

    subgraph Central["Central Server (server/)"]
        API["api/: computers.py, events.py, ws.py + models.py"]
        Poller["services/poller.py (PollerService + per-host Lock)"]
        Matcher["services/process_matcher.py"]
        Detector["services/anomaly_detector.py (AnomalyDetector)"]
        WSHub["services/ws_manager.py (ConnectionManager)"]
        Repo["db/repository.py (Repository + normalize_iso_utc)"]
        DB_Conn["db/database.py (Database)"]
        DB[("SQLite WAL\ndata/monitor.db")]

        API --> Repo
        API --> Poller
        Poller --> Matcher
        Poller --> Detector
        Poller --> WSHub
        Detector --> Repo
        Repo --> DB_Conn
        DB_Conn --> DB
    end

    subgraph Agent["Monitored Agent (agent/)"]
        AgentAPI["main.py (FastAPI)"]
        Collector["collector.py (MetricsCollector + psutil)"]
        AgentAPI --> Collector
    end

    UI_API <-->|"REST /api/* + WS /ws/live"| API
    UI_API <-->|"WS push"| WSHub
    Poller -->|"HTTP GET /metrics"| AgentAPI
```

---

## 2. Class Diagram

```mermaid
classDiagram
    class MetricsCollector {
        -float sample_interval
        -dict proc_cache
        -MetricsResponse latest
        +start() void
        +stop() void
        +collect_once() MetricsResponse
        +get_latest_metrics() MetricsResponse
        +get_process_summaries() list~ProcessSummary~
    }

    class PollerService {
        -Repository repo
        -AnomalyDetector detector
        -ConnectionManager ws_manager
        -dict~int, Task~ tasks
        -dict~int, Lock~ poll_locks
        -dict~int, _LiveState~ states
        +start() void
        +stop() void
        +poll_once(computer_id) ComputerView
        +remove_computer(computer_id) void
        +get_snapshot() list~ComputerView~
    }

    class AnomalyDetector {
        -Repository repo
        -dict active_episodes
        +load_active_episodes() void
        +evaluate(computer, metrics, processes) list~ActiveAnomaly~
        +resolve_all_for_computer(computer_id) void
        +resolve_for_process(computer_id, proc_id) void
    }

    class Repository {
        -Database db
        +create_computer(data) ComputerRecord
        +list_computers() list~ComputerRecord~
        +update_computer(id, patch) ComputerRecord
        +delete_computer(id) bool
        +add_process(computer_id, data) MonitoredProcessRecord
        +list_events(filters) tuple~int, list~
        +open_episode(...) ActiveAnomaly
        +update_episode_peak(id, peak) void
        +resolve_episode(id, ended_at) void
    }

    class Database {
        -Path db_path
        -Lock lock
        +initialize() void
        +connection() ContextManager~Connection~
        +close() void
    }

    class ConnectionManager {
        -set~WebSocket~ connections
        +connect(ws, snapshot) void
        +disconnect(ws) void
        +broadcast(payload) void
    }

    PollerService --> Repository
    PollerService --> AnomalyDetector
    PollerService --> ConnectionManager
    AnomalyDetector --> Repository
    Repository --> Database
    PollerService ..> MetricsCollector : HTTP GET /metrics
```

---

## 3. Sequence Diagram (Collection → Detection → Persistence → UI Push)

```mermaid
sequenceDiagram
    autonumber
    participant C as MetricsCollector (Agent)
    participant A as Agent HTTP API
    participant P as PollerService (Server)
    participant M as process_matcher
    participant D as AnomalyDetector
    participant R as Repository (SQLite)
    participant W as ConnectionManager
    participant U as Web Dashboard

    loop Background 1s tick (Agent)
        C->>C: Sample psutil CPU/RAM + (pid, create_time) deltas (0-100%)
    end

    loop Per-computer async poll (Server)
        P->>A: GET /metrics (httpx AsyncClient)
        A-->>P: MetricsResponse (JSON)
        P->>M: match_and_aggregate(processes, rules, os_type)
        M-->>P: list[MonitoredProcessView]
        P->>D: evaluate(computer, metrics, monitored_processes)
        alt New threshold breach
            D->>R: open_episode(status="active", peak=measured)
        else Ongoing breach with higher peak
            D->>R: update_episode_peak(id, peak=measured)
        else Metric recovered <= threshold
            D->>R: resolve_episode(id, status="resolved", ended_at=now)
        end
        D-->>P: active_anomalies[]
        P->>W: broadcast({"type": "computer_update", ...})
        W-->>U: WebSocket push (red UI warning when breached)
    end
```
