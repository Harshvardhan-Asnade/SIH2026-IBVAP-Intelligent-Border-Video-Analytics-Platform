import pytest
import time
import numpy as np
from unittest.mock import patch
from httpx import AsyncClient
from app.services.stream import stream_manager
try:
    from tests.test_stream_manager import DummyVideoCapture
except ImportError:
    from test_stream_manager import DummyVideoCapture



@pytest.fixture(autouse=True)
def cleanup_streams():
    """Ensure all streams are stopped before and after each test."""
    stream_manager.shutdown()
    yield
    stream_manager.shutdown()


@pytest.mark.asyncio
async def test_stream_api_camera_not_found(client: AsyncClient):
    """Verify 404 returned for nonexistent camera IDs across all stream endpoints."""
    non_existent_id = "00000000-0000-0000-0000-000000000000"

    resp = await client.post(f"/api/v1/streams/{non_existent_id}/start")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"

    resp = await client.post(f"/api/v1/streams/{non_existent_id}/stop")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"

    resp = await client.post(f"/api/v1/streams/{non_existent_id}/restart")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"

    resp = await client.get(f"/api/v1/streams/{non_existent_id}/status")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"

    resp = await client.get(f"/api/v1/streams/{non_existent_id}/frame")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"


@pytest.mark.asyncio
@patch("cv2.VideoCapture")
async def test_stream_api_lifecycle(mock_cv, client: AsyncClient):
    """Verify full stream API lifecycle: start -> status -> frame -> restart -> stop."""
    mock_cv.return_value = DummyVideoCapture()

    # 1. Create a camera
    cam_data = {
        "name": "BOP 01 Alpha",
        "rtsp_url": "rtsp://mediamtx:8554/bop01",
        "location_description": "Sector 1 Gate",
        "camera_type": "FIXED",
    }
    create_resp = await client.post("/api/v1/cameras", json=cam_data)
    assert create_resp.status_code == 201
    camera_id = create_resp.json()["id"]

    # 2. Check initial stream status (INACTIVE)
    status_resp = await client.get(f"/api/v1/streams/{camera_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "INACTIVE"
    assert status_resp.json()["frames_received"] == 0

    # 3. Start stream
    start_resp = await client.post(f"/api/v1/streams/{camera_id}/start")
    assert start_resp.status_code == 200
    assert start_resp.json()["camera_id"] == camera_id
    assert start_resp.json()["message"] == "Stream started successfully"

    # Allow thread to capture frames
    time.sleep(0.15)

    # 4. Check active stream status
    active_status_resp = await client.get(f"/api/v1/streams/{camera_id}/status")
    assert active_status_resp.status_code == 200
    data = active_status_resp.json()
    assert data["status"] == "ACTIVE"
    assert data["frames_received"] > 0
    assert data["resolution"]["width"] == 1280
    assert data["resolution"]["height"] == 720

    # 5. Check all streams endpoint
    all_status_resp = await client.get("/api/v1/streams/status")
    assert all_status_resp.status_code == 200
    assert all_status_resp.json()["active_streams"] >= 1
    assert any(s["camera_id"] == camera_id for s in all_status_resp.json()["streams"])

    # 6. Fetch latest frame JPEG
    frame_resp = await client.get(f"/api/v1/streams/{camera_id}/frame")
    assert frame_resp.status_code == 200
    assert frame_resp.headers["content-type"] == "image/jpeg"
    assert len(frame_resp.content) > 0

    # 7. Restart stream
    restart_resp = await client.post(f"/api/v1/streams/{camera_id}/restart")
    assert restart_resp.status_code == 200
    assert restart_resp.json()["message"] == "Stream restarted successfully"

    # 8. Stop stream
    stop_resp = await client.post(f"/api/v1/streams/{camera_id}/stop")
    assert stop_resp.status_code == 200
    assert stop_resp.json()["status"] == "INACTIVE"
    assert stop_resp.json()["message"] == "Stream stopped successfully"

    # 9. Stop already stopped stream raises 404
    stop_again = await client.post(f"/api/v1/streams/{camera_id}/stop")
    assert stop_again.status_code == 404
    assert stop_again.json()["error"]["code"] == "STREAM_NOT_FOUND"


@pytest.mark.asyncio
async def test_start_deactivated_camera_fails(client: AsyncClient):
    """Verify starting stream on a deactivated camera is rejected with 400."""
    cam_data = {
        "name": "Deactivated Cam",
        "rtsp_url": "rtsp://mediamtx:8554/deactivated",
    }
    create_resp = await client.post("/api/v1/cameras", json=cam_data)
    camera_id = create_resp.json()["id"]

    # Deactivate camera
    deact_resp = await client.post(f"/api/v1/cameras/{camera_id}/deactivate")
    assert deact_resp.status_code == 200

    # Try starting stream
    start_resp = await client.post(f"/api/v1/streams/{camera_id}/start")
    assert start_resp.status_code == 400
    assert start_resp.json()["error"]["code"] == "CAMERA_DEACTIVATED"
