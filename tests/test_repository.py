"""Unit tests for SQLite Repository CRUD and filtered Event History queries."""

from __future__ import annotations

from pathlib import Path

from server.db.database import Database
from server.db.repository import Repository
from server.models import ComputerCreate, ComputerUpdate, MonitoredProcessCreate


def test_repository_crud_and_event_filtering(tmp_path: Path) -> None:
    db = Database(tmp_path / "repo.db")
    db.initialize()
    repo = Repository(db)
    try:
        c1 = repo.create_computer(ComputerCreate(name="win-box", host="192.168.1.50", port=8001))
        c2 = repo.create_computer(ComputerCreate(name="linux-box", host="192.168.1.51", port=8001))
        repo.add_process(
            c1.id,
            MonitoredProcessCreate(match_type="name", match_value="python.exe", cpu_threshold_percent=25.0),
        )
        assert len(repo.list_processes(c1.id)) == 1

        e1 = repo.open_episode(
            computer_id=c1.id,
            computer_name=c1.name,
            metric_key="process_cpu:1",
            anomaly_type="process_cpu",
            target_label="python.exe (CPU)",
            process_name="python.exe",
            core_index=None,
            threshold_value=25.0,
            measured_value=40.0,
            unit="%",
            started_at="2026-12-16T01:00:00+00:00",
        )
        repo.open_episode(
            computer_id=c2.id,
            computer_name=c2.name,
            metric_key="total_ram",
            anomaly_type="total_ram",
            target_label="Total RAM",
            process_name=None,
            core_index=None,
            threshold_value=80.0,
            measured_value=92.0,
            unit="%",
            started_at="2026-12-16T03:00:00+00:00",
        )
        repo.resolve_episode(e1.id, "2026-12-16T01:05:00+00:00")

        total, by_comp = repo.list_events(computer_id=c1.id)
        assert total == 1 and by_comp[0].computer_name == "win-box"

        total, by_proc = repo.list_events(process_name="python")
        assert total == 1 and by_proc[0].process_name == "python.exe"

        total, by_type = repo.list_events(anomaly_type="total_ram")
        assert total == 1 and by_type[0].computer_id == c2.id

        total, by_time = repo.list_events(
            from_time="2026-12-16T02:00:00+00:00",
            to_time="2026-12-16T04:00:00+00:00",
        )
        assert total == 1 and by_time[0].anomaly_type == "total_ram"

        # Trailing 'Z' ISO timestamps (sent by JS browsers) normalize cleanly to UTC.
        total_z, by_z = repo.list_events(
            from_time="2026-12-16T02:00:00.000Z",
            to_time="2026-12-16T04:00:00.000Z",
        )
        assert total_z == 1 and by_z[0].anomaly_type == "total_ram"

        # Renaming computer updates denormalized event computer_name, deleting cascades.
        repo.update_computer(c1.id, ComputerUpdate(name="win-laptop"))
        _, renamed = repo.list_events(computer_id=c1.id)
        assert renamed[0].computer_name == "win-laptop"

        assert repo.delete_computer(c1.id) is True
        total_left, _ = repo.list_events()
        assert total_left == 1
    finally:
        db.close()
