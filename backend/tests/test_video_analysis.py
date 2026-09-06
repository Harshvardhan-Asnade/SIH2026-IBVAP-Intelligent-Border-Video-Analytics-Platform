"""Unit tests for Video Investigation & Analysis Service, validation, and batch processing."""

import os
import cv2
import pytest
import numpy as np
import pytest_asyncio
from io import BytesIO
from fastapi import UploadFile

from app.database import Base, AsyncSessionLocal, engine
from app.services.video_analysis_service import video_analysis_service
from app.schemas.video_analysis import VideoAnalysisStartRequest, VideoAnalysisConfig, VideoZoneCreate


def _create_synthetic_test_video(filepath: str, duration_sec: int = 2, fps: int = 15, width: int = 640, height: int = 360) -> str:
    """Helper to generate a clean synthetic MP4 test video with moving rectangle."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(filepath, fourcc, float(fps), (width, height))

    total_frames = duration_sec * fps
    for i in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        # Draw moving box simulating movement across frame
        x_pos = int(50 + (width - 150) * (i / total_frames))
        cv2.rectangle(frame, (x_pos, 100), (x_pos + 60, 250), (255, 255, 255), -1)
        writer.write(frame)

    writer.release()
    return filepath


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.mark.asyncio
async def test_upload_video_validation_invalid_extension():
    """Verify upload rejects invalid file extensions."""
    fake_file = UploadFile(
        filename="unsupported.exe",
        file=BytesIO(b"dummy data"),
        headers={"content-type": "application/octet-stream"},
    )
    async with AsyncSessionLocal() as session:
        with pytest.raises(ValueError, match="Unsupported video format"):
            await video_analysis_service.upload_video(fake_file, session)


@pytest.mark.asyncio
async def test_upload_video_validation_corrupted_file():
    """Verify upload rejects non-video corrupted contents."""
    fake_file = UploadFile(
        filename="corrupt.mp4",
        file=BytesIO(b"this is not a valid video stream"),
        headers={"content-type": "video/mp4"},
    )
    async with AsyncSessionLocal() as session:
        with pytest.raises(ValueError, match="not a valid video stream"):
            await video_analysis_service.upload_video(fake_file, session)


@pytest.mark.asyncio
async def test_upload_video_success_and_metadata_extraction(tmp_path):
    """Verify successful upload, metadata extraction (width, height, fps, duration), and thumbnail creation."""
    test_video_path = str(tmp_path / "sample.mp4")
    _create_synthetic_test_video(test_video_path, duration_sec=2, fps=15, width=640, height=360)

    with open(test_video_path, "rb") as f:
        content = f.read()

    upload = UploadFile(
        filename="my_surveillance_clip.mp4",
        file=BytesIO(content),
        headers={"content-type": "video/mp4"},
    )

    async with AsyncSessionLocal() as session:
        job = await video_analysis_service.upload_video(upload, session)
        assert job.id.startswith("analysis-")
        assert job.filename == "my_surveillance_clip.mp4"
        assert job.status == "QUEUED"
        assert job.width == 640
        assert job.height == 360
        assert job.source_fps == 15.0
        assert job.frame_count == 30
        assert job.duration_seconds == 2.0
        assert job.thumbnail_path is not None
        assert os.path.exists(job.thumbnail_path)

        # Cleanup
        await video_analysis_service.delete_job(job.id, session)


@pytest.mark.asyncio
async def test_batch_video_analysis_pipeline_execution(tmp_path):
    """Verify full batch analysis execution with polygon zone and timeline generation."""
    test_video_path = str(tmp_path / "batch_test.mp4")
    _create_synthetic_test_video(test_video_path, duration_sec=2, fps=15, width=640, height=360)

    with open(test_video_path, "rb") as f:
        content = f.read()

    upload = UploadFile(
        filename="batch_test.mp4",
        file=BytesIO(content),
        headers={"content-type": "video/mp4"},
    )

    async with AsyncSessionLocal() as session:
        job = await video_analysis_service.upload_video(upload, session)
        analysis_id = job.id

        # Configure video-specific virtual zone
        zone_req = VideoZoneCreate(
            name="Restricted Zone",
            zone_type="POLYGON",
            points=[(100, 50), (400, 50), (400, 300), (100, 300)],
            enabled=True,
            target_object_types=["person", "car", "vehicle"],
            dwell_threshold_seconds=1.0,
        )

        start_req = VideoAnalysisStartRequest(
            configuration=VideoAnalysisConfig(
                detect_person=True,
                detect_vehicle=True,
                enable_tracking=True,
                enable_zones=True,
                confidence_threshold=0.20,
            ),
            zones=[zone_req],
        )

        started_job = await video_analysis_service.start_analysis(analysis_id, start_req, session)
        assert started_job.status in ("QUEUED", "PROCESSING")

        # Wait for background worker to complete
        import asyncio
        for _ in range(150):
            await asyncio.sleep(0.1)
            session.expire_all()
            completed_job = await video_analysis_service.get_job(analysis_id, session)
            if completed_job and completed_job.status in ("COMPLETED", "FAILED"):
                break

        assert completed_job.status == "COMPLETED"
        assert completed_job.progress_percent == 100.0
        assert completed_job.processed_frames == 30
        assert completed_job.output_path is not None
        assert os.path.exists(completed_job.output_path)

        # Results summary check
        results = completed_job.results_summary
        assert results is not None
        assert "timeline" in results
        assert "processing_time_seconds" in results
        assert "avg_inference_fps" in results
        assert isinstance(results["timeline"], list)

        # Cleanup
        await video_analysis_service.delete_job(analysis_id, session)
