"""Unit and integration tests for the Two AI Profiles architecture:
Profile 1: LIVE_SURVEILLANCE (YOLO26S)
Profile 2: FORENSIC_HIGH_ACCURACY (YOLO26M)
"""

import os
import pytest
import numpy as np
from datetime import datetime, timezone
from pydantic import ValidationError
from httpx import AsyncClient

from app.config import settings
from app.ai.profiles import (
    AIProfile,
    AI_PROFILES_METADATA,
    SOURCE_DEFAULT_PROFILES,
    get_default_profile_for_source,
    validate_ai_profile,
    get_model_path_for_profile,
    get_profile_info,
)
from app.schemas.video_analysis import VideoAnalysisConfig, VideoAnalysisResultsResponse, VideoAnalysisStatus
from app.services.stream.frame_packet import FramePacket
from app.ai.types import DetectionResult
from app.ai.yolo_detector import YOLODetector
from app.ai.tracking.bytetrack import ByteTracker
from app.ai.tracking.types import TrackResult, TrackState
from app.analytics.zones.types import ZoneDefinition, ZoneType
from app.analytics.zones.zone_engine import ZoneEngine


def test_ai_profiles_enum_and_metadata():
    """Verify only two approved profiles exist in enum and metadata."""
    assert len(AIProfile) == 2
    assert AIProfile.LIVE_SURVEILLANCE == "LIVE_SURVEILLANCE"
    assert AIProfile.FORENSIC_HIGH_ACCURACY == "FORENSIC_HIGH_ACCURACY"

    assert len(AI_PROFILES_METADATA) == 2
    assert AIProfile.LIVE_SURVEILLANCE in AI_PROFILES_METADATA
    assert AIProfile.FORENSIC_HIGH_ACCURACY in AI_PROFILES_METADATA

    live_meta = AI_PROFILES_METADATA[AIProfile.LIVE_SURVEILLANCE]
    assert live_meta["model_name"] == "YOLO26S"
    assert live_meta["model_file"] == "yolo26s.pt"
    assert "Live Surveillance" in live_meta["display_name"]

    forensic_meta = AI_PROFILES_METADATA[AIProfile.FORENSIC_HIGH_ACCURACY]
    assert forensic_meta["model_name"] == "YOLO26M"
    assert forensic_meta["model_file"] == "yolo26m.pt"
    assert "Forensic" in forensic_meta["display_name"]


def test_source_default_profiles_mapping():
    """Verify video sources map cleanly to their intended defaults."""
    assert get_default_profile_for_source("cctv") == AIProfile.LIVE_SURVEILLANCE
    assert get_default_profile_for_source("rtsp") == AIProfile.LIVE_SURVEILLANCE
    assert get_default_profile_for_source("webcam") == AIProfile.LIVE_SURVEILLANCE
    assert get_default_profile_for_source("uploaded_video") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert get_default_profile_for_source("recorded_video") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert get_default_profile_for_source("unknown_source") == AIProfile.LIVE_SURVEILLANCE


def test_validate_ai_profile_valid_inputs():
    """Verify valid profile strings and aliases normalize correctly."""
    assert validate_ai_profile("LIVE_SURVEILLANCE") == AIProfile.LIVE_SURVEILLANCE
    assert validate_ai_profile("live_surveillance") == AIProfile.LIVE_SURVEILLANCE
    assert validate_ai_profile("S") == AIProfile.LIVE_SURVEILLANCE
    assert validate_ai_profile("s") == AIProfile.LIVE_SURVEILLANCE
    assert validate_ai_profile("YOLO26S") == AIProfile.LIVE_SURVEILLANCE

    assert validate_ai_profile("FORENSIC_HIGH_ACCURACY") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert validate_ai_profile("forensic_high_accuracy") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert validate_ai_profile("M") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert validate_ai_profile("m") == AIProfile.FORENSIC_HIGH_ACCURACY
    assert validate_ai_profile("YOLO26M") == AIProfile.FORENSIC_HIGH_ACCURACY

    # None falls back to default
    assert validate_ai_profile(None) == AIProfile.LIVE_SURVEILLANCE
    assert validate_ai_profile(None, default=AIProfile.FORENSIC_HIGH_ACCURACY) == AIProfile.FORENSIC_HIGH_ACCURACY


def test_validate_ai_profile_rejection():
    """Verify unauthorized models (N, L, X, unknown) are strictly rejected."""
    for invalid in ["N", "L", "X", "YOLO26N", "YOLO26L", "YOLO26X", "RANDOM", "UNKNOWN_PROFILE", "CUSTOM_MODEL"]:
        with pytest.raises(ValueError) as exc_info:
            validate_ai_profile(invalid)
        assert "Invalid AI profile" in str(exc_info.value)
        assert "Must be one of ['LIVE_SURVEILLANCE', 'FORENSIC_HIGH_ACCURACY']" in str(exc_info.value)


