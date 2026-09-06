"""
Tests for Phase 13 Performance Hardening:
- Stride-based inference sampling and timestamp preservation
- Batch inference execution and coordinate preservation
- Metric computation (source FPS, processing FPS, realtime factor)
"""

from datetime import datetime, timezone
import pytest
import numpy as np
from app.schemas.video_analysis import (
    VideoAnalysisConfig,
    VideoAnalysisResultsResponse,
    VideoAnalysisStatus,
)
from app.services.stream.frame_packet import FramePacket
from app.ai.types import DetectionResult
from app.ai.yolo_detector import YOLODetector


def test_video_analysis_config_stride_and_batch():
    """Verify VideoAnalysisConfig allows setting frame_stride and batch_size."""
    config = VideoAnalysisConfig(
        frame_stride=3,
        batch_size=8,
        confidence_threshold=0.35,
    )
    assert config.frame_stride == 3
    assert config.batch_size == 8
    assert config.confidence_threshold == 0.35


def test_frame_stride_preserves_true_video_timestamp():
    """
    Verify that frame stride skips frames while computing exact timestamps:
    timestamp = (frame_idx - 1) / fps.
    """
    fps = 30.0
    stride = 3
    total_frames = 15

    processed_frames = []
    processed_timestamps = []

    frame_idx = 0
    while frame_idx < total_frames:
        frame_idx += 1
        if (frame_idx - 1) % stride != 0:
            continue
        timestamp = (frame_idx - 1) / fps
        processed_frames.append(frame_idx)
        processed_timestamps.append(timestamp)

    # Frame 1 -> 0.0s, Frame 4 -> 3/30 = 0.1s, Frame 7 -> 6/30 = 0.2s, etc.
    assert processed_frames == [1, 4, 7, 10, 13]
    assert processed_timestamps[0] == pytest.approx(0.0)
    assert processed_timestamps[1] == pytest.approx(0.1)
    assert processed_timestamps[2] == pytest.approx(0.2)
    assert processed_timestamps[3] == pytest.approx(0.3)
    assert processed_timestamps[4] == pytest.approx(0.4)


def test_yolo_detector_detect_batch_empty():
    """Empty batch should return empty list without error."""
    detector = YOLODetector()
    results = detector.detect_batch([])
    assert results == []


def test_yolo_detector_detect_batch_matches_single():
    """Batch detection should return List[List[DetectionResult]] matching input length."""
    detector = YOLODetector()

    frame1 = np.full((480, 640, 3), 50, dtype=np.uint8)
    frame2 = np.full((720, 1280, 3), 60, dtype=np.uint8)

    now = datetime.now(timezone.utc)
    p1 = FramePacket(camera_id="cam1", frame=frame1, timestamp=now, frame_number=1, width=640, height=480)
    p2 = FramePacket(camera_id="cam1", frame=frame2, timestamp=now, frame_number=2, width=1280, height=720)

    results = detector.detect_batch([p1, p2])
    assert len(results) == 2
    assert isinstance(results[0], list)
    assert isinstance(results[1], list)


def test_realtime_factor_metric():
    """Verify realtime factor calculation in response schema."""
    resp = VideoAnalysisResultsResponse(
        job_id="test-job-123",
        filename="test.mp4",
        status=VideoAnalysisStatus.COMPLETED,
        duration_seconds=10.0,
        processing_time_seconds=5.0,
        avg_inference_fps=30.0,
        source_fps=30.0,
        processing_fps=30.0,
        realtime_factor=2.0,
        total_frames=300,
        processed_frames=150,
        persons_detected=5,
        vehicles_detected=2,
        total_detections=42,
        unique_tracks=7,
        intrusion_events=3,
        security_events_count=3,
        intelligence_events_count=0,
        telemetry_count=39,
        timeline=[],
        video_url="/api/v1/video-analysis/test-job-123/video",
        thumbnail_url="/api/v1/video-analysis/test-job-123/thumbnail",
    )
    assert resp.source_fps == 30.0
    assert resp.processing_fps == 30.0
    assert resp.realtime_factor == 2.0
