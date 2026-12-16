"""Async per-computer polling loop with disconnect/reconnect and live state tracking."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import httpx

from server.config import Settings
from server.db.repository import ComputerRecord, Repository, utc_now_iso
from server.models import (
    ActiveAnomaly,
    AvailableProcess,
    ComputerView,
    ConnectionStatus,
    LiveMetrics,
    MonitoredProcessView,
)
from server.services.anomaly_detector import AnomalyDetector
from server.services.process_matcher import match_and_aggregate
from server.services.ws_manager import ConnectionManager


@dataclass
class _LiveState:
    status: ConnectionStatus = "pending"
    consecutive_failures: int = 0
    last_seen: str | None = None
    last_error: str | None = None
    live_metrics: LiveMetrics | None = None
    monitored_processes: list[MonitoredProcessView] = field(default_factory=list)
    active_anomalies: list[ActiveAnomaly] = field(default_factory=list)


class PollerService:
    """Manages independent async polling tasks for all configured computers."""

    def __init__(
        self,
        *,
        repo: Repository,
        detector: AnomalyDetector,
        ws_manager: ConnectionManager,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.repo = repo
        self.detector = detector
        self.ws_manager = ws_manager
        self.settings = settings
        self._external_client = http_client is not None
        self._client = http_client
        self._tasks: dict[int, asyncio.Task[None]] = {}
        self._poll_locks: dict[int, asyncio.Lock] = {}
        self._states: dict[int, _LiveState] = {}
        self._running = False

    async def start(self) -> None:
        """Create the shared async HTTP client and launch one polling task per computer."""
        if self._running:
            return
        self._running = True
        if self._client is None:
            timeout = httpx.Timeout(
                connect=self.settings.http_connect_timeout,
                read=self.settings.http_read_timeout,
                write=2.0,
                pool=2.0,
            )
            self._client = httpx.AsyncClient(timeout=timeout)

        for comp in self.repo.list_computers():
            self._ensure_state(comp.id)
            self._start_task(comp.id)

    async def stop(self) -> None:
        self._running = False
        tasks = list(self._tasks.values())
        self._tasks.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if self._client is not None and not self._external_client:
            await self._client.aclose()
            self._client = None

    def _ensure_state(self, computer_id: int) -> _LiveState:
        state = self._states.get(computer_id)
        if state is None:
            state = _LiveState(
                active_anomalies=self.detector.get_active_for_computer(computer_id)
            )
            self._states[computer_id] = state
        return state

    def _start_task(self, computer_id: int) -> None:
        if not self._running or computer_id in self._tasks:
            return
        self._tasks[computer_id] = asyncio.create_task(
            self._poll_loop(computer_id), name=f"poller-{computer_id}"
        )

    async def add_or_restart_computer(self, computer_id: int) -> None:
        self._ensure_state(computer_id)
        existing_task = self._tasks.pop(computer_id, None)
        if existing_task is not None:
            existing_task.cancel()
            await asyncio.gather(existing_task, return_exceptions=True)
        self._start_task(computer_id)

    def _get_poll_lock(self, computer_id: int) -> asyncio.Lock:
        lock = self._poll_locks.get(computer_id)
        if lock is None:
            lock = asyncio.Lock()
            self._poll_locks[computer_id] = lock
        return lock

    async def remove_computer(self, computer_id: int) -> None:
        task = self._tasks.pop(computer_id, None)
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.detector.resolve_all_for_computer(computer_id)
        self._states.pop(computer_id, None)
        self._poll_locks.pop(computer_id, None)
        await self.ws_manager.broadcast(
            {"type": "computer_deleted", "computer_id": computer_id}
        )

    async def poll_once(self, computer_id: int) -> ComputerView | None:
        """Execute a single serialized poll cycle for a computer."""
        async with self._get_poll_lock(computer_id):
            comp = self.repo.get_computer(computer_id)
            if comp is None or self._client is None:
                return None

            state = self._ensure_state(computer_id)
            url = f"http://{comp.host}:{comp.port}/metrics"

            try:
                resp = await self._client.get(url)
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                state.consecutive_failures += 1
                state.last_error = str(exc) or exc.__class__.__name__
                if state.consecutive_failures >= self.settings.poll_failure_threshold:
                    if state.status != "disconnected":
                        state.status = "disconnected"
                        self.detector.resolve_all_for_computer(computer_id)
                        state.active_anomalies = []
                if state.live_metrics is None:
                    rules = self.repo.list_processes(comp.id)
                    state.monitored_processes = match_and_aggregate([], rules, comp.os_type)
                view = self._build_view(comp, state)
                await self.ws_manager.broadcast({"type": "computer_update", "computer": view.model_dump()})
                return view

            now_iso = utc_now_iso()
            os_type = str(payload.get("os_type") or comp.os_type or "unknown")
            logical_cpus = int(payload.get("logical_cpu_count") or len(payload.get("cpu_per_core", [])) or 1)
            total_ram_mb = float(payload.get("ram_total_mb") or 0.0)

            if (
                comp.os_type != os_type
                or comp.logical_cpu_count != logical_cpus
                or not comp.core_thresholds
            ):
                updated = self.repo.update_discovered_hardware(
                    computer_id=comp.id,
                    os_type=os_type,
                    logical_cpu_count=logical_cpus,
                    total_ram_mb=total_ram_mb,
                    default_core_threshold=self.settings.default_core_cpu_threshold,
                )
                if updated is not None:
                    comp = updated

            live_metrics = LiveMetrics(
                timestamp=str(payload.get("timestamp") or now_iso),
                cpu_total_percent=float(payload.get("cpu_total_percent", 0.0)),
                cpu_per_core=[float(v) for v in payload.get("cpu_per_core", [])],
                ram_total_mb=total_ram_mb,
                ram_used_mb=float(payload.get("ram_used_mb", 0.0)),
                ram_percent=float(payload.get("ram_percent", 0.0)),
            )

            rules = self.repo.list_processes(comp.id)
            monitored_views = match_and_aggregate(
                payload.get("processes", []), rules, comp.os_type
            )
            active_anomalies = self.detector.evaluate(
                comp, live_metrics, monitored_views, now_iso=now_iso
            )

            state.status = "connected"
            state.consecutive_failures = 0
            state.last_seen = now_iso
            state.last_error = None
            state.live_metrics = live_metrics
            state.monitored_processes = monitored_views
            state.active_anomalies = active_anomalies

            view = self._build_view(comp, state)
            await self.ws_manager.broadcast({"type": "computer_update", "computer": view.model_dump()})
            return view

    async def _poll_loop(self, computer_id: int) -> None:
        while self._running:
            comp = self.repo.get_computer(computer_id)
            if comp is None:
                break
            await self.poll_once(computer_id)
            state = self._states.get(computer_id)
            delay = comp.poll_interval_sec
            if state and state.status == "disconnected":
                delay = min(max(delay * 2.0, 2.0), 5.0)
            await asyncio.sleep(delay)

    async def fetch_available_processes(self, computer_id: int) -> list[AvailableProcess]:
        comp = self.repo.get_computer(computer_id)
        if comp is None:
            raise LookupError("Computer not found")
        if self._client is None:
            raise RuntimeError("HTTP client unavailable")
        resp = await self._client.get(f"http://{comp.host}:{comp.port}/processes")
        resp.raise_for_status()
        return [AvailableProcess.model_validate(item) for item in resp.json()]

    def get_computer_view(self, computer_id: int) -> ComputerView | None:
        comp = self.repo.get_computer(computer_id)
        if comp is None:
            return None
        state = self._ensure_state(computer_id)
        if state.live_metrics is None:
            rules = self.repo.list_processes(computer_id)
            state.monitored_processes = match_and_aggregate([], rules, comp.os_type)
        return self._build_view(comp, state)

    def get_snapshot(self) -> list[ComputerView]:
        views: list[ComputerView] = []
        for comp in self.repo.list_computers():
            view = self.get_computer_view(comp.id)
            if view is not None:
                views.append(view)
        return views

    @staticmethod
    def _build_view(comp: ComputerRecord, state: _LiveState) -> ComputerView:
        return ComputerView(
            id=comp.id,
            name=comp.name,
            host=comp.host,
            port=comp.port,
            poll_interval_sec=comp.poll_interval_sec,
            os_type=comp.os_type,
            logical_cpu_count=comp.logical_cpu_count,
            total_ram_mb=comp.total_ram_mb,
            total_cpu_threshold=comp.total_cpu_threshold,
            ram_threshold_percent=comp.ram_threshold_percent,
            core_thresholds=comp.core_thresholds,
            status=state.status,
            last_seen=state.last_seen,
            last_error=state.last_error,
            live_metrics=state.live_metrics,
            monitored_processes=state.monitored_processes,
            active_anomalies=state.active_anomalies,
            created_at=comp.created_at,
            updated_at=comp.updated_at,
        )
