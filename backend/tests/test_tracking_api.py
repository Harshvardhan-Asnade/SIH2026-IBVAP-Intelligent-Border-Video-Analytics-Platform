import pytest
import time
from unittest.mock import patch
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
def setup_ai_tracking_engine():
    """Configure ai_service with deterministic DummyDetector for tracking API testing."""
    original_detector = ai_service.detector
    ai_service.detector = DummyDetector()
    ai_service.initialize()
    yield
    ai_service.shutdown()
    stream_manager.shutdown()
    ai_service.detector = original_detector


@pytest.mark.asyncio
async def test_tracking_global_status_endpoint(client: AsyncClient):
    """Verify GET /api/v1/tracking/status returns aggregate tracking status."""
    resp = await client.get("/api/v1/tracking/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["tracker_type"] == "bytetrack"
    assert "active_tracks_total" in data
    assert "cameras" in data


@pytest.mark.asyncio
@patch("cv2.VideoCapture")
async def test_tracking_lifecycle_api_integration(mock_cv, client: AsyncClient):
    """Verify end-to-end integration: Create Camera -> Start Stream -> Start AI -> Tracking Output."""
    mock_cv.return_value = DummyVideoCapture()

    # 1. Create a camera
    cam_data = {
        "name": "BOP 04 Tracking Camera",
        "rtsp_url": "rtsp://mediamtx:8554/bop04",
    }
    create_resp = await client.post("/api/v1/cameras", json=cam_data)
    assert create_resp.status_code == 201
    camera_id = create_resp.json()["id"]

    # 2. Check initial tracking status for camera (0 active tracks)
    init_status_resp = await client.get(f"/api/v1/tracking/status/{camera_id}")
    assert init_status_resp.status_code == 200
    assert init_status_resp.json()["active_tracks"] == 0

    # 3. Start Stream
    await client.post(f"/api/v1/streams/{camera_id}/start")

    # 4. Start AI (which automatically runs ByteTracker per camera)
    ai_start_resp = await client.post(f"/api/v1/ai/{camera_id}/start")
    assert ai_start_resp.status_code == 200

    # Allow worker thread to process multiple frames and establish persistent track
    time.sleep(0.25)

    # 5. Check tracking status after frames processed
    tr_status_resp = await client.get(f"/api/v1/tracking/status/{camera_id}")
    assert tr_status_resp.status_code == 200
    tr_data = tr_status_resp.json()
    assert tr_data["camera_id"] == camera_id
    assert tr_data["active_tracks"] >= 1
    assert tr_data["total_tracks_created"] >= 1

    # 6. Query recent tracks
    recent_resp = await client.get("/api/v1/tracking/recent")
    assert recent_resp.status_code == 200
    rec_data = recent_resp.json()
    assert rec_data["total"] > 0

    first_track = rec_data["items"][0]
    assert first_track["camera_id"] == camera_id
    assert first_track["track_id"] >= 1
    assert first_track["object_type"] == "person"
    assert len(first_track["bbox"]) == 4
    assert len(first_track["trajectory"]) >= 1
    assert first_track["state"] == "ACTIVE"

    # Filtered query
    filtered_resp = await client.get(f"/api/v1/tracking/recent?camera_id={camera_id}&object_type=person&limit=5")
    assert filtered_resp.status_code == 200
    assert len(filtered_resp.json()["items"]) <= 5

    # 7. Stop AI
    await client.post(f"/api/v1/ai/{camera_id}/stop")


@pytest.mark.asyncio
async def test_tracking_nonexistent_camera_404(client: AsyncClient):
    """Verify 404 returned when querying tracking status for nonexistent camera."""
    non_existent = "00000000-0000-0000-0000-000000000000"
    resp = await client.get(f"/api/v1/tracking/status/{non_existent}")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CAMERA_NOT_FOUND"
