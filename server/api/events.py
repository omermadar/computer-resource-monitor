"""REST route for filtered and paginated anomaly event history."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from server.models import AnomalyStatus, AnomalyType, EventListResponse

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("", response_model=EventListResponse)
def list_events(
    request: Request,
    computer_id: int | None = None,
    process_name: str | None = None,
    anomaly_type: AnomalyType | None = None,
    status: AnomalyStatus | None = None,
    from_time: str | None = None,
    to_time: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> EventListResponse:
    """Query persisted anomaly episodes filtered by computer, process, type, status, or ISO time window."""
    try:
        total, items = request.app.state.repo.list_events(
            computer_id=computer_id,
            process_name=process_name,
            anomaly_type=anomaly_type,
            status=status,
            from_time=from_time,
            to_time=to_time,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Invalid ISO-8601 timestamp for from_time or to_time.",
        ) from exc
    return EventListResponse(total=total, items=items)
