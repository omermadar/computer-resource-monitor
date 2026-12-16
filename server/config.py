"""Central Server configuration loaded from environment variables."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Runtime settings parsed from environment variables with safe local defaults."""

    db_path: Path
    poll_failure_threshold: int
    http_connect_timeout: float
    http_read_timeout: float
    default_core_cpu_threshold: float
    seed_computers: list[tuple[str, str, int]]


def _parse_seed_computers(raw: str) -> list[tuple[str, str, int]]:
    items: list[tuple[str, str, int]] = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry or "=" not in entry:
            continue
        name, addr = entry.split("=", 1)
        host, _, port_str = addr.strip().rpartition(":")
        if not host:
            continue
        try:
            port = int(port_str)
        except ValueError:
            continue
        items.append((name.strip(), host.strip(), port))
    return items


def load_settings() -> Settings:
    default_db = Path(__file__).resolve().parent.parent / "data" / "monitor.db"
    db_path = Path(os.getenv("DB_PATH", str(default_db)))
    return Settings(
        db_path=db_path,
        poll_failure_threshold=max(int(os.getenv("POLL_FAILURE_THRESHOLD", "2")), 1),
        http_connect_timeout=float(os.getenv("HTTP_CONNECT_TIMEOUT", "2.0")),
        http_read_timeout=float(os.getenv("HTTP_READ_TIMEOUT", "3.0")),
        default_core_cpu_threshold=float(os.getenv("DEFAULT_CORE_CPU_THRESHOLD", "85.0")),
        seed_computers=_parse_seed_computers(os.getenv("SEED_COMPUTERS", "")),
    )