def test_get_model_path_for_profile():
    """Verify weights path resolution for both profiles."""
    live_path = get_model_path_for_profile(AIProfile.LIVE_SURVEILLANCE)
    forensic_path = get_model_path_for_profile(AIProfile.FORENSIC_HIGH_ACCURACY)

    assert live_path.endswith("yolo26s.pt")
    assert forensic_path.endswith("yolo26m.pt")
    assert os.path.exists(live_path), f"File missing: {live_path}"
    assert os.path.exists(forensic_path), f"File missing: {forensic_path}"


@pytest.mark.asyncio
async def test_api_get_profiles_endpoint(client: AsyncClient):
    """Verify GET /api/v1/ai/profiles returns exactly the two approved profiles."""
    response = await client.get("/api/v1/ai/profiles")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["profiles"]) == 2

    profiles = {p["profile"]: p for p in data["profiles"]}
    assert "LIVE_SURVEILLANCE" in profiles
    assert "FORENSIC_HIGH_ACCURACY" in profiles

    assert profiles["LIVE_SURVEILLANCE"]["model_name"] == "YOLO26S"
    assert profiles["FORENSIC_HIGH_ACCURACY"]["model_name"] == "YOLO26M"


@pytest.mark.asyncio
async def test_api_get_ai_status(client: AsyncClient):
    """Verify GET /api/v1/ai/status reports Live Surveillance YOLO26S profile."""
    response = await client.get("/api/v1/ai/status")
    assert response.status_code == 200
    data = response.json()
    assert data["active_profile"] == "LIVE_SURVEILLANCE"
    assert data["model_name"] == "YOLO26S"
    assert data["profile_display_name"] == "Live Surveillance"


def test_video_analysis_config_profile_validation():
    """Test VideoAnalysisConfig rejects invalid profiles and accepts valid ones."""
    # Default is FORENSIC_HIGH_ACCURACY
    cfg_default = VideoAnalysisConfig()
    assert cfg_default.ai_profile == "FORENSIC_HIGH_ACCURACY"

    # Explicit valid profiles
    cfg_live = VideoAnalysisConfig(ai_profile="LIVE_SURVEILLANCE")
    assert cfg_live.ai_profile == "LIVE_SURVEILLANCE"

    cfg_forensic = VideoAnalysisConfig(ai_profile="FORENSIC_HIGH_ACCURACY")
    assert cfg_forensic.ai_profile == "FORENSIC_HIGH_ACCURACY"

    # Invalid profiles raise ValidationError
    for invalid in ["N", "L", "X", "nano", "large"]:
        with pytest.raises(ValidationError):
            VideoAnalysisConfig(ai_profile=invalid)


def test_downstream_pipeline_compatibility_both_models():
    """Verify unified downstream processing (DetectionResult -> ByteTrack -> ZoneEngine)
    works identically for both YOLO26S and YOLO26M models."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    packet = FramePacket(
        camera_id="cam_test",
        frame_number=1,
        timestamp=datetime.now(timezone.utc),
        frame=frame,
    )

    # 1. Test YOLO26S (Live Surveillance)
    path_s = get_model_path_for_profile(AIProfile.LIVE_SURVEILLANCE)
    detector_s = YOLODetector(model_path=path_s, confidence_threshold=0.25)
    detector_s.load_model()
    results_s = detector_s.detect(packet)
    assert isinstance(results_s, list)
    # Feed into ByteTracker
    tracker_s = ByteTracker(camera_id="cam_test")
    tracked_s = tracker_s.update(detections=results_s, frame_number=1, timestamp=datetime.now(timezone.utc))
    assert isinstance(tracked_s, list)

    # 2. Test YOLO26M (Forensic / High Accuracy)
    path_m = get_model_path_for_profile(AIProfile.FORENSIC_HIGH_ACCURACY)
    detector_m = YOLODetector(model_path=path_m, confidence_threshold=0.25)
    detector_m.load_model()
    results_m = detector_m.detect(packet)
    assert isinstance(results_m, list)
    # Feed into ByteTracker
    tracker_m = ByteTracker(camera_id="cam_test")
    tracked_m = tracker_m.update(detections=results_m, frame_number=1, timestamp=datetime.now(timezone.utc))
    assert isinstance(tracked_m, list)

    # 3. ZoneEngine compatibility test with synthetic TrackResult
    zone_engine = ZoneEngine()
    zone = ZoneDefinition(
        id="test_zone",
        camera_id="cam_test",
        name="Test Zone",
        zone_type=ZoneType.POLYGON.value,
        points=[(0, 0), (640, 0), (640, 480), (0, 480)],
        target_object_types=["person", "car"]
    )
    zone_engine.load_camera_zones("cam_test", [zone])

    synthetic_track = TrackResult(
        camera_id="cam_test",
        track_id=1,
        object_type="person",
        confidence=0.88,
        bbox=(100, 100, 200, 200),
        timestamp=datetime.now(timezone.utc),
        frame_number=1,
        state=TrackState.ACTIVE.value,
        trajectory=[(150, 150)],
    )

    events = zone_engine.evaluate_tracks(
        camera_id="cam_test",
        tracks=[synthetic_track],
        timestamp=datetime.now(timezone.utc),
    )
    assert isinstance(events, list)
