"""End-to-End Real Video Investigation Test.

Executes complete batch investigation on real sample video from data/videos/
using real YOLO26 model inference and real ByteTracker to produce annotated output.
"""

import os
import cv2
import pytest
import pytest_asyncio
from io import BytesIO
from fastapi import UploadFile

from app.database import Base, AsyncSessionLocal, engine
from app.services.video_analysis_service import video_analysis_service
from app.schemas.video_analysis import VideoAnalysisStartRequest, VideoAnalysisConfig, VideoZoneCreate


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.mark.asyncio
async def test_e2e_real_video_file_investigation():
    """Verify real video upload, batch YOLO26 detection, ByteTrack tracking, and zone evaluation."""
    video_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/videos"))
    if not os.path.exists(video_dir):
        pytest.skip("Video directory not found")

    video_files = [f for f in os.listdir(video_dir) if f.endswith(".mp4")]
    if not video_files:
        pytest.skip("No .mp4 video files in data/videos")

    # Select sample video and extract first 30 frames for high-speed deterministic test run
    sample_filename = min(video_files, key=lambda f: os.path.getsize(os.path.join(video_dir, f)))
    sample_file = os.path.join(video_dir, sample_filename)

    cap = cv2.VideoCapture(sample_file)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 25.0

    test_clip_path = "/tmp/test_clip_e2e.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(test_clip_path, fourcc, fps, (w, h))

    frames_written = 0
    while frames_written < 30:
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        writer.write(frame)
        frames_written += 1

    cap.release()
    writer.release()

    with open(test_clip_path, "rb") as f:
        video_bytes = f.read()

    upload = UploadFile(
        filename="real_sample_clip.mp4",
        file=BytesIO(video_bytes),
        headers={"content-type": "video/mp4"},
    )

    async with AsyncSessionLocal() as session:
        job = await video_analysis_service.upload_video(upload, session)
        analysis_id = job.id

        assert job.width is not None and job.width > 0
        assert job.height is not None and job.height > 0
        assert job.frame_count is not None and job.frame_count > 0

        # Define zone matching video dimensions
        zone = VideoZoneCreate(
            name="Sector Central",
            zone_type="POLYGON",
            points=[
                (0.1 * job.width, 0.1 * job.height),
                (0.9 * job.width, 0.1 * job.height),
                (0.9 * job.width, 0.9 * job.height),
                (0.1 * job.width, 0.9 * job.height),
            ],
            enabled=True,
            target_object_types=["person", "car", "vehicle"],
            dwell_threshold_seconds=2.0,
        )

        start_req = VideoAnalysisStartRequest(
            configuration=VideoAnalysisConfig(
                detect_person=True,
                detect_vehicle=True,
                enable_tracking=True,
                enable_zones=True,
                confidence_threshold=0.30,
            ),
            zones=[zone],
        )

        await video_analysis_service.start_analysis(analysis_id, start_req, session)

        # Wait for background worker to complete
        import asyncio
        for _ in range(300):
            await asyncio.sleep(0.1)
            session.expire_all()
            completed_job = await video_analysis_service.get_job(analysis_id, session)
            if completed_job and completed_job.status in ("COMPLETED", "FAILED"):
                break

        assert completed_job.status == "COMPLETED"
        assert completed_job.progress_percent == 100.0
        assert completed_job.processed_frames > 0
        assert completed_job.output_path is not None
        assert os.path.exists(completed_job.output_path)

        # Cleanup
        await video_analysis_service.delete_job(analysis_id, session)
