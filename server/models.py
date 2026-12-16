"""Pydantic schemas for Central Server REST and WebSocket payloads."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

AnomalyType = Literal["total_cpu", "core_cpu", "total_ram", "process_cpu", "process_ram"]
AnomalyStatus = Literal["active", "resolved"]
ConnectionStatus = Literal["connected", "disconnected", "pending"]
MatchType = Literal["name", "executable"]


class ComputerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=8001, ge=1, le=65535)
    poll_interval_sec: float = Field(default=2.0, ge=0.5, le=60.0)
    total_cpu_threshold: float | None = Field(default=80.0, ge=0.0, le=100.0)
    ram_threshold_percent: float | None = Field(default=80.0, ge=0.0, le=100.0)
    core_thresholds: list[float | None] = Field(default_factory=list)


class ComputerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    host: str | None = Field(default=None, min_length=1, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    poll_interval_sec: float | None = Field(default=None, ge=0.5, le=60.0)
    total_cpu_threshold: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    core_thresholds: list[float | None] | None = None


class MonitoredProcessCreate(BaseModel):
    match_type: MatchType = "name"
    match_value: str = Field(min_length=1, max_length=260)
    display_label: str | None = Field(default=None, max_length=120)
    cpu_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_mb: float | None = Field(default=None, ge=0.0)


class MonitoredProcessUpdate(BaseModel):
    display_label: str | None = Field(default=None, max_length=120)
    cpu_threshold_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_threshold_mb: float | None = Field(default=None, ge=0.0)


class ProcessPidDetail(BaseModel):
    pid: int
    name: str
    exe: str = ""
    cmdline: str = ""
    cpu_percent: float
    ram_mb: float
    ram_percent: float


class MonitoredProcessView(BaseModel):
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
    timestamp: str
    cpu_total_percent: float
    cpu_per_core: list[float]
    ram_total_mb: float
    ram_used_mb: float
    ram_percent: float


class ActiveAnomaly(BaseModel):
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
    total: int
    items: list[AnomalyEventResponse]


class AvailableProcess(BaseModel):
    name: str
    exe: str = ""
    instance_count: int
    cpu_percent: float
    ram_mb: float
