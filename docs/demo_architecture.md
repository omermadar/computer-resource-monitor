# Multi-Machine Runtime & Demo Guide

## 1. How Everything Connects

```mermaid
flowchart LR
    subgraph UI["Web Dashboard (Browser)"]
        D["React + TS UI<br/>localhost:5173"]
    end

    subgraph Core["Central Server (Your Mac)"]
        S["FastAPI Server<br/>localhost:8000"]
        P["Async Poller<br/>& Anomaly Detector"]
        DB[("SQLite DB<br/>data/monitor.db")]
        S <--> P
        P --> DB
    end

    subgraph Targets["Monitored Machines (Mix & Match Any Combination)"]
        A1["Mode A: Local Agent<br/>Mac / Native .venv<br/>127.0.0.1:8001"]
        A2["Mode B: Linux Docker Nodes<br/>OrbStack / Docker Compose<br/>linux-node-1 :8001 / linux-node-2 :8002"]
        A3["Mode C: Real Windows PC<br/>Home Wi-Fi / LAN<br/>192.168.x.y:8001"]
    end

    D <-->|"REST + WebSocket"| S
    P -->|"HTTP GET /metrics"| A1
    P -->|"HTTP GET /metrics"| A2
    P -->|"HTTP GET /metrics"| A3
```

Because the **Central Server** pulls over plain HTTP (`http://<host>:<port>/metrics`), it does not care whether an Agent is running locally, inside a Linux Docker container, or on a Windows PC across the room.

---

## 2. Agreed Demo Setup (Genuine Linux + Windows, Minimal Overhead)
- **On Mac:** Central Server + Web Dashboard + 1–2 real **Linux** Agent containers via **OrbStack** (`docker compose up`), plus native `.venv` for fast local dev.
- **On Windows PC (same home Wi-Fi):** Copy the tiny `agent/` folder → double-click `start_agent.bat` → allow Python on Private networks in Windows Defender Firewall → add `<LAN-IP>:8001` in the Dashboard UI.

| Mode | When to Use | How It Starts | Extra Installs Needed |
| :--- | :--- | :--- | :--- |
| **A. Native `.venv` (Local Dev)** | Daily coding, unit tests, fast UI iteration on Mac | `./scripts/dev.sh` | None (uses Python 3.11 + Node) |
| **B. Docker Compose (Linux Nodes)** | Real Linux targets on Mac & easy repo forwarding | `docker compose up --build` | OrbStack (or Docker Desktop) |
| **C. Portable Agent (Windows LAN)** | Real Windows target on home Wi-Fi | Copy `agent/` → `start_agent.bat` → add `<IP>:8001` | Python 3.11+ on Windows PC |

---

## 3. Self-Contained Repo Layout

```text
Rafael-Home-Test/
├── agent/                  # Stateless cross-platform agent (Windows/Linux/macOS)
│   ├── requirements.txt    # Only fastapi, uvicorn, psutil
│   ├── start_agent.bat     # 1-click Windows launcher (creates local venv)
│   └── start_agent.sh      # 1-click Linux/macOS launcher
├── server/                 # Central FastAPI server, Poller, AnomalyDetector, SQLite repo
├── frontend/               # React + TypeScript (Vite) dashboard
├── scripts/
│   ├── install.sh          # One-command native .venv + npm install setup
│   ├── dev.sh              # Start local full stack in 1 command
│   └── stress.py           # Controlled CPU/RAM load generator for live anomaly demo
├── data/                   # SQLite DB file (gitignored, created automatically)
├── docker-compose.yml      # Optional 2 Linux Agent containers (linux-node-1, linux-node-2)
└── docs/                   # Module, Class, Sequence diagrams & demo guide
```

---

## 4. What You Will Be Able to Show in the Interview

1. **Multi-Machine Live Monitoring (Deliverable 2):**
   - Dashboard Overview showing a real **Linux** container and a real **Windows** PC simultaneously with live total CPU, per-logical-CPU bars, RAM usage, and `Connected` status.
2. **Real-Time Threshold Violation & Event Log (Deliverable 3):**
   - Run `python scripts/stress.py --cpu 90 --ram-mb 300 --duration 15` on a target machine.
   - Watch the process & CPU turn **red** in real time on the Dashboard, then open **Event History** and filter by computer/process/type/time to show the recorded episode (start time, peak value, recovery).
3. **"Dashboard Closed Overnight" Proof:**
   - Close the browser tab completely, trigger `stress.py`, reopen the browser → the anomaly event is already persisted in SQLite and appears in Event History.
4. **Disconnect & Auto-Reconnect:**
   - Stop one Agent (`Ctrl+C`) → Dashboard flips that machine to `Disconnected` while other machines keep updating smoothly. Restart the Agent → automatically returns to `Connected`.
5. **Cross-Platform Normalization Check:**
   - Show that a single-core burn on an 8-core Linux node and an 8-core Windows node both report `~12.5%` normalized process CPU (Task-Manager style) while the active logical core hits `~100%`.
