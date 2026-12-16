"""SQLite repository encapsulating CRUD and filtered event history queries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import sqlite3

from server.db.database import Database
from server.models import (
    ActiveAnomaly,
    AnomalyEventResponse,
    ComputerCreate,
    ComputerUpdate,
    MonitoredProcessCreate,
    MonitoredProcessUpdate,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_iso_utc(raw: str) -> str:
    """Parse any ISO-8601 timestamp (including trailing 'Z') into canonical UTC ISO string."""
    parsed = datetime.fromisoformat(raw.strip())
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


_ALLOWED_PROCESS_UPDATE_FIELDS = frozenset(
    {"display_label", "cpu_threshold_percent", "ram_threshold_mb"}
)


@dataclass
class ComputerRecord:
    id: int
    name: str
    host: str
    port: int
    poll_interval_sec: float
    os_type: str | None
    logical_cpu_count: int | None
    total_ram_mb: float | None
    total_cpu_threshold: float | None
    ram_threshold_percent: float | None
    core_thresholds: list[float | None]
    created_at: str
    updated_at: str


@dataclass
class MonitoredProcessRecord:
    id: int
    computer_id: int
    match_type: str
    match_value: str
    display_label: str
    cpu_threshold_percent: float | None
    ram_threshold_mb: float | None
    created_at: str


def _row_to_computer(row: sqlite3.Row) -> ComputerRecord:
    return ComputerRecord(
        id=int(row["id"]),
        name=str(row["name"]),
        host=str(row["host"]),
        port=int(row["port"]),
        poll_interval_sec=float(row["poll_interval_sec"]),
        os_type=row["os_type"],
        logical_cpu_count=row["logical_cpu_count"],
        total_ram_mb=row["total_ram_mb"],
        total_cpu_threshold=row["total_cpu_threshold"],
        ram_threshold_percent=row["ram_threshold_percent"],
        core_thresholds=json.loads(row["core_thresholds_json"] or "[]"),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_process(row: sqlite3.Row) -> MonitoredProcessRecord:
    return MonitoredProcessRecord(
        id=int(row["id"]),
        computer_id=int(row["computer_id"]),
        match_type=str(row["match_type"]),
        match_value=str(row["match_value"]),
        display_label=str(row["display_label"]),
        cpu_threshold_percent=row["cpu_threshold_percent"],
        ram_threshold_mb=row["ram_threshold_mb"],
        created_at=str(row["created_at"]),
    )


def _row_to_event(row: sqlite3.Row) -> AnomalyEventResponse:
    return AnomalyEventResponse(
        id=int(row["id"]),
        computer_id=int(row["computer_id"]),
        computer_name=str(row["computer_name"]),
        metric_key=str(row["metric_key"]),
        anomaly_type=row["anomaly_type"],
        target_label=str(row["target_label"]),
        process_name=row["process_name"],
        core_index=row["core_index"],
        threshold_value=float(row["threshold_value"]),
        measured_value=float(row["measured_value"]),
        peak_value=float(row["peak_value"]),
        unit=str(row["unit"]),
        started_at=str(row["started_at"]),
        ended_at=row["ended_at"],
        status=row["status"],
    )


class Repository:
    """Data access layer for computers, monitored processes, and anomaly events."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # --- Computers ---

    def create_computer(self, data: ComputerCreate) -> ComputerRecord:
        now = utc_now_iso()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO computers (
                    name, host, port, poll_interval_sec,
                    total_cpu_threshold, ram_threshold_percent, core_thresholds_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.name.strip(),
                    data.host.strip(),
                    data.port,
                    data.poll_interval_sec,
                    data.total_cpu_threshold,
                    data.ram_threshold_percent,
                    json.dumps(data.core_thresholds),
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM computers WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            if row is None:
                raise RuntimeError("Inserted computer row could not be retrieved")
            return _row_to_computer(row)

    def get_computer(self, computer_id: int) -> ComputerRecord | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM computers WHERE id = ?", (computer_id,)
            ).fetchone()
            return _row_to_computer(row) if row else None

    def list_computers(self) -> list[ComputerRecord]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT * FROM computers ORDER BY id ASC").fetchall()
            return [_row_to_computer(r) for r in rows]

    def update_computer(self, computer_id: int, patch: ComputerUpdate) -> ComputerRecord | None:
        fields = patch.model_dump(exclude_unset=True)
        existing = self.get_computer(computer_id)
        if existing is None:
            return None

        updates: dict[str, object] = {}
        for key in ("name", "host", "port", "poll_interval_sec", "total_cpu_threshold", "ram_threshold_percent"):
            if key in fields:
                val = fields[key]
                updates[key] = val.strip() if isinstance(val, str) else val
        if "core_thresholds" in fields:
            updates["core_thresholds_json"] = json.dumps(fields["core_thresholds"] or [])
        updates["updated_at"] = utc_now_iso()

        set_clause = ", ".join(f"{col} = ?" for col in updates)
        params = list(updates.values()) + [computer_id]

        with self.db.connection() as conn:
            conn.execute(f"UPDATE computers SET {set_clause} WHERE id = ?", params)
            if "name" in updates:
                conn.execute(
                    "UPDATE anomaly_events SET computer_name = ? WHERE computer_id = ?",
                    (updates["name"], computer_id),
                )
            row = conn.execute("SELECT * FROM computers WHERE id = ?", (computer_id,)).fetchone()
            return _row_to_computer(row) if row else None

    def update_discovered_hardware(
        self,
        computer_id: int,
        os_type: str,
        logical_cpu_count: int,
        total_ram_mb: float,
        default_core_threshold: float,
    ) -> ComputerRecord | None:
        existing = self.get_computer(computer_id)
        if existing is None:
            return None

        core_thresholds = list(existing.core_thresholds)
        if not core_thresholds and logical_cpu_count > 0:
            core_thresholds = [default_core_threshold] * logical_cpu_count
        elif len(core_thresholds) < logical_cpu_count:
            core_thresholds.extend(
                [default_core_threshold] * (logical_cpu_count - len(core_thresholds))
            )
        elif len(core_thresholds) > logical_cpu_count > 0:
            core_thresholds = core_thresholds[:logical_cpu_count]

        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE computers
                SET os_type = ?, logical_cpu_count = ?, total_ram_mb = ?,
                    core_thresholds_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    os_type,
                    logical_cpu_count,
                    total_ram_mb,
                    json.dumps(core_thresholds),
                    utc_now_iso(),
                    computer_id,
                ),
            )
            row = conn.execute("SELECT * FROM computers WHERE id = ?", (computer_id,)).fetchone()
            return _row_to_computer(row) if row else None

    def delete_computer(self, computer_id: int) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM computers WHERE id = ?", (computer_id,))
            return cur.rowcount > 0

    # --- Monitored Processes ---

    def add_process(
        self, computer_id: int, data: MonitoredProcessCreate
    ) -> MonitoredProcessRecord:
        label = (data.display_label or data.match_value).strip()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO monitored_processes (
                    computer_id, match_type, match_value, display_label,
                    cpu_threshold_percent, ram_threshold_mb, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    computer_id,
                    data.match_type,
                    data.match_value.strip(),
                    label,
                    data.cpu_threshold_percent,
                    data.ram_threshold_mb,
                    utc_now_iso(),
                ),
            )
            row = conn.execute(
                "SELECT * FROM monitored_processes WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            if row is None:
                raise RuntimeError("Inserted process row could not be retrieved")
            return _row_to_process(row)

    def list_processes(self, computer_id: int) -> list[MonitoredProcessRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM monitored_processes WHERE computer_id = ? ORDER BY id ASC",
                (computer_id,),
            ).fetchall()
            return [_row_to_process(r) for r in rows]

    def update_process(
        self, computer_id: int, proc_id: int, patch: MonitoredProcessUpdate
    ) -> MonitoredProcessRecord | None:
        raw_fields = patch.model_dump(exclude_unset=True)
        fields = {
            k: (v.strip() if isinstance(v, str) else v)
            for k, v in raw_fields.items()
            if k in _ALLOWED_PROCESS_UPDATE_FIELDS
        }
        if not fields:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM monitored_processes WHERE id = ? AND computer_id = ?",
                    (proc_id, computer_id),
                ).fetchone()
                return _row_to_process(row) if row else None

        set_clause = ", ".join(f"{col} = ?" for col in fields)
        params = list(fields.values()) + [proc_id, computer_id]
        with self.db.connection() as conn:
            cur = conn.execute(
                f"UPDATE monitored_processes SET {set_clause} WHERE id = ? AND computer_id = ?",
                params,
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT * FROM monitored_processes WHERE id = ?", (proc_id,)
            ).fetchone()
            return _row_to_process(row) if row else None

    def delete_process(self, computer_id: int, proc_id: int) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute(
                "DELETE FROM monitored_processes WHERE id = ? AND computer_id = ?",
                (proc_id, computer_id),
            )
            return cur.rowcount > 0

    # --- Anomaly Episodes & Event History ---

    def load_active_episodes(self) -> list[tuple[int, ActiveAnomaly]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM anomaly_events WHERE status = 'active' ORDER BY id ASC"
            ).fetchall()
            result: list[tuple[int, ActiveAnomaly]] = []
            for r in rows:
                result.append(
                    (
                        int(r["computer_id"]),
                        ActiveAnomaly(
                            id=int(r["id"]),
                            metric_key=str(r["metric_key"]),
                            anomaly_type=r["anomaly_type"],
                            target_label=str(r["target_label"]),
                            process_name=r["process_name"],
                            core_index=r["core_index"],
                            threshold_value=float(r["threshold_value"]),
                            measured_value=float(r["measured_value"]),
                            peak_value=float(r["peak_value"]),
                            unit=str(r["unit"]),
                            started_at=str(r["started_at"]),
                        ),
                    )
                )
            return result

    def open_episode(
        self,
        *,
        computer_id: int,
        computer_name: str,
        metric_key: str,
        anomaly_type: str,
        target_label: str,
        process_name: str | None,
        core_index: int | None,
        threshold_value: float,
        measured_value: float,
        unit: str,
        started_at: str,
    ) -> ActiveAnomaly:
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO anomaly_events (
                    computer_id, computer_name, metric_key, anomaly_type,
                    target_label, process_name, core_index,
                    threshold_value, measured_value, peak_value, unit,
                    started_at, ended_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 'active')
                """,
                (
                    computer_id,
                    computer_name,
                    metric_key,
                    anomaly_type,
                    target_label,
                    process_name,
                    core_index,
                    threshold_value,
                    measured_value,
                    measured_value,
                    unit,
                    started_at,
                ),
            )
            event_id = int(cur.lastrowid)
        return ActiveAnomaly(
            id=event_id,
            metric_key=metric_key,
            anomaly_type=anomaly_type,  # type: ignore[arg-type]
            target_label=target_label,
            process_name=process_name,
            core_index=core_index,
            threshold_value=threshold_value,
            measured_value=measured_value,
            peak_value=measured_value,
            unit=unit,
            started_at=started_at,
        )

    def update_episode_peak(self, event_id: int, peak_value: float) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE anomaly_events SET peak_value = ? WHERE id = ?",
                (peak_value, event_id),
            )

    def resolve_episode(self, event_id: int, ended_at: str) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE anomaly_events SET status = 'resolved', ended_at = ? WHERE id = ?",
                (ended_at, event_id),
            )

    def list_events(
        self,
        *,
        computer_id: int | None = None,
        process_name: str | None = None,
        anomaly_type: str | None = None,
        status: str | None = None,
        from_time: str | None = None,
        to_time: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[AnomalyEventResponse]]:
        clauses: list[str] = []
        params: list[object] = []

        if computer_id is not None:
            clauses.append("computer_id = ?")
            params.append(computer_id)
        if process_name:
            clauses.append("LOWER(process_name) LIKE LOWER(?)")
            params.append(f"%{process_name.strip()}%")
        if anomaly_type:
            clauses.append("anomaly_type = ?")
            params.append(anomaly_type)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if from_time:
            clauses.append("started_at >= ?")
            params.append(normalize_iso_utc(from_time))
        if to_time:
            clauses.append("started_at <= ?")
            params.append(normalize_iso_utc(to_time))

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.connection() as conn:
            count_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM anomaly_events {where}", params
            ).fetchone()
            total = int(count_row["cnt"]) if count_row else 0

            rows = conn.execute(
                f"""
                SELECT * FROM anomaly_events
                {where}
                ORDER BY started_at DESC, id DESC
                LIMIT ? OFFSET ?
                """,
                params + [limit, offset],
            ).fetchall()
            return total, [_row_to_event(r) for r in rows]
