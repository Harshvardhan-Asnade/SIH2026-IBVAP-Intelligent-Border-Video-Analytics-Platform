"""Integration tests for Video Investigation & Analysis REST API endpoints."""

import os
import cv2
import pytest
import numpy as np
import pytest_asyncio
from httpx import AsyncClient
from httpx._transports.asgi import ASGITransport

from app.main import app
from app.database import Base, engine


def _create_temp_video(filepath: str) -> str:
    """Helper to generate a fast 15-frame MP4 video."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(filepath, fourcc, 15.0, (320, 240))
    for _ in range(15):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return filepath


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.mark.asyncio
async def test_video_analysis_api_upload_and_lifecycle(tmp_path):
    """Test POST /api/v1/video-analysis/upload and subsequent query endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Test invalid upload extension
        res = await client.post(
            "/api/v1/video-analysis/upload",
            files={"file": ("malicious.sh", b"echo 1", "text/plain")},
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "INVALID_VIDEO_FILE"

        # 2. Test valid video upload
        test_video = str(tmp_path / "valid.mp4")
        _create_temp_video(test_video)

        with open(test_video, "rb") as f:
            res = await client.post(
                "/api/v1/video-analysis/upload",
                files={"file": ("valid.mp4", f, "video/mp4")},
            )

        assert res.status_code == 201
        data = res.json()
        job_id = data["id"]
        assert job_id.startswith("analysis-")
        assert data["filename"] == "valid.mp4"
        assert data["status"] == "QUEUED"
        assert data["width"] == 320
        assert data["height"] == 240
        assert data["frame_count"] == 15

        # 3. Test GET /api/v1/video-analysis/{job_id}
        res = await client.get(f"/api/v1/video-analysis/{job_id}")
        assert res.status_code == 200
        assert res.json()["id"] == job_id

        # 4. Test GET /api/v1/video-analysis/{job_id}/progress
        res = await client.get(f"/api/v1/video-analysis/{job_id}/progress")
        assert res.status_code == 200
        assert res.json()["status"] == "QUEUED"
        assert res.json()["frames_total"] == 15

        # 5. Test GET /api/v1/video-analysis/{job_id}/thumbnail
        res = await client.get(f"/api/v1/video-analysis/{job_id}/thumbnail")
        assert res.status_code == 200
        assert res.headers["content-type"] == "image/jpeg"

        # 6. Test GET /api/v1/video-analysis (List jobs)
        res = await client.get("/api/v1/video-analysis")
        assert res.status_code == 200
        list_data = res.json()
        assert list_data["total"] >= 1
        assert any(item["id"] == job_id for item in list_data["items"])

        # 7. Test DELETE /api/v1/video-analysis/{job_id}
        res = await client.delete(f"/api/v1/video-analysis/{job_id}")
        assert res.status_code == 204

        # Verify 404 after deletion
        res = await client.get(f"/api/v1/video-analysis/{job_id}")
        assert res.status_code == 404
