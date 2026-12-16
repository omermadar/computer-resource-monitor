"""Pydantic schemas for the Monitoring Agent HTTP API (Task-Manager CPU scale 0-100%)."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness and host identity response for GET /health."""

    status: str = "ok"
    os_type: str
    hostname: str
    uptime_sec: float


class SystemInfoResponse(BaseModel):
    """Static hardware/OS metadata discovered on first Server connect."""

    hostname: str
    os_type: str
    os_version: str
    logical_cpu_count: int
    total_ram_mb: float


class ProcessSample(BaseModel):
    """Single OS process sample normalized to total host capacity."""

    pid: int
    name: str
    exe: str = ""
    cmdline: str = ""
    cpu_percent: float = 0.0
    ram_mb: float = 0.0
    ram_percent: float = 0.0


class ProcessSummary(BaseModel):
    """Process list entry grouped by name for the Dashboard process picker."""

    name: str
    exe: str = ""
    instance_count: int
    cpu_percent: float
    ram_mb: float


class MetricsResponse(BaseModel):
    """Full point-in-time host snapshot returned by GET /metrics."""

    timestamp: datetime
    hostname: str
    os_type: str
    logical_cpu_count: int
    cpu_total_percent: float
    cpu_per_core: list[float] = Field(default_factory=list)
    ram_total_mb: float
    ram_used_mb: float
    ram_percent: float
    processes: list[ProcessSample] = Field(default_factory=list)
