"""Unit tests for edge-triggered AnomalyDetector episodes."""

from __future__ import annotations

from pathlib import Path

from server.db.database import Database
from server.db.repository import Repository
from server.models import ComputerCreate, LiveMetrics, MonitoredProcessView
from server.services.anomaly_detector import AnomalyDetector


def _make_repo(tmp_path: Path) -> tuple[Database, Repository]:
    db = Database(tmp_path / "test.db")
    db.initialize()
    return db, Repository(db)


def test_edge_triggered_episode_tracks_peak_and_recovery(tmp_path: Path) -> None:
    db, repo = _make_repo(tmp_path)
    try:
        comp = repo.create_computer(
            ComputerCreate(
                name="node-1",
                host="127.0.0.1",
                port=8001,
                total_cpu_threshold=70.0,
                ram_threshold_percent=80.0,
                core_thresholds=[85.0, 85.0],
            )
        )
        detector = AnomalyDetector(repo)

        # Sample 1: breach total_cpu (75 > 70) and core 0 (90 > 85) -> opens 2 episodes.
        m1 = LiveMetrics(
            timestamp="2026-01-01T00:00:01Z",
            cpu_total_percent=75.0,
            cpu_per_core=[90.0, 20.0],
            ram_total_mb=8192.0,
            ram_used_mb=4096.0,
            ram_percent=50.0,
        )
        active1 = detector.evaluate(comp, m1, [], now_iso="2026-01-01T00:00:01Z")
        assert {a.metric_key for a in active1} == {"total_cpu", "core_cpu:0"}

        # Sample 2: higher total_cpu (88) -> updates peak without creating a duplicate row.
        m2 = m1.model_copy(update={"cpu_total_percent": 88.0, "cpu_per_core": [87.0, 20.0]})
        detector.evaluate(comp, m2, [], now_iso="2026-01-01T00:00:03Z")
        total_events, items = repo.list_events(computer_id=comp.id)
        assert total_events == 2
        by_key = {e.metric_key: e for e in items}
        assert by_key["total_cpu"].peak_value == 88.0
        assert by_key["total_cpu"].measured_value == 75.0
        assert by_key["total_cpu"].status == "active"

        # Sample 3: recovery -> both episodes marked resolved with ended_at.
        m3 = m1.model_copy(update={"cpu_total_percent": 40.0, "cpu_per_core": [35.0, 20.0]})
        active3 = detector.evaluate(comp, m3, [], now_iso="2026-01-01T00:00:05Z")
        assert active3 == []
        _, items3 = repo.list_events(computer_id=comp.id)
        assert all(e.status == "resolved" and e.ended_at == "2026-01-01T00:00:05Z" for e in items3)

        # Sample 4: re-breach after recovery -> opens a brand new episode.
        m4 = m1.model_copy(update={"cpu_total_percent": 72.0, "cpu_per_core": [40.0, 20.0]})
        detector.evaluate(comp, m4, [], now_iso="2026-01-01T00:00:07Z")
        total_after, _ = repo.list_events(computer_id=comp.id)
        assert total_after == 3
    finally:
        db.close()


def test_not_running_process_resolves_without_false_alert(tmp_path: Path) -> None:
    db, repo = _make_repo(tmp_path)
    try:
        comp = repo.create_computer(ComputerCreate(name="node-1", host="127.0.0.1", port=8001))
        detector = AnomalyDetector(repo)
        metrics = LiveMetrics(
            timestamp="2026-01-01T00:00:01Z",
            cpu_total_percent=10.0,
            cpu_per_core=[10.0],
            ram_total_mb=4096.0,
            ram_used_mb=1000.0,
            ram_percent=25.0,
        )
        proc_running = MonitoredProcessView(
            id=1,
            computer_id=comp.id,
            match_type="name",
            match_value="worker",
            display_label="worker",
            cpu_threshold_percent=20.0,
            ram_threshold_mb=100.0,
            running=True,
            instance_count=1,
            cpu_percent=30.0,
            ram_mb=50.0,
        )
        assert len(detector.evaluate(comp, metrics, [proc_running], now_iso="2026-01-01T00:00:01Z")) == 1

        proc_stopped = proc_running.model_copy(
            update={"running": False, "instance_count": 0, "cpu_percent": 0.0, "ram_mb": 0.0}
        )
        assert detector.evaluate(comp, metrics, [proc_stopped], now_iso="2026-01-01T00:00:03Z") == []
        _, events = repo.list_events(computer_id=comp.id)
        assert len(events) == 1
        assert events[0].status == "resolved"
    finally:
        db.close()
