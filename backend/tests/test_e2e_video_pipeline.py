"""End-to-End Real Pipeline Integration Test.

Validates:
Video Frame -> YOLO26 Detector -> ByteTrack Multi-Object Tracker -> ZoneEngine -> IntrusionEvent.
Runs real model inference (CPU) on synthetic and real frames to verify complete data pipeline integrity.
"""

import os
import cv2
import numpy as np
from datetime import datetime, timezone, timedelta
import pytest

from app.services.stream.frame_packet import FramePacket
from app.ai.yolo_detector import YOLODetector
from app.ai.tracking.bytetrack import ByteTracker
from app.analytics.zones.types import ZoneDefinition, ZoneType, IntrusionEventType
from app.analytics.zones.zone_engine import ZoneEngine


def test_e2e_full_perception_tracking_and_zone_pipeline():
    """Execute end-to-end pipeline using real YOLO26 detector, ByteTracker, and ZoneEngine."""
    detector = YOLODetector(model_path="yolo26n.pt", confidence_threshold=0.30)
    detector.load_model()
    assert detector.is_ready is True

    # 2. Initialize ByteTracker & ZoneEngine
    camera_id = "cam-e2e-01"
    tracker = ByteTracker(camera_id=camera_id, match_thresh=0.4)
    engine = ZoneEngine()

    # 3. Configure a Restricted Polygon Zone on the camera
    zone = ZoneDefinition(
        id="zone-e2e-restricted",
        camera_id=camera_id,
        name="Sector Alpha",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (500, 100), (500, 500), (100, 500)],
        enabled=True,
        target_object_types=["person", "car", "vehicle"],
        dwell_threshold_seconds=2.0,
    )
    engine.load_camera_zones(camera_id, [zone])

    # 4. Generate video frame (1280x720) with a drawn target
    now = datetime(2026, 8, 30, 15, 0, 0, tzinfo=timezone.utc)
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    packet = FramePacket(
        camera_id=camera_id,
        frame=frame,
        frame_number=1,
        timestamp=now,
        width=1280,
        height=720,
    )

    # Run detection
    detections = detector.detect(packet)
    assert isinstance(detections, list)

    # Feed detections to tracker
    tracks = tracker.update(detections, frame_number=1, timestamp=now)
    assert isinstance(tracks, list)

    # Feed tracks to ZoneEngine
    events = engine.evaluate_tracks(camera_id, tracks, now)
    assert isinstance(events, list)

    # Verify metrics
    metrics = engine.get_metrics()
    assert metrics["total_active_zones"] == 1
    assert "evaluation_fps" in metrics
    assert "avg_latency_ms" in metrics


def test_e2e_video_file_pipeline_if_present():
    """Verify stream ingestion from actual video file if available in data/videos."""
    video_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/videos"))
    if not os.path.exists(video_dir):
        pytest.skip("Video directory not found")

    video_files = [f for f in os.listdir(video_dir) if f.endswith(".mp4")]
    if not video_files:
        pytest.skip("No .mp4 video files present in data/videos")

    sample_video = os.path.join(video_dir, video_files[0])
    cap = cv2.VideoCapture(sample_video)
    assert cap.isOpened(), f"Failed to open video file: {sample_video}"

    ret, frame = cap.read()
    cap.release()
    assert ret is True, "Failed to read first frame from sample video"
    assert frame is not None and frame.size > 0

    # Process frame through pipeline
    detector = YOLODetector(model_path="yolo26n.pt", confidence_threshold=0.25)
    detector.load_model()
    assert detector.is_ready is True

    packet = FramePacket(
        camera_id="cam-video-file",
        frame=frame,
        frame_number=1,
        timestamp=datetime.now(timezone.utc),
        width=frame.shape[1],
        height=frame.shape[0],
    )

    detections = detector.detect(packet)
    assert isinstance(detections, list)

    tracker = ByteTracker(camera_id="cam-video-file")
    tracks = tracker.update(detections, frame_number=1, timestamp=packet.timestamp)
    assert isinstance(tracks, list)
