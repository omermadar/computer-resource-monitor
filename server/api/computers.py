"""REST routes for managing monitored computers and per-computer processes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException, Request, status
import httpx

from server.db.repository import MonitoredProcessRecord
from server.models import (
    AvailableProcess,
    ComputerCreate,
    ComputerUpdate,
    ComputerView,
    MonitoredProcessCreate,
    MonitoredProcessUpdate,
    MonitoredProcessView,
)

router = APIRouter(prefix="/api/computers", tags=["computers"])


def _fallback_process_view(proc: MonitoredProcessRecord) -> MonitoredProcessView:
    return MonitoredProcessView(
        id=proc.id,
        computer_id=proc.computer_id,
        match_type=proc.match_type,  # type: ignore[arg-type]
        match_value=proc.match_value,
        display_label=proc.display_label,
        cpu_threshold_percent=proc.cpu_threshold_percent,
        ram_threshold_mb=proc.ram_threshold_mb,
    )


@router.get("", response_model=list[ComputerView])
def list_computers(request: Request) -> list[ComputerView]:
    """Return all configured computers with their latest live telemetry and active anomalies."""
    return request.app.state.poller.get_snapshot()


@router.post("", response_model=ComputerView, status_code=status.HTTP_201_CREATED)
async def create_computer(payload: ComputerCreate, request: Request) -> ComputerView:
    """Register a new monitored host, start its polling loop, and run an immediate first poll."""
    repo = request.app.state.repo
    poller = request.app.state.poller
    try:
        comp = repo.create_computer(payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Computer '{payload.name}' already exists.",
        ) from exc
    await poller.add_or_restart_computer(comp.id)
    view = await poller.poll_once(comp.id)
    if view is None:
        raise HTTPException(status_code=500, detail="Failed to initialize computer state")
    return view


@router.get("/{computer_id}", response_model=ComputerView)
def get_computer(computer_id: int, request: Request) -> ComputerView:
    view = request.app.state.poller.get_computer_view(computer_id)
    if view is None:
        raise HTTPException(status_code=404, detail="Computer not found")
    return view


@router.put("/{computer_id}", response_model=ComputerView)
async def update_computer(
    computer_id: int, payload: ComputerUpdate, request: Request
) -> ComputerView:
    repo = request.app.state.repo
    poller = request.app.state.poller
    existing = repo.get_computer(computer_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Computer not found")

    try:
        updated = repo.update_computer(computer_id, payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Computer '{payload.name}' already exists.",
        ) from exc

    if updated is None:
        raise HTTPException(status_code=500, detail="Failed to update computer")
    endpoint_changed = (
        existing.host != updated.host
        or existing.port != updated.port
        or existing.poll_interval_sec != updated.poll_interval_sec
    )
    if endpoint_changed:
        await poller.add_or_restart_computer(computer_id)

    view = await poller.poll_once(computer_id)
    if view is None:
        raise HTTPException(status_code=500, detail="Failed to refresh computer state")
    return view


@router.delete("/{computer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_computer(computer_id: int, request: Request) -> None:
    repo = request.app.state.repo
    poller = request.app.state.poller
    if repo.get_computer(computer_id) is None:
        raise HTTPException(status_code=404, detail="Computer not found")
    await poller.remove_computer(computer_id)
    repo.delete_computer(computer_id)


@router.get("/{computer_id}/available-processes", response_model=list[AvailableProcess])
async def available_processes(computer_id: int, request: Request) -> list[AvailableProcess]:
    try:
        return await request.app.state.poller.fetch_available_processes(computer_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Computer not found") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach agent for process list: {exc}",
        ) from exc


@router.post(
    "/{computer_id}/processes",
    response_model=MonitoredProcessView,
    status_code=status.HTTP_201_CREATED,
)
async def add_monitored_process(
    computer_id: int, payload: MonitoredProcessCreate, request: Request
) -> MonitoredProcessView:
    repo = request.app.state.repo
    poller = request.app.state.poller
    if repo.get_computer(computer_id) is None:
        raise HTTPException(status_code=404, detail="Computer not found")

    try:
        proc = repo.add_process(computer_id, payload)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Process '{payload.match_value}' is already monitored on this computer.",
        ) from exc

    view = await poller.poll_once(computer_id)
    if view is not None:
        for item in view.monitored_processes:
            if item.id == proc.id:
                return item

    return _fallback_process_view(proc)


@router.put("/{computer_id}/processes/{proc_id}", response_model=MonitoredProcessView)
async def update_monitored_process(
    computer_id: int, proc_id: int, payload: MonitoredProcessUpdate, request: Request
) -> MonitoredProcessView:
    repo = request.app.state.repo
    poller = request.app.state.poller
    updated = repo.update_process(computer_id, proc_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Monitored process not found")

    view = await poller.poll_once(computer_id)
    if view is not None:
        for item in view.monitored_processes:
            if item.id == proc_id:
                return item

    return _fallback_process_view(updated)


@router.delete("/{computer_id}/processes/{proc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitored_process(
    computer_id: int, proc_id: int, request: Request
) -> None:
    repo = request.app.state.repo
    detector = request.app.state.detector
    poller = request.app.state.poller
    if not repo.delete_process(computer_id, proc_id):
        raise HTTPException(status_code=404, detail="Monitored process not found")
    detector.resolve_for_process(computer_id, proc_id)
    await poller.poll_once(computer_id)
