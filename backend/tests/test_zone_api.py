"""API integration tests for Zone Management and Spatial Event endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.camera import Camera
from app.models.zone import Zone
from app.analytics.zones.types import IntrusionEvent, IntrusionEventType
from app.analytics.zones.zone_engine import zone_engine
from datetime import datetime, timezone


@pytest.mark.asyncio
async def test_create_polygon_zone_success(client: AsyncClient, db_session: AsyncSession):
    """Verify creating a valid polygon virtual fence zone."""
    # 1. Create parent camera
    camera = Camera(
        id="cam-zone-test1",
        name="Sector Gate 01",
        rtsp_url="rtsp://mediamtx:8554/bop01",
        status="ACTIVE",
    )
    db_session.add(camera)
    await db_session.commit()

    # 2. Post polygon zone
    payload = {
        "camera_id": "cam-zone-test1",
        "name": "Restricted Perimeter A",
        "zone_type": "POLYGON",
        "geometry": {
            "type": "polygon",
            "points": [[100, 100], [500, 100], [500, 400], [100, 400]],
        },
        "enabled": True,
        "configuration": {
            "target_object_types": ["person", "car"],
            "direction": "ANY",
            "dwell_threshold_seconds": 12.5,
        },
    }

    response = await client.post("/api/v1/zones", json=payload)
    assert response.status_code == 201
    data = response.json()

    assert data["name"] == "Restricted Perimeter A"
    assert data["camera_id"] == "cam-zone-test1"
    assert data["zone_type"] == "POLYGON"
    assert len(data["geometry"]["points"]) == 4
    assert data["configuration"]["dwell_threshold_seconds"] == 12.5
    assert data["id"].startswith("zone-")


@pytest.mark.asyncio
async def test_create_line_zone_success(client: AsyncClient, db_session: AsyncSession):
    """Verify creating a valid line crossing zone."""
    camera = Camera(
        id="cam-zone-test2",
        name="Sector Gate 02",
        rtsp_url="rtsp://mediamtx:8554/bop02",
        status="ACTIVE",
    )
    db_session.add(camera)
    await db_session.commit()

    payload = {
        "camera_id": "cam-zone-test2",
        "name": "Border Crossing Tripwire",
        "zone_type": "LINE",
        "geometry": {
            "type": "line",
            "points": [[100, 300], [700, 300]],
        },
        "enabled": True,
        "configuration": {
            "target_object_types": ["vehicle", "car", "person"],
            "direction": "A_TO_B",
            "dwell_threshold_seconds": 10.0,
        },
    }

    response = await client.post("/api/v1/zones", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["zone_type"] == "LINE"
    assert len(data["geometry"]["points"]) == 2
    assert data["configuration"]["direction"] == "A_TO_B"


@pytest.mark.asyncio
async def test_create_zone_invalid_geometry_fails(client: AsyncClient, db_session: AsyncSession):
    """Verify validation rejects polygon with < 3 points or line with != 2 points."""
    camera = Camera(
        id="cam-zone-test3",
        name="Sector Gate 03",
        rtsp_url="rtsp://mediamtx:8554/bop01",
    )
    db_session.add(camera)
    await db_session.commit()

    # 1. Polygon with only 2 vertices
    bad_poly = {
        "camera_id": "cam-zone-test3",
        "name": "Invalid Polygon",
        "zone_type": "POLYGON",
        "geometry": {"type": "polygon", "points": [[100, 100], [200, 200]]},
    }
    resp1 = await client.post("/api/v1/zones", json=bad_poly)
    assert resp1.status_code in {400, 422}

    # 2. Line with 3 points
    bad_line = {
        "camera_id": "cam-zone-test3",
        "name": "Invalid Line",
        "zone_type": "LINE",
        "geometry": {"type": "line", "points": [[100, 100], [200, 200], [300, 300]]},
    }
    resp2 = await client.post("/api/v1/zones", json=bad_line)
    assert resp2.status_code in {400, 422}


@pytest.mark.asyncio
async def test_create_zone_nonexistent_camera_404(client: AsyncClient):
    """Verify 404 when attempting to create a zone on a non-existent camera."""
    payload = {
        "camera_id": "nonexistent-cam-id",
        "name": "Ghost Zone",
        "zone_type": "POLYGON",
        "geometry": {"type": "polygon", "points": [[100, 100], [200, 100], [200, 200]]},
    }
    response = await client.post("/api/v1/zones", json=payload)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_zones_and_filtering(client: AsyncClient, db_session: AsyncSession):
    """Verify zone listing and filtering by camera, enabled, and zone_type."""
    cam1 = Camera(id="cam-filter-1", name="Cam 1", rtsp_url="rtsp://dummy/1")
    cam2 = Camera(id="cam-filter-2", name="Cam 2", rtsp_url="rtsp://dummy/2")
    db_session.add_all([cam1, cam2])
    await db_session.commit()

    z1 = Zone(
        id="zone-f1",
        camera_id="cam-filter-1",
        name="Zone Poly Active",
        zone_type="POLYGON",
        geometry={"type": "polygon", "points": [[10, 10], [50, 10], [50, 50]]},
        enabled=True,
        configuration={"target_object_types": ["person"], "direction": "ANY", "dwell_threshold_seconds": 10},
    )
    z2 = Zone(
        id="zone-f2",
        camera_id="cam-filter-1",
        name="Zone Line Disabled",
        zone_type="LINE",
        geometry={"type": "line", "points": [[0, 0], [100, 100]]},
        enabled=False,
        configuration={"target_object_types": ["car"], "direction": "A_TO_B", "dwell_threshold_seconds": 10},
    )
    z3 = Zone(
        id="zone-f3",
        camera_id="cam-filter-2",
        name="Zone Cam2",
        zone_type="POLYGON",
        geometry={"type": "polygon", "points": [[10, 10], [50, 10], [50, 50]]},
        enabled=True,
        configuration={"target_object_types": ["person"], "direction": "ANY", "dwell_threshold_seconds": 10},
    )
    db_session.add_all([z1, z2, z3])
    await db_session.commit()

    # Filter by camera_id
    resp = await client.get("/api/v1/zones?camera_id=cam-filter-1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2

    # Filter by enabled=true
    resp_enabled = await client.get("/api/v1/zones?enabled=true")
    assert resp_enabled.status_code == 200
    assert resp_enabled.json()["total"] == 2

    # Filter by zone_type=LINE
    resp_line = await client.get("/api/v1/zones?zone_type=LINE")
    assert resp_line.status_code == 200
    assert resp_line.json()["total"] == 1
    assert resp_line.json()["items"][0]["id"] == "zone-f2"


@pytest.mark.asyncio
async def test_update_and_delete_zone(client: AsyncClient, db_session: AsyncSession):
    """Verify updating zone properties and deleting a zone."""
    cam = Camera(id="cam-crud-1", name="Cam CRUD", rtsp_url="rtsp://dummy/crud")
    db_session.add(cam)
    await db_session.commit()

    zone = Zone(
        id="zone-to-edit",
        camera_id="cam-crud-1",
        name="Initial Name",
        zone_type="POLYGON",
        geometry={"type": "polygon", "points": [[10, 10], [50, 10], [50, 50]]},
        enabled=True,
        configuration={"target_object_types": ["person"], "direction": "ANY", "dwell_threshold_seconds": 10},
    )
    db_session.add(zone)
    await db_session.commit()

    # 1. Update zone name and disabled state
    patch_resp = await client.patch(
        "/api/v1/zones/zone-to-edit",
        json={"name": "Updated Name", "enabled": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "Updated Name"
    assert patch_resp.json()["enabled"] is False

    # 2. Get updated zone
    get_resp = await client.get("/api/v1/zones/zone-to-edit")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Updated Name"

    # 3. Delete zone
    del_resp = await client.delete("/api/v1/zones/zone-to-edit")
    assert del_resp.status_code == 204

    # 4. Confirm 404 after deletion
    get_after = await client.get("/api/v1/zones/zone-to-edit")
    assert get_after.status_code == 404


@pytest.mark.asyncio
async def test_recent_intrusion_events_endpoint(client: AsyncClient):
    """Verify querying recent spatial intrusion events from the in-memory engine buffer."""
    # Seed an event in zone_engine
    ev = IntrusionEvent(
        id="ev-test-101",
        camera_id="cam-events-test",
        zone_id="zone-test-x",
        zone_name="Perimeter North",
        track_id=42,
        object_type="person",
        event_type=IntrusionEventType.ZONE_ENTRY.value,
        timestamp=datetime.now(timezone.utc),
        position=(350, 250),
        dwell_duration_seconds=0.0,
    )
    zone_engine._record_event(ev)

    response = await client.get("/api/v1/zones/events/recent?camera_id=cam-events-test")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    found = any(item["id"] == "ev-test-101" for item in data["items"])
    assert found is True
