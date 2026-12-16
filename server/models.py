"""Pydantic schemas for Central Server REST and WebSocket payloads."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator

AnomalyType = Literal["total_cpu", "core_cpu", "total_ram", "process_cpu", "process_ram"]
AnomalyStatus = Literal["active", "resolved"]
ConnectionStatus = Literal["connected", "disconnected", "pending"]
MatchType = Literal["name", "executable"]


def _require_non_blank(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("must not be empty or whitespace")
    return stripped


def _require_non_blank_optional(value: str | None) -> str | None:
    if value is None:
        return None
    return _require_non_blank(value)


def _validate_core_threshold_list(values: list[float | None] | None) -> list[float | None] | None:
    if values is None:
        return None
    for item in values:
        if item is not None and (item < 0.0 or item > 100.0):
            raise ValueError("each core threshold must be between 0 and 100")
    return values


class ComputerCreate(BaseModel):
    """Payload to register a new monitored computer and its initial alert thresholds."""

    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=8001, ge=1, le=65535)
    poll_interval_sec: float = Field(default=2.0, ge=0.5, le=60.0)
    total_cpu_threshold: float | None = Field(default=80.0, ge=0.0, le=100.0)
    ram_threshold_percent: float | None = Field(default=80.0, ge=0.0, le=100.0)
    core_thresholds: list[float | None] = Field(default_factory=list)

    @field_validator("name", "host")
    @classmethod
    def _strip_required(cls, v: str) -> str:
        return _require_non_blank(v)

    @field_validator("core_thresholds")
    @classmethod
    def _check_cores(cls, v: list[float | None]) -> list[float | None]:
        res = _validate_core_threshold_list(v)
        return res if res is not None else []


class ComputerUpdate(BaseModel):
    """Partial update payload for editing a computer's endpoint, polling, or thresholds."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    host: str | None = Field(default=None, min_length=1, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    poll_interval_sec: float | None = Field(default=None, ge=0.5, le=60.0)
    total_cpu_threshold: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    core_thresholds: list[float | None] | None = None

    @field_validator("name", "host")
    @classmethod
    def _strip_optional(cls, v: str | None) -> str | None:
        return _require_non_blank_optional(v)

    @field_validator("core_thresholds")
    @classmethod
    def _check_cores(cls, v: list[float | None] | None) -> list[float | None] | None:
        return _validate_core_threshold_list(v)


class MonitoredProcessCreate(BaseModel):
    """Rule definition to match and alert on a process by name or executable path."""

    match_type: MatchType = "name"
    match_value: str = Field(min_length=1, max_length=260)
    display_label: str | None = Field(default=None, max_length=120)
    cpu_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_mb: float | None = Field(default=None, ge=0.0)

    @field_validator("match_value")
    @classmethod
    def _strip_match_value(cls, v: str) -> str:
        return _require_non_blank(v)

    @field_validator("display_label")
    @classmethod
    def _clean_label(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None


class MonitoredProcessUpdate(BaseModel):
    """Partial update payload for a monitored process's label or CPU/RAM thresholds."""

    display_label: str | None = Field(default=None, max_length=120)
    cpu_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_mb: float | None = Field(default=None, ge=0.0)

    @field_validator("display_label")
    @classmethod
    def _strip_label(cls, v: str | None) -> str | None:
        return _require_non_blank_optional(v)


class ProcessPidDetail(BaseModel):
    """Per-PID CPU, RAM, executable, and command line shown in expandable rows."""

    pid: int
    name: str
    exe: str = ""
    cmdline: str = ""
    cpu_percent: float
    ram_mb: float
    ram_percent: float


class MonitoredProcessView(BaseModel):
    """Configured process rule combined with live multi-PID aggregated metrics."""

    id: int
    computer_id: int
    match_type: MatchType
    match_value: str
    display_label: str
    cpu_threshold_percent: float | None
    ram_threshold_mb: float | None
    running: bool = False
    instance_count: int = 0
    cpu_percent: float = 0.0
    ram_mb: float = 0.0
    ram_percent: float = 0.0
    pids: list[ProcessPidDetail] = Field(default_factory=list)


class LiveMetrics(BaseModel):
    """Latest overall CPU, per-core CPU, and RAM snapshot from a host."""

    timestamp: str
    cpu_total_percent: float
    cpu_per_core: list[float]
    ram_total_mb: float
    ram_used_mb: float
    ram_percent: float


class ActiveAnomaly(BaseModel):
    """Currently open threshold-breach episode tracked on a computer."""

    id: int
    metric_key: str
    anomaly_type: AnomalyType
    target_label: str
    process_name: str | None = None
    core_index: int | None = None
    threshold_value: float
    measured_value: float
    peak_value: float
    unit: str
    started_at: str


class ComputerView(BaseModel):
    """Canonical computer state returned by REST endpoints and pushed over WebSocket."""

    id: int
    name: str
    host: str
    port: int
    poll_interval_sec: float
    os_type: str | None = None
    logical_cpu_count: int | None = None
    total_ram_mb: float | None = None
    total_cpu_threshold: float | None = 80.0
    ram_threshold_percent: float | None = 80.0
    core_thresholds: list[float | None] = Field(default_factory=list)
    status: ConnectionStatus = "pending"
    last_seen: str | None = None
    last_error: str | None = None
    live_metrics: LiveMetrics | None = None
    monitored_processes: list[MonitoredProcessView] = Field(default_factory=list)
    active_anomalies: list[ActiveAnomaly] = Field(default_factory=list)
    created_at: str
    updated_at: str


class AnomalyEventResponse(BaseModel):
    """Persisted anomaly episode record returned by Event History queries."""

    id: int
    computer_id: int
    computer_name: str
    metric_key: str
    anomaly_type: AnomalyType
    target_label: str
    process_name: str | None = None
    core_index: int | None = None
    threshold_value: float
    measured_value: float
    peak_value: float
    unit: str
    started_at: str
    ended_at: str | None = None
    status: AnomalyStatus


class EventListResponse(BaseModel):
    """Paginated Event History response containing total matching count and items."""

    total: int
    items: list[AnomalyEventResponse]


class AvailableProcess(BaseModel):
    """Grouped running process summary returned by the Agent for UI selection."""

    name: str
    exe: str = ""
    instance_count: int
    cpu_percent: float
    ram_mb: float
