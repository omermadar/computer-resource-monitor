"""Unit and API tests for the cross-platform Monitoring Agent."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
import psutil

from agent.collector import MetricsCollector, normalize_cpu_percent, normalize_os_type
from agent.main import app


def test_normalize_cpu_percent_task_manager_scale() -> None:
    assert normalize_cpu_percent(100.0, 8) == 12.5
    assert normalize_cpu_percent(400.0, 8) == 50.0
    assert normalize_cpu_percent(950.0, 8) == 100.0
    assert normalize_cpu_percent(-5.0, 4) == 0.0
    assert normalize_cpu_percent(50.0, 0) == 50.0


def test_normalize_os_type() -> None:
    assert normalize_os_type("Windows") == "windows"
    assert normalize_os_type("Linux") == "linux"
    assert normalize_os_type("Darwin") == "darwin"


class _FakeProc:
    def __init__(
        self,
        pid: int,
        name: str,
        create_time: float,
        raw_cpu: float,
        rss_mb: float,
        deny_exe: bool = False,
        vanish_on_cpu: bool = False,
    ) -> None:
        self.info = {
            "pid": pid,
            "name": name,
            "create_time": create_time,
            "memory_info": SimpleNamespace(rss=int(rss_mb * 1024 * 1024)),
        }
        self._raw_cpu = raw_cpu
        self._deny_exe = deny_exe
        self._vanish_on_cpu = vanish_on_cpu

    def cpu_percent(self, interval=None) -> float:
        if self._vanish_on_cpu:
            raise psutil.NoSuchProcess(self.info["pid"])
        return self._raw_cpu

    def exe(self) -> str:
        if self._deny_exe:
            raise psutil.AccessDenied(self.info["pid"])
        return f"/usr/bin/{self.info['name']}"

    def cmdline(self) -> list[str]:
        if self._deny_exe:
            raise psutil.AccessDenied(self.info["pid"])
        return [self.info["name"], "--flag"]


def test_collector_handles_access_denied_nosuchprocess_and_pid_reuse() -> None:
    collector = MetricsCollector(sample_interval=1.0)
    collector.logical_cpu_count = 4

    p1 = _FakeProc(pid=101, name="python3", create_time=1000.0, raw_cpu=200.0, rss_mb=50.0)
    p2 = _FakeProc(pid=102, name="system_daemon", create_time=1000.0, raw_cpu=40.0, rss_mb=10.0, deny_exe=True)
    p3_vanished = _FakeProc(pid=103, name="ephemeral", create_time=1000.0, raw_cpu=10.0, rss_mb=5.0, vanish_on_cpu=True)

    vm = SimpleNamespace(total=4 * 1024 * 1024 * 1024, available=2 * 1024 * 1024 * 1024, percent=50.0)

    with (
        patch("agent.collector.psutil.cpu_percent", return_value=[50.0, 50.0, 0.0, 0.0]),
        patch("agent.collector.psutil.virtual_memory", return_value=vm),
        patch("agent.collector.psutil.process_iter", return_value=[p1, p2, p3_vanished]),
    ):
        # Tick 1 primes unseen PIDs -> cpu_percent starts at 0.0; p3 vanishes cleanly.
        snap1 = collector.collect_once()
        assert snap1.cpu_total_percent == 25.0
        assert len(snap1.processes) == 2

        # Tick 2 sees cached PIDs -> computes normalized CPU (200 / 4 cores = 50%).
        snap2 = collector.collect_once()
        by_pid = {p.pid: p for p in snap2.processes}
        assert by_pid[101].cpu_percent == 50.0
        assert by_pid[101].ram_mb == 50.0
        assert by_pid[102].exe == ""  # AccessDenied gracefully falls back to ""
        assert by_pid[102].cpu_percent == 10.0

        # Tick 3 simulates PID 101 reuse with a new create_time -> treats as new process (0.0 prime).
        p1_reused = _FakeProc(pid=101, name="other", create_time=2000.0, raw_cpu=300.0, rss_mb=20.0)
        with patch("agent.collector.psutil.process_iter", return_value=[p1_reused]):
            snap3 = collector.collect_once()
            assert len(snap3.processes) == 1
            assert snap3.processes[0].name == "other"
            assert snap3.processes[0].cpu_percent == 0.0


def test_agent_fastapi_endpoints() -> None:
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        info = client.get("/system-info")
        assert info.status_code == 200
        assert info.json()["logical_cpu_count"] >= 1
        assert info.json()["total_ram_mb"] > 0

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        payload = metrics.json()
        assert len(payload["cpu_per_core"]) == payload["logical_cpu_count"]
        assert isinstance(payload["processes"], list)

        procs = client.get("/processes")
        assert procs.status_code == 200
        assert isinstance(procs.json(), list)
