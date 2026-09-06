"""Integration tests for Event and Alert REST API endpoints (Phase 7)."""

import pytest
from httpx import AsyncClient
from datetime import datetime, timezone

from app.analytics.zones.types import IntrusionEvent
from app.services.event_service import event_service


@pytest.mark.asyncio
async def test_event_api_list_and_filter(client: AsyncClient, db_session):
    """Test listing and filtering events via REST API."""
    # Seed events
    ev1 = IntrusionEvent(
        id="api-evt-01",
        camera_id="cam-api-1",
        zone_id="zone-1",
        zone_name="Sector 1",
        track_id=10,
        object_type="person",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(100, 100),
    )
    ev2 = IntrusionEvent(
        id="api-evt-02",
        camera_id="cam-api-2",
        zone_id="zone-2",
        zone_name="Sector 2",
        track_id=20,
        object_type="car",
        event_type="ZONE_EXIT",
        timestamp=datetime.now(timezone.utc),
        position=(200, 200),
    )
    await event_service.record_intrusion_event(ev1, source_type="LIVE", camera_id="cam-api-1", session=db_session)
    await event_service.record_intrusion_event(ev2, source_type="VIDEO_ANALYSIS", analysis_id="analysis-api-2", session=db_session)

    # 1. List all
    resp = await client.get("/api/v1/events")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert data["total"] >= 2

    # 2. Filter by status=NEW
    resp_new = await client.get("/api/v1/events?status=NEW")
    assert resp_new.status_code == 200
    assert all(e["status"] == "NEW" for e in resp_new.json()["items"])

    # 3. Filter by severity=HIGH
    resp_high = await client.get("/api/v1/events?severity=HIGH")
    assert resp_high.status_code == 200
    assert all(e["severity"] == "HIGH" for e in resp_high.json()["items"])

    # 4. Filter by source_type=LIVE
    resp_live = await client.get("/api/v1/events?source_type=LIVE")
    assert resp_live.status_code == 200
    assert all(e["source_type"] == "LIVE" for e in resp_live.json()["items"])

    # 5. Filter by source_type=VIDEO_ANALYSIS
    resp_va = await client.get("/api/v1/events?source_type=VIDEO_ANALYSIS")
    assert resp_va.status_code == 200
    assert all(e["source_type"] == "VIDEO_ANALYSIS" for e in resp_va.json()["items"])


@pytest.mark.asyncio
async def test_event_api_lifecycle_transitions(client: AsyncClient, db_session):
    """Test full event status progression via API."""
    ev = IntrusionEvent(
        id="api-lc-01",
        camera_id="cam-lc-api",
        zone_id="z-lc",
        zone_name="Zone LC API",
        track_id=5,
        object_type="truck",
        event_type="LINE_CROSSING",
        timestamp=datetime.now(timezone.utc),
        position=(50, 50),
    )
    event, _ = await event_service.record_intrusion_event(ev, source_type="LIVE", camera_id="cam-lc-api", session=db_session)

    # Get details
    resp = await client.get(f"/api/v1/events/{event.id}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "NEW"

    # Acknowledge
    resp_ack = await client.post(f"/api/v1/events/{event.id}/acknowledge")
    assert resp_ack.status_code == 200
    assert resp_ack.json()["status"] == "ACKNOWLEDGED"
    assert resp_ack.json()["acknowledged_at"] is not None

    # Investigate
    resp_inv = await client.post(f"/api/v1/events/{event.id}/investigate")
    assert resp_inv.status_code == 200
    assert resp_inv.json()["status"] == "INVESTIGATING"

    # Resolve
    resp_res = await client.post(f"/api/v1/events/{event.id}/resolve")
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "RESOLVED"
    assert resp_res.json()["resolved_at"] is not None

    # Invalid transition from RESOLVED
    resp_invalid = await client.post(f"/api/v1/events/{event.id}/acknowledge")
    assert resp_invalid.status_code == 400
    assert resp_invalid.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


@pytest.mark.asyncio
async def test_alert_api_lifecycle(client: AsyncClient, db_session):
    """Test alert query and resolution endpoints."""
    ev = IntrusionEvent(
        id="api-alt-01",
        camera_id="cam-alt",
        zone_id="z-alt",
        zone_name="Zone Alert",
        track_id=12,
        object_type="person",
        event_type="ZONE_DWELL",
        timestamp=datetime.now(timezone.utc),
        position=(80, 80),
        dwell_duration_seconds=8.5,
    )
    _, alert = await event_service.record_intrusion_event(ev, source_type="LIVE", camera_id="cam-alt", session=db_session)

    # Get alert details
    resp = await client.get(f"/api/v1/alerts/{alert.id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == alert.id
    assert resp.json()["status"] == "NEW"

    # Acknowledge alert
    resp_ack = await client.post(f"/api/v1/alerts/{alert.id}/acknowledge")
    assert resp_ack.status_code == 200
    assert resp_ack.json()["status"] == "ACKNOWLEDGED"

    # Resolve alert
    resp_res = await client.post(f"/api/v1/alerts/{alert.id}/resolve")
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "RESOLVED"


@pytest.mark.asyncio
async def test_events_summary_kpi_endpoint(client: AsyncClient, db_session):
    """Test GET /api/v1/events/summary endpoint."""
    resp = await client.get("/api/v1/events/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_events" in data
    assert "unresolved_alerts" in data
    assert "by_severity" in data
    assert "by_status" in data
    assert "by_source" in data


@pytest.mark.asyncio
async def test_event_and_alert_not_found(client: AsyncClient, db_session):
    """Test 404 standardized responses for missing event or alert."""
    resp_evt = await client.get("/api/v1/events/nonexistent-evt-404")
    assert resp_evt.status_code == 404
    assert resp_evt.json()["error"]["code"] == "EVENT_NOT_FOUND"

    resp_alt = await client.get("/api/v1/alerts/nonexistent-alt-404")
    assert resp_alt.status_code == 404
    assert resp_alt.json()["error"]["code"] == "ALERT_NOT_FOUND"
