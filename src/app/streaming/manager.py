"""WebSocket Connection Manager for managing active client connections and event broadcasting."""

from __future__ import annotations

import asyncio

from fastapi import WebSocket, WebSocketDisconnect

from src.app.logging.logger import get_logger
from src.app.streaming.types import RealtimeEvent

logger = get_logger("streaming.manager")


class ConnectionManager:
    """Manages active WebSocket connections mapped to client and session IDs."""

    def __init__(self) -> None:
        # client_id -> WebSocket
        self._active_connections: dict[str, WebSocket] = {}
        # session_id -> set of client_ids
        self._session_clients: dict[str, set[str]] = {}
        # client_id -> session_id
        self._client_sessions: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self,
        websocket: WebSocket,
        client_id: str,
        session_id: str | None = None,
    ) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._active_connections[client_id] = websocket
            if session_id:
                self._client_sessions[client_id] = session_id
                if session_id not in self._session_clients:
                    self._session_clients[session_id] = set()
                self._session_clients[session_id].add(client_id)

        logger.info(
            "WebSocket connected | client_id=%s session_id=%s (active=%d)",
            client_id,
            session_id,
            len(self._active_connections),
        )

    async def disconnect(
        self,
        client_id: str,
        session_id: str | None = None,
    ) -> None:
        """Remove a client connection from active registries."""
        async with self._lock:
            self._active_connections.pop(client_id, None)
            bound_sid = self._client_sessions.pop(client_id, None)
            sid = bound_sid or session_id
            if sid and sid in self._session_clients:
                self._session_clients[sid].discard(client_id)
                if not self._session_clients[sid]:
                    del self._session_clients[sid]

        logger.info(
            "WebSocket disconnected | client_id=%s session_id=%s (active=%d)",
            client_id,
            session_id,
            len(self._active_connections),
        )

    async def bind_session(self, client_id: str, session_id: str) -> None:
        """Associate an existing connected client with a session ID."""
        async with self._lock:
            previous = self._client_sessions.get(client_id)
            if previous and previous != session_id:
                clients = self._session_clients.get(previous)
                if clients is not None:
                    clients.discard(client_id)
                    if not clients:
                        self._session_clients.pop(previous, None)
            self._client_sessions[client_id] = session_id
            if session_id not in self._session_clients:
                self._session_clients[session_id] = set()
            self._session_clients[session_id].add(client_id)

    def get_client_session(self, client_id: str) -> str | None:
        """Get the active session ID bound to a connected client."""
        return self._client_sessions.get(client_id)

    async def send_event(self, client_id: str, event: RealtimeEvent) -> bool:
        """Send a structured event to a specific client."""
        ws = self._active_connections.get(client_id)
        if not ws:
            return False

        try:
            await ws.send_json(event.to_dict())
            return True
        except (WebSocketDisconnect, RuntimeError) as e:
            logger.warning(
                "Failed to send event to client_id=%s (disconnected): %s",
                client_id,
                e,
            )
            await self.disconnect(client_id)
            return False

    async def broadcast_to_session(self, session_id: str, event: RealtimeEvent) -> int:
        """Broadcast an event to all clients bound to a session."""
        clients = list(self._session_clients.get(session_id, set()))
        if not clients:
            return 0

        tasks = [self.send_event(cid, event) for cid in clients]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return sum(1 for r in results if r is True)

    def is_connected(self, client_id: str) -> bool:
        """Check if client is currently connected."""
        return client_id in self._active_connections

    def has_other_session_clients(self, session_id: str, client_id: str) -> bool:
        """Return whether another connection is bound to this session."""
        return bool(self._session_clients.get(session_id, set()) - {client_id})

    @property
    def total_active(self) -> int:
        """Get count of active connections."""
        return len(self._active_connections)
