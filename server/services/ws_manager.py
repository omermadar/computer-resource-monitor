"""WebSocket connection hub broadcasting live computer snapshots and updates."""

from __future__ import annotations

from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Tracks connected dashboard WebSockets and broadcasts JSON state frames."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    @property
    def client_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket, initial_payload: dict[str, Any]) -> None:
        """Accept a dashboard WebSocket and immediately push the full computer snapshot."""
        await websocket.accept()
        self._connections.add(websocket)
        await websocket.send_json(initial_payload)

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a closed dashboard WebSocket client."""
        self._connections.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        """Fan out a live frame to all connected clients, pruning broken sockets."""
        if not self._connections:
            return
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._connections.discard(ws)
