"""SQLite connection manager and schema initializer (WAL mode)."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
import threading
from typing import Iterator

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS computers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    host TEXT NOT NULL,
    port INTEGER NOT NULL DEFAULT 8001,
    poll_interval_sec REAL NOT NULL DEFAULT 2.0,
    os_type TEXT,
    logical_cpu_count INTEGER,
    total_ram_mb REAL,
    total_cpu_threshold REAL,
    ram_threshold_percent REAL,
    core_thresholds_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS monitored_processes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    computer_id INTEGER NOT NULL REFERENCES computers(id) ON DELETE CASCADE,
    match_type TEXT NOT NULL CHECK(match_type IN ('name', 'executable')),
    match_value TEXT NOT NULL,
    display_label TEXT NOT NULL,
    cpu_threshold_percent REAL,
    ram_threshold_mb REAL,
    created_at TEXT NOT NULL,
    UNIQUE(computer_id, match_type, match_value)
);

CREATE TABLE IF NOT EXISTS anomaly_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    computer_id INTEGER NOT NULL REFERENCES computers(id) ON DELETE CASCADE,
    computer_name TEXT NOT NULL,
    metric_key TEXT NOT NULL,
    anomaly_type TEXT NOT NULL,
    target_label TEXT NOT NULL,
    process_name TEXT,
    core_index INTEGER,
    threshold_value REAL NOT NULL,
    measured_value REAL NOT NULL,
    peak_value REAL NOT NULL,
    unit TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    status TEXT NOT NULL CHECK(status IN ('active', 'resolved'))
);

CREATE INDEX IF NOT EXISTS idx_events_computer_time
    ON anomaly_events(computer_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_type_time
    ON anomaly_events(anomaly_type, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_process_time
    ON anomaly_events(process_name, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_started
    ON anomaly_events(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_status
    ON anomaly_events(status);
"""


class Database:
    """Thread-safe SQLite wrapper using WAL mode for concurrent reads and writes."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None

    def initialize(self) -> None:
        """Open SQLite in WAL mode, enable foreign keys, and apply idempotent schema DDL."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        self._conn = conn

    def close(self) -> None:
        """Close the active SQLite connection safely."""
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield the serialized connection inside a committed/rolled-back transaction."""
        if self._conn is None:
            raise RuntimeError("Database is not initialized")
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
