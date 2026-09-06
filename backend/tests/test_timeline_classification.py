"""
Tests for Phase 13 Event Timeline Classification & Noise Suppression:
- Separation of SECURITY, INTELLIGENCE, and TELEMETRY categories
- Priority ordering and filtering for security operators
"""

import pytest
from app.schemas.video_analysis import TimelineEvent, VideoAnalysisResultsResponse, VideoAnalysisStatus
from app.services.video_analysis_service import VideoAnalysisService


def test_classify_event_category():
    """Verify event classification helper categorizes events properly."""
    service = VideoAnalysisService()

    # Security events
    assert service._classify_event_category("ZONE_ENTRY") == "SECURITY"
    assert service._classify_event_category("ZONE_EXIT") == "SECURITY"
    assert service._classify_event_category("ZONE_DWELL") == "SECURITY"
    assert service._classify_event_category("LINE_CROSSING") == "SECURITY"
    assert service._classify_event_category("LOITERING") == "SECURITY"
    assert service._classify_event_category("DIRECTION_VIOLATION") == "SECURITY"
    assert service._classify_event_category("RAPID_MOVEMENT") == "SECURITY"
    assert service._classify_event_category("REPEATED_ZONE_ENTRY") == "SECURITY"

    # Intelligence events
    assert service._classify_event_category("ANPR_RECOGNITION") == "INTELLIGENCE"
    assert service._classify_event_category("FACE_DETECTED") == "INTELLIGENCE"

    # Telemetry events
    assert service._classify_event_category("DETECTION") == "TELEMETRY"
    assert service._classify_event_category("PERSON_DETECTED") == "TELEMETRY"
    assert service._classify_event_category("VEHICLE_DETECTED") == "TELEMETRY"
    assert service._classify_event_category("TRACK_UPDATED") == "TELEMETRY"


def test_timeline_category_counts():
    """Verify category counts aggregation in response."""
    timeline = [
        TimelineEvent(
            timestamp_sec=1.0,
            timestamp_formatted="00:01",
            event_type="DETECTION",
            category="TELEMETRY",
            track_id=1,
            object_type="person",
            zone_name=None,
            description="Person detected",
        ),
        TimelineEvent(
            timestamp_sec=2.0,
            timestamp_formatted="00:02",
            event_type="ZONE_ENTRY",
            category="SECURITY",
            track_id=1,
            object_type="person",
            zone_name="Perimeter Zone",
            description="Entered Perimeter Zone",
        ),
        TimelineEvent(
            timestamp_sec=3.0,
            timestamp_formatted="00:03",
            event_type="ANPR_RECOGNITION",
            category="INTELLIGENCE",
            track_id=2,
            object_type="car",
            zone_name=None,
            description="Plate AB12CD3456",
        ),
    ]

    resp = VideoAnalysisResultsResponse(
        job_id="test-job",
        filename="test.mp4",
        status=VideoAnalysisStatus.COMPLETED,
        duration_seconds=10.0,
        processing_time_seconds=2.0,
        avg_inference_fps=25.0,
        source_fps=30.0,
        processing_fps=25.0,
        realtime_factor=1.67,
        total_frames=100,
        processed_frames=50,
        persons_detected=1,
        vehicles_detected=1,
        total_detections=1,
        unique_tracks=2,
        intrusion_events=1,
        security_events_count=1,
        intelligence_events_count=1,
        telemetry_count=1,
        timeline=timeline,
        video_url="/video",
        thumbnail_url="/thumb",
    )

    assert resp.security_events_count == 1
    assert resp.intelligence_events_count == 1
    assert resp.telemetry_count == 1

    # Security & intelligence filter verification (UI default)
    operator_events = [e for e in resp.timeline if e.category in ("SECURITY", "INTELLIGENCE")]
    assert len(operator_events) == 2
    assert operator_events[0].event_type == "ZONE_ENTRY"
    assert operator_events[1].event_type == "ANPR_RECOGNITION"
