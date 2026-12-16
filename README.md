# Computer Resource Monitoring System

Networked multi-computer Task Manager supporting **Windows and Linux** (plus macOS for local development). Monitors total & per-logical-CPU utilization, RAM usage, and selected processes across multiple machines in real time, with configurable thresholds, visual anomaly warnings, and persistent SQLite event history even when the dashboard is closed.

See [ARCHITECTURE.md](ARCHITECTURE.md), [docs/design_diagrams.md](docs/design_diagrams.md), and [docs/demo_architecture.md](docs/demo_architecture.md) for design rationale and diagrams.

---

## Prerequisites

| Mode | OS | Required | Optional (Linux Container Demo Only) |
| :--- | :--- | :--- | :--- |
| **Native Server + UI + Agent** | macOS / Linux | Python 3.11+, Node.js 18+ | OrbStack (macOS) or Docker Engine (Linux) |
| **Native Server + UI** | Windows | Python 3.11+, Node.js 18+ | Docker Desktop |
| **Portable Monitored Agent** | Windows / Linux | Python 3.11+ | — |

---

## Installation

### macOS / Linux
```bash
./scripts/install.sh
```

### Windows (PowerShell — only if running Central Server on Windows)
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r agent\requirements.txt -r server\requirements.txt pytest
cd frontend; npm install; cd ..
```

---

## How to Run

### Mode A — Local Full Stack (Native `.venv`)
Starts local Agent (`:8001`), Central Server (`:8000`), and Web Dashboard (`:5173`):
```bash
./scripts/dev.sh
```
Open **http://localhost:5173** and add `127.0.0.1:8001` via **+ Add Computer**.
Pass `--no-agent` if monitoring only Docker/LAN machines:
```bash
./scripts/dev.sh --no-agent
```

### Mode B — Linux Agent Containers (OrbStack / Docker)
Boot 2 isolated Linux Agent containers (`linux-node-1` on `:8001`, `linux-node-2` on `:8002`):
```bash
docker compose up --build -d
```
Then run `./scripts/dev.sh --no-agent` and add `127.0.0.1:8001` and `127.0.0.1:8002` in the Dashboard.

### Mode C — Real Windows / Linux LAN Machine (Portable Agent)
Copy the `agent/` folder to the target machine and run its 1-click launcher:
- **Windows:** double-click `agent\start_agent.bat`
- **Linux/macOS:** `./agent/start_agent.sh`

Ensure inbound TCP port `8001` is allowed on the target's firewall, then add `<LAN-IP>:8001` in the Dashboard.

---

## Triggering Controlled Anomalies (Demo)
Generate real CPU and/or RAM load on any monitored machine (or inside a Linux container):
```bash
# Native host
.venv/bin/python scripts/stress.py --cores 1 --ram-mb 250 --duration 15

# Inside a Linux container
docker compose exec linux-node-1 python /app/stress.py --cores 2 --ram-mb 250 --duration 15
```

---

## Testing & Verification
```bash
# Unit and integration tests (Agent, ProcessMatcher, AnomalyDetector, SQLite, API/WS)
.venv/bin/pytest -v tests/

# Frontend TypeScript check & production bundle
cd frontend && npm run build
```
