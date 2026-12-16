"""FastAPI HTTP server exposing local host & process metrics."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

try:
    from agent.collector import MetricsCollector, get_sample_interval_from_env
    from agent.models import (
        HealthResponse,
        MetricsResponse,
        ProcessSummary,
        SystemInfoResponse,
    )
except ImportError:
    from collector import MetricsCollector, get_sample_interval_from_env
    from models import (
        HealthResponse,
        MetricsResponse,
        ProcessSummary,
        SystemInfoResponse,
    )

collector = MetricsCollector(sample_interval=get_sample_interval_from_env())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Start background psutil sampling on boot and stop cleanly on shutdown."""
    collector.start()
    try:
        yield
    finally:
        collector.stop()


app = FastAPI(title="Resource Monitor Agent", version="1.0.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return agent liveness, OS type, hostname, and uptime."""
    return collector.get_health()


@app.get("/system-info", response_model=SystemInfoResponse)
def system_info() -> SystemInfoResponse:
    """Return static host hardware capacity (logical CPUs and total RAM)."""
    return collector.get_system_info()


@app.get("/processes", response_model=list[ProcessSummary])
def list_processes() -> list[ProcessSummary]:
    """Return running processes grouped by name for the Dashboard picker."""
    return collector.get_process_summaries()


@app.get("/metrics", response_model=MetricsResponse)
def metrics() -> MetricsResponse:
    """Return the latest non-blocking CPU, RAM, and per-PID metrics snapshot."""
    return collector.get_latest_metrics()
