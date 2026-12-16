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
    collector.start()
    try:
        yield
    finally:
        collector.stop()


app = FastAPI(title="Resource Monitor Agent", version="1.0.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return collector.get_health()


@app.get("/system-info", response_model=SystemInfoResponse)
def system_info() -> SystemInfoResponse:
    return collector.get_system_info()


@app.get("/processes", response_model=list[ProcessSummary])
def list_processes() -> list[ProcessSummary]:
    return collector.get_process_summaries()


@app.get("/metrics", response_model=MetricsResponse)
def metrics() -> MetricsResponse:
    return collector.get_latest_metrics()
