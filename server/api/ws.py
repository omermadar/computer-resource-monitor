"""WebSocket endpoint streaming initial computer snapshot and live updates."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["ws"])


@router.websocket("/ws/live")
async def live_updates(websocket: WebSocket) -> None:
    """Push an immediate computer snapshot on connect, followed by live poll updates."""
    ws_manager = websocket.app.state.ws_manager
    poller = websocket.app.state.poller
    snapshot = [view.model_dump() for view in poller.get_snapshot()]
    await ws_manager.connect(websocket, {"type": "snapshot", "computers": snapshot})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
