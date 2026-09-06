import pytest
import time
import asyncio
import numpy as np
from unittest.mock import patch, MagicMock
from httpx import AsyncClient

from app.services.stream import stream_manager
from app.ai.service import ai_service
try:
    from tests.test_ai_worker import DummyDetector
    from tests.test_stream_manager import DummyVideoCapture
except ImportError:
    from test_ai_worker import DummyDetector
    from test_stream_manager import DummyVideoCapture



@pytest.fixture(autouse=True)
def setup_ai_engine():
    """Configure ai_service with deterministic DummyDetector for API testing."""
    original_detector = ai_service.detector
    ai_service.detector = DummyDetector()
    ai_service.initialize()
    yield
    ai_service.shutdown()
    stream_manager.shutdown()
    ai_service.detector = original_detector


@pytest.mark.asyncio
async def test_ai_status_endpoints(client: AsyncClient):
    """Verify GET /api/v1/ai/status returns global AI engine state."""
    resp = await client.get("/api/v1/ai/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "READY"
    assert "model_name" in data
    assert "device" in data
    assert data["active_workers"] == 0


@pytest.mark.asyncio
@patch("cv2.VideoCapture")
async def test_camera_ai_lifecycle_api(mock_cv, client: AsyncClient):
    """Verify full AI lifecycle: start stream -> start AI -> feed frames -> recent detections -> stop AI."""
    mock_cv.return_value = DummyVideoCapture()

    # 1. Create a camera
    cam_data = {
        "name": "BOP 01 AI Cam",
        "rtsp_url": "rtsp://mediamtx:8554/bop01",
    }
    create_resp = await client.post("/api/v1/cameras", json=cam_data)
    assert create_resp.status_code == 201
    camera_id = create_resp.json()["id"]

    # 2. Check initial AI status for camera (INACTIVE)
    status_resp = await client.get(f"/api/v1/ai/status/{camera_id}")
    assert status_resp.status_code == 200
    assert status_resp.json()["ai_status"] == "INACTIVE"

    # 3. Start stream
    await client.post(f"/api/v1/streams/{camera_id}/start")

    # 4. Start AI for camera
    ai_start_resp = await client.post(f"/api/v1/ai/{camera_id}/start")
    assert ai_start_resp.status_code == 200
    assert ai_start_resp.json()["status"] == "ACTIVE"

    # Allow stream & AI worker to process some frames
    for _ in range(30):
        rec_resp = await client.get("/api/v1/detections/recent")
        if rec_resp.status_code == 200 and rec_resp.json().get("total", 0) > 0:
            break
        await asyncio.sleep(0.05)

    # 5. Check active camera AI status
    ai_status_resp = await client.get(f"/api/v1/ai/status/{camera_id}")
    assert ai_status_resp.status_code == 200
    ai_data = ai_status_resp.json()
    assert ai_data["ai_status"] == "ACTIVE"
    assert ai_data["frames_inferred"] > 0
    assert ai_data["detections_count"] > 0

    # 6. Query recent detections
    rec_resp = await client.get("/api/v1/detections/recent")
    assert rec_resp.status_code == 200
    rec_data = rec_resp.json()
    assert rec_data["total"] > 0
    assert any(d["camera_id"] == camera_id for d in rec_data["items"])
    assert rec_data["items"][0]["object_type"] == "person"
    assert "bbox" in rec_data["items"][0]
    assert "confidence" in rec_data["items"][0]

    # Filtered query
    filtered_resp = await client.get(f"/api/v1/detections/recent?camera_id={camera_id}&object_type=person&limit=5")
    assert filtered_resp.status_code == 200
    assert len(filtered_resp.json()["items"]) <= 5

    # 7. Fetch frame preview with AI overlay
    frame_resp = await client.get(f"/api/v1/streams/{camera_id}/frame?overlay=true")
    assert frame_resp.status_code == 200
    assert frame_resp.headers["content-type"] == "image/jpeg"
    assert len(frame_resp.content) > 0

    # 8. Stop AI for camera
    ai_stop_resp = await client.post(f"/api/v1/ai/{camera_id}/stop")
    assert ai_stop_resp.status_code == 200
    assert ai_stop_resp.json()["status"] == "STOPPED"

    # 9. Stop AI on already stopped camera returns 404
    ai_stop_again = await client.post(f"/api/v1/ai/{camera_id}/stop")
    assert ai_stop_again.status_code == 404
    assert ai_stop_again.json()["error"]["code"] == "AI_NOT_RUNNING"


@pytest.mark.asyncio
async def test_ai_start_nonexistent_camera(client: AsyncClient):
    """Verify 404 returned when starting AI on nonexistent camera."""
    non_existent = "00000000-0000-0000-0000-000000000000"
    resp = await client.post(f"/api/v1/ai/{non_existent}/start")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"
