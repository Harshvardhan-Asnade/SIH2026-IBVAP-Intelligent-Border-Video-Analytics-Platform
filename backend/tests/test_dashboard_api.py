"""Tests for Command Center Dashboard API endpoints (Phase 8)."""

import pytest
from httpx import AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_get_dashboard_kpis(client: AsyncClient):
    """Test /api/v1/dashboard/kpi returns structured KPI statistics."""
    response = await client.get("/api/v1/dashboard/kpi")
    assert response.status_code == 200
    data = response.json()
    assert "timestamp" in data
    assert "cameras" in data
    assert "total" in data["cameras"]
    assert "streams" in data
    assert "ai" in data
    assert "alerts" in data
    assert "investigations" in data
    assert "total_events" in data


@pytest.mark.asyncio
async def test_get_dashboard_activity(client: AsyncClient):
    """Test /api/v1/dashboard/activity returns chronological activity feed."""
    response = await client.get("/api/v1/dashboard/activity?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)
    for item in data["items"]:
        assert "id" in item
        assert "item_type" in item
        assert "title" in item
        assert "severity" in item
        assert "status" in item
        assert "timestamp" in item


@pytest.mark.asyncio
async def test_get_dashboard_map(client: AsyncClient):
    """Test /api/v1/dashboard/map returns list of cameras with threat status."""
    response = await client.get("/api/v1/dashboard/map")
    assert response.status_code == 200
    data = response.json()
    assert "cameras" in data
    assert "total" in data
    assert isinstance(data["cameras"], list)
    for cam in data["cameras"]:
        assert "id" in cam
        assert "name" in cam
        assert "recent_threat_level" in cam
        assert "active_alerts_count" in cam
