"""Unit and resilience tests for WebSocket alert streaming (Phase 7)."""

import pytest
import asyncio
from unittest.mock import AsyncMock
from fastapi import WebSocket

from app.api.v1.websocket_manager import WebSocketConnectionManager


@pytest.mark.asyncio
async def test_websocket_manager_connect_broadcast_disconnect():
    """Test WebSocketConnectionManager connect, broadcast, and disconnect lifecycle."""
    mgr = WebSocketConnectionManager()
    mgr.set_loop(asyncio.get_running_loop())

    # Create mock WebSocket clients
    mock_ws1 = AsyncMock(spec=WebSocket)
    mock_ws2 = AsyncMock(spec=WebSocket)

    await mgr.connect(mock_ws1)
    await mgr.connect(mock_ws2)
    assert len(mgr._active_connections) == 2

    # Broadcast message
    payload = {"type": "NEW_ALERT", "alert": {"id": "alt-test", "severity": "HIGH"}}
    await mgr.broadcast(payload)

    mock_ws1.send_json.assert_awaited_once_with(payload)
    mock_ws2.send_json.assert_awaited_once_with(payload)

    # Disconnect client 1
    await mgr.disconnect(mock_ws1)
    assert len(mgr._active_connections) == 1

    # Disconnect client 2
    await mgr.disconnect(mock_ws2)
    assert len(mgr._active_connections) == 0


@pytest.mark.asyncio
async def test_websocket_manager_prunes_dead_connections_on_failure():
    """Test that a failing client WebSocket is pruned without raising an exception."""
    mgr = WebSocketConnectionManager()
    mgr.set_loop(asyncio.get_running_loop())

    good_ws = AsyncMock(spec=WebSocket)
    broken_ws = AsyncMock(spec=WebSocket)
    broken_ws.send_json.side_effect = RuntimeError("Connection dropped")

    await mgr.connect(good_ws)
    await mgr.connect(broken_ws)
    assert len(mgr._active_connections) == 2

    # Broadcast should succeed and prune broken_ws
    payload = {"type": "NEW_ALERT", "title": "Intrusion"}
    await mgr.broadcast(payload)

    good_ws.send_json.assert_awaited_once_with(payload)
    assert len(mgr._active_connections) == 1
    assert good_ws in mgr._active_connections
    assert broken_ws not in mgr._active_connections
