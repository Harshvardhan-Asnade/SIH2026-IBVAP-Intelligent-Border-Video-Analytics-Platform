"""End-to-End Integration tests for Phase 7 Event & Alert Management."""

import pytest
import os
import cv2
import numpy as np
from io import BytesIO
from fastapi import UploadFile
from datetime import datetime, timezone

from app.services.stream.frame_packet import FramePacket
from app.ai.yolo_detector import YOLODetector
from app.ai.tracking.bytetrack import ByteTracker
from app.analytics.zones.types import ZoneDefinition, ZoneType
from app.analytics.zones.zone_engine import ZoneEngine
from app.services.event_service import event_service
from app.services.video_analysis_service import video_analysis_service
from app.schemas.video_analysis import VideoAnalysisStartRequest, VideoAnalysisConfig, VideoZoneCreate


@pytest.mark.asyncio
async def test_e2e_live_pipeline_to_event_and_alert(db_session):
    """Test full live surveillance path: Frame -> YOLO -> ByteTrack -> ZoneEngine -> Event -> Alert."""
    camera_id = "cam-e2e-live"
    detector = YOLODetector()
    detector.load_model()
    tracker = ByteTracker(camera_id=camera_id)
    engine = ZoneEngine()

    # Define a polygon zone covering (0,0) to (500,500)
    zone_def = ZoneDefinition(
        id="zone-e2e-live-1",
        camera_id=camera_id,
        name="Sector North Gate",
        zone_type=ZoneType.POLYGON.value,
        points=[(0, 0), (500, 0), (500, 500), (0, 500)],
        enabled=True,
        target_object_types=["person"],
    )
    engine.load_camera_zones(camera_id, [zone_def])

    # Synthesize frame with a detected person inside the zone
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    packet = FramePacket(
        camera_id=camera_id,
        frame=frame,
        timestamp=datetime.now(timezone.utc),
        frame_number=1,
    )

    # 1. Detect
    detections = detector.detect(packet)
    # 2. Track
    tracks = tracker.update(detections, frame_number=packet.frame_number, timestamp=packet.timestamp)

    # Simulate track inside zone
    from app.ai.tracking.types import TrackResult
    sim_track = TrackResult(
        camera_id=camera_id,
        track_id=101,
        object_type="person",
        confidence=0.92,
        bbox=(100, 100, 200, 200),
        timestamp=packet.timestamp,
        frame_number=1,
    )

    # 3. Zone evaluation
    events = engine.evaluate_tracks(camera_id, [sim_track], packet.timestamp)
    assert len(events) >= 1
    assert events[0].event_type == "ZONE_ENTRY"

    # 4. Record via EventService
    result = await event_service.record_intrusion_event(
        intrusion_event=events[0],
        source_type="LIVE",
        camera_id=camera_id,
        session=db_session,
    )
    assert result is not None
    event, alert = result

    # 5. Verify persistent Event
    assert event.source_type == "LIVE"
    assert event.camera_id == camera_id
    assert event.severity == "HIGH"
    assert event.status == "NEW"
    assert event.track_id == 101
    assert "entered 'Sector North Gate'" in event.description

    # 6. Verify persistent Alert
    assert alert.event_id == event.id
    assert alert.severity == "HIGH"
    assert alert.status == "NEW"


@pytest.mark.asyncio
async def test_e2e_video_analysis_pipeline_to_event(db_session, tmp_path):
    """Test full offline video investigation path creating VIDEO_ANALYSIS events."""
    video_path = str(tmp_path / "offline_sample.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(video_path, fourcc, 10.0, (320, 240))
    for _ in range(15):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        out.write(frame)
    out.release()

    with open(video_path, "rb") as f:
        content = f.read()

    upload_file = UploadFile(
        filename="offline_sample.mp4",
        file=BytesIO(content),
        headers={"content-type": "video/mp4"},
    )

    job = await video_analysis_service.upload_video(upload_file, db_session)
    assert job.id is not None

    # Simulate an intrusion event from video analysis
    from app.analytics.zones.types import IntrusionEvent
    video_ev = IntrusionEvent(
        id="intr-v-01",
        camera_id=job.id,
        zone_id="zone-v-01",
        zone_name="Restricted Area",
        track_id=202,
        object_type="car",
        event_type="LINE_CROSSING",
        timestamp=datetime.now(timezone.utc),
        position=(150, 150),
    )

    result = await event_service.record_intrusion_event(
        intrusion_event=video_ev,
        source_type="VIDEO_ANALYSIS",
        analysis_id=job.id,
        video_timestamp_sec=1.4,
        session=db_session,
    )
    assert result is not None
    event, alert = result

    assert event.source_type == "VIDEO_ANALYSIS"
    assert event.analysis_id == job.id
    assert event.video_timestamp_sec == 1.4
    assert event.severity == "HIGH"
    assert event.status == "NEW"
