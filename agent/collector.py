"""Cross-platform system and process metrics collector built on psutil."""

from __future__ import annotations

from datetime import datetime, timezone
import os
import platform
import socket
import threading
import time

import psutil

try:
    from agent.models import (
        HealthResponse,
        MetricsResponse,
        ProcessSample,
        ProcessSummary,
        SystemInfoResponse,
    )
except ImportError:
    from models import (
        HealthResponse,
        MetricsResponse,
        ProcessSample,
        ProcessSummary,
        SystemInfoResponse,
    )


def normalize_os_type(system_name: str | None = None) -> str:
    """Return normalized OS identifier: 'windows', 'linux', or 'darwin'."""
    name = (system_name or platform.system()).strip().lower()
    if name.startswith("win"):
        return "windows"
    if name.startswith("linux"):
        return "linux"
    if name.startswith("darwin"):
        return "darwin"
    return name or "unknown"


def normalize_cpu_percent(raw_cpu: float, logical_cpus: int) -> float:
    """Normalize psutil per-process CPU (0..100*N) to Task-Manager 0..100% scale."""
    cores = max(logical_cpus, 1)
    clamped = max(raw_cpu, 0.0)
    return round(min(clamped / cores, 100.0), 2)


class MetricsCollector:
    """Periodically samples host CPU, RAM, and per-process metrics in a background thread."""

    def __init__(self, sample_interval: float = 1.0) -> None:
        self.sample_interval = max(sample_interval, 0.25)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc_cache: dict[tuple[int, float], psutil.Process] = {}
        self._start_monotonic = time.monotonic()

        self.hostname = socket.gethostname()
        self.os_type = normalize_os_type()
        self.os_version = platform.platform()
        self.logical_cpu_count = psutil.cpu_count(logical=True) or 1
        self.total_ram_mb = round(psutil.virtual_memory().total / (1024 * 1024), 1)
        self._latest: MetricsResponse | None = None

    def start(self) -> None:
        """Prime psutil delta counters and start the background sampling thread."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._prime_counters()
        self._latest = self.collect_once()
        self._thread = threading.Thread(
            target=self._run_loop, name="agent-metrics-collector", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop the background sampling thread cleanly."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _prime_counters(self) -> None:
        psutil.cpu_percent(interval=None, percpu=True)
        for proc in psutil.process_iter(["pid", "create_time"]):
            try:
                key = (proc.info["pid"], float(proc.info.get("create_time") or 0.0))
                proc.cpu_percent(interval=None)
                self._proc_cache[key] = proc
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        time.sleep(0.1)

    def _run_loop(self) -> None:
        while not self._stop_event.wait(self.sample_interval):
            snapshot = self.collect_once()
            with self._lock:
                self._latest = snapshot

    def collect_once(self) -> MetricsResponse:
        """Sample CPU, RAM, and running processes using the PID cache for non-blocking deltas."""
        raw_per_core = psutil.cpu_percent(interval=None, percpu=True)
        if not raw_per_core:
            raw_per_core = [0.0] * self.logical_cpu_count
        cpu_per_core = [round(max(c, 0.0), 1) for c in raw_per_core]
        cpu_total = round(sum(cpu_per_core) / len(cpu_per_core), 1)

        vm = psutil.virtual_memory()
        ram_total_mb = round(vm.total / (1024 * 1024), 1)
        # total - available matches vm.percent identically across Linux, Windows, and macOS.
        ram_used_mb = round(max(vm.total - vm.available, 0) / (1024 * 1024), 1)
        ram_percent = round(vm.percent, 1)

        processes: list[ProcessSample] = []
        next_cache: dict[tuple[int, float], psutil.Process] = {}

        for proc in psutil.process_iter(["pid", "name", "create_time", "memory_info"]):
            try:
                pid = int(proc.info["pid"])
                create_time = float(proc.info.get("create_time") or 0.0)
                key = (pid, create_time)
                cached = self._proc_cache.get(key)
                if cached is None:
                    # First observation: prime CPU delta; cpu_percent starts at 0.0.
                    proc.cpu_percent(interval=None)
                    raw_cpu = 0.0
                    cached = proc
                else:
                    raw_cpu = cached.cpu_percent(interval=None)
                next_cache[key] = cached

                name = proc.info.get("name") or ""
                if not name:
                    continue

                mem_info = proc.info.get("memory_info")
                rss_bytes = int(mem_info.rss) if mem_info is not None else 0
                ram_mb = round(rss_bytes / (1024 * 1024), 2)
                proc_ram_pct = round((rss_bytes / vm.total) * 100.0, 2) if vm.total > 0 else 0.0

                exe = ""
                cmdline = ""
                try:
                    exe = cached.exe() or ""
                except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError):
                    exe = ""
                try:
                    parts = cached.cmdline() or []
                    cmdline = " ".join(parts)[:200]
                except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError):
                    cmdline = ""

                processes.append(
                    ProcessSample(
                        pid=pid,
                        name=name,
                        exe=exe,
                        cmdline=cmdline,
                        cpu_percent=normalize_cpu_percent(raw_cpu, len(cpu_per_core)),
                        ram_mb=ram_mb,
                        ram_percent=proc_ram_pct,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        self._proc_cache = next_cache

        return MetricsResponse(
            timestamp=datetime.now(timezone.utc),
            hostname=self.hostname,
            os_type=self.os_type,
            logical_cpu_count=len(cpu_per_core),
            cpu_total_percent=cpu_total,
            cpu_per_core=cpu_per_core,
            ram_total_mb=ram_total_mb,
            ram_used_mb=ram_used_mb,
            ram_percent=ram_percent,
            processes=processes,
        )

    def get_latest_metrics(self) -> MetricsResponse:
        with self._lock:
            latest = self._latest
        if latest is None:
            latest = self.collect_once()
            with self._lock:
                self._latest = latest
        return latest

    def get_system_info(self) -> SystemInfoResponse:
        return SystemInfoResponse(
            hostname=self.hostname,
            os_type=self.os_type,
            os_version=self.os_version,
            logical_cpu_count=self.logical_cpu_count,
            total_ram_mb=self.total_ram_mb,
        )

    def get_health(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            os_type=self.os_type,
            hostname=self.hostname,
            uptime_sec=round(time.monotonic() - self._start_monotonic, 1),
        )

    def get_process_summaries(self) -> list[ProcessSummary]:
        """Group running processes by lowercase/OS-aware name for the UI picker."""
        snapshot = self.get_latest_metrics()
        grouped: dict[str, dict[str, object]] = {}
        for proc in snapshot.processes:
            group_key = proc.name.lower() if self.os_type == "windows" else proc.name
            entry = grouped.get(group_key)
            if entry is None:
                grouped[group_key] = {
                    "name": proc.name,
                    "exe": proc.exe,
                    "instance_count": 1,
                    "cpu_percent": proc.cpu_percent,
                    "ram_mb": proc.ram_mb,
                }
            else:
                entry["instance_count"] = int(entry["instance_count"]) + 1
                entry["cpu_percent"] = float(entry["cpu_percent"]) + proc.cpu_percent
                entry["ram_mb"] = float(entry["ram_mb"]) + proc.ram_mb
                if not entry["exe"] and proc.exe:
                    entry["exe"] = proc.exe

        summaries = [
            ProcessSummary(
                name=str(v["name"]),
                exe=str(v["exe"]),
                instance_count=int(v["instance_count"]),
                cpu_percent=round(float(v["cpu_percent"]), 2),
                ram_mb=round(float(v["ram_mb"]), 2),
            )
            for v in grouped.values()
        ]
        summaries.sort(key=lambda s: (s.cpu_percent, s.ram_mb), reverse=True)
        return summaries


def get_sample_interval_from_env() -> float:
    raw = os.getenv("AGENT_SAMPLE_INTERVAL", "1.0")
    try:
        return max(float(raw), 0.25)
    except ValueError:
        return 1.0
