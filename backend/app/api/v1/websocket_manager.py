"""Thread-safe, resilient WebSocket connection manager for real-time alert delivery."""

import asyncio
import logging
from typing import Set
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class WebSocketConnectionManager:
    """Manages active browser WebSocket connections with resilience against sudden disconnects."""

    def __init__(self) -> None:
        self._active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Register the main FastAPI event loop."""
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        """Accept incoming connection and register client."""
        await websocket.accept()
        async with self._lock:
            self._active_connections.add(websocket)
        logger.info("WebSocket client connected. Active connections: %d", len(self._active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        """Unregister client on disconnect."""
        async with self._lock:
            self._active_connections.discard(websocket)
        logger.info("WebSocket client disconnected. Active connections: %d", len(self._active_connections))

    async def broadcast(self, message: dict) -> None:
        """Broadcast JSON payload to all connected clients safely."""
        async with self._lock:
            if not self._active_connections:
                return

            dead_connections = set()
            for ws in list(self._active_connections):
                try:
                    await ws.send_json(message)
                except (WebSocketDisconnect, RuntimeError, Exception) as err:
                    logger.debug("Failed to send WebSocket message to client, pruning: %s", err)
                    dead_connections.add(ws)

            for ws in dead_connections:
                self._active_connections.discard(ws)

    def broadcast_sync(self, message: dict) -> None:
        """Thread-safe broadcast helper callable from background threads."""
        try:
            loop = self._loop
            if loop and loop.is_running():
                asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)
            else:
                # Try getting the running loop if available
                try:
                    running_loop = asyncio.get_running_loop()
                    running_loop.create_task(self.broadcast(message))
                except RuntimeError:
                    pass
        except Exception as err:
            logger.debug("Failed to schedule broadcast from thread: %s", err)


# Global singleton instance
ws_manager = WebSocketConnectionManager()
