# Task Specification (SPEC)

Take-Home Assignment | Computer Resource Monitoring System
In this assignment, you will develop an application similar to Windows Task Manager,
capable of monitoring multiple computers on a network simultaneously. The application
will display CPU usage, RAM usage, and resource consumption of processes on each computer.
You must develop a graphical user interface (UI) that presents monitoring data in real time
in a clear, intuitive way. Users can select computers and processes to monitor, configure
alert thresholds, and identify abnormal resource usage. The system must also maintain
Take-Home Assignment | Computer Resource Monitoring System
an event history for reviewing and analyzing anomalies that occurred in the past.
Develop a system to monitor CPU and memory (RAM) usage across multiple networked computers, including individual process monitoring,
anomaly detection, and real-time data visualization in a centralized dashboard. The system must support Windows and Linux.
AI tools may be used without restriction. Architecture and technology choices are yours.
You may use any AI tools without restriction at any stage. System architecture and technology choices are your responsibility.
1. Functional Requirements
Computer and Process Management
• Add computers for monitoring.
• Select processes to monitor on each computer by process name or executable file.
• Support different monitoring configurations for different computers.
CPU and Memory Monitoring
• Display total CPU utilization for each computer and utilization of each logical CPU separately. For example, a computer with 8 logical CPUs
must show 8 individual values alongside the overall value.
• Display total RAM usage, including used memory and the percentage of total memory.
• Display CPU and RAM usage for every selected process.
• Refresh measurements periodically without manual intervention.
Thresholds and Anomaly Detection
• Configure a total CPU usage threshold for each computer and a separate threshold for each logical CPU.
• Configure a RAM threshold for each computer, and separate CPU and RAM thresholds for each monitored process.
• Show a clear visual warning (for example, red) when a threshold is exceeded.
• Record an event containing the time, computer, relevant process or CPU, anomaly type, and measured value.
Event History
• Persist anomaly events even when the dashboard is closed, allowing later review, such as checking overnight incidents the next morning.
• Allow event filtering by computer, process, anomaly type, and time.
2. Dashboard Requirements
• Overview: All monitored computers, connection status (Connected/Disconnected), current CPU and RAM usage, and clear indicators for
computers with active anomalies.
• Computer details: Overall CPU usage and per-logical-CPU usage, total RAM usage, monitored processes and their resource usage,
configured thresholds, active anomalies, and relevant event history.
3. Technical Requirements
• Monitor multiple computers simultaneously, running Windows or Linux.
• Handle network disconnections and reconnections.
• Persist monitoring settings and event history.
• Write modular, readable, maintainable code.
4. Required Deliverables
1. Complete source code and installation/run instructions.
2. A working demonstration monitoring at least two computers (virtual machines are acceptable).
3. A demonstration of a CPU or RAM threshold violation appearing in both the dashboard and event log.
4. Design documentation: a Module Diagram showing system components and their relationships; a Class Diagram showing key classes,
responsibilities, and relationships; and a Sequence Diagram showing data flow from collection through display and anomaly detection.
5. A brief explanation of the architecture and technology decisions.
6. Documentation of AI interactions: provide a record of conversations with AI tools used during the assignment (for example, exported chat
logs or conversation links), showing how AI assisted the development process.
5. AI Usage and Evaluation
AI may be used for architecture design, coding, testing, troubleshooting, documentation, and UI development. You must understand your
solution, explain your decisions, demonstrate the working system, and be able to make changes during the interview.
Evaluation criteria: functional completeness, architecture and code quality, consistency between design documents and implementation,
monitoring reliability and error handling, dashboard usability, and ability to explain and modify the solution.
The focus is on designing, building, and understanding a working solution using modern tools, not on writing every line of code without
assistance.

## Raw Requirements


## Clarifications & Edge Cases
- **Topology ("Dashboard Closed" Persistence):** 3-tier architecture — stateless lightweight Agent on each monitored machine, always-on Central Server (polling, anomaly detection, SQLite persistence), and Web Dashboard UI. Closing the dashboard never interrupts monitoring or event logging.
- **Communication Model:** Pull-based HTTP API. Users add computers in the UI by Name + Host/IP:Port. The Central Server owns all configuration, per-computer polling, and disconnect/reconnect tracking via timeouts and retries.
- **Process Matching & Lifecycle:** Match by process name or executable path (case-insensitive on Windows). Aggregate total CPU and RAM across all matching PIDs (displaying instance count + expandable per-PID breakdown). Show `Not Running` (0% CPU / 0 MB RAM) without crashing or firing false alerts when 0 instances exist.
- **Anomaly Recording (Anti-Spam):** Edge-triggered episodes. Record 1 event when a metric crosses above its threshold, keep the visual warning active (red) while breached, track peak measured value and recovery/end time, and only create a new event if it recovers below threshold and breaches again.
- **Metric Units & Normalization:** Task-Manager convention across Windows & Linux — process CPU normalized to 0–100% of total machine capacity (to be verified empirically on target OSes once demo machines are running). Computer RAM threshold in `%`; process RAM threshold in `MB` (UI displays both `MB` and `%`). Per-logical-CPU thresholds individually configurable per core (with a convenience "apply to all cores" option).
- **Self-Contained Repo:** Keep the entire project (server, agent, frontend, local DB, run/demo scripts) self-contained in this repository folder so it is easy to run, demo, and forward.
- **Multi-Machine Runtime & Demo Setup:** Mac runs Central Server + Dashboard + real Linux container(s) via OrbStack (`docker-compose.yml`), and monitors a real Windows PC on home Wi-Fi running the portable `agent/` via `start_agent.bat` (native `.venv` for local Mac dev, plus `scripts/stress.py` for live anomaly demos). See `docs/demo_architecture.md`.
- **Live Dashboard Updates:** WebSocket push from Central Server to Web Dashboard (REST for CRUD and filtered Event History queries). 
