"""Unit tests for Event and Alert models, service logic, severity, and lifecycles (Phase 7)."""

import pytest
import asyncio
from datetime import datetime, timezone

from app.analytics.zones.types import IntrusionEvent
from app.services.event_service import (
    EventService,
    EventNotFoundError,
    AlertNotFoundError,
    InvalidStatusTransitionError,
)
from app.models.event import Event, Alert


@pytest.mark.asyncio
async def test_event_service_severity_mapping():
    """Test deterministic severity derivation for all event types."""
    svc = EventService(deduplication_window_seconds=1.0)

    assert svc.get_severity("ZONE_ENTRY") == "HIGH"
    assert svc.get_severity("ZONE_DWELL") == "HIGH"
    assert svc.get_severity("LINE_CROSSING") == "HIGH"
    assert svc.get_severity("ZONE_EXIT") == "LOW"
    assert svc.get_severity("UNKNOWN_TYPE") == "MEDIUM"


@pytest.mark.asyncio
async def test_create_and_persist_live_intrusion_event(db_session):
    """Test creating a live operational event and matching alert."""
    svc = EventService(deduplication_window_seconds=0.1)

    intrusion = IntrusionEvent(
        id="intr-001",
        camera_id="cam-test-01",
        zone_id="zone-001",
        zone_name="Restricted North Gate",
        track_id=42,
        object_type="person",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(320, 240),
        dwell_duration_seconds=0.0,
    )

    result = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-test-01",
        session=db_session,
    )

    assert result is not None
    event, alert = result

    assert event.id.startswith("evt-")
    assert event.event_type == "ZONE_ENTRY"
    assert event.source_type == "LIVE"
    assert event.camera_id == "cam-test-01"
    assert event.zone_id == "zone-001"
    assert event.track_id == 42
    assert event.object_type == "person"
    assert event.severity == "HIGH"
    assert event.status == "NEW"
    assert "entered 'Restricted North Gate'" in event.description

    assert alert.id.startswith("alt-")
    assert alert.event_id == event.id
    assert alert.severity == "HIGH"
    assert alert.status == "NEW"
    assert "Zone Intrusion" in alert.title


@pytest.mark.asyncio
async def test_create_and_persist_video_analysis_event(db_session):
    """Test creating an event from offline video analysis with video timestamp."""
    svc = EventService(deduplication_window_seconds=0.1)

    intrusion = IntrusionEvent(
        id="intr-002",
        camera_id="analysis-test-01",
        zone_id="zone-v01",
        zone_name="Perimeter Line",
        track_id=7,
        object_type="car",
        event_type="LINE_CROSSING",
        timestamp=datetime.now(timezone.utc),
        position=(500, 300),
    )

    result = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="VIDEO_ANALYSIS",
        analysis_id="analysis-test-01",
        video_timestamp_sec=14.85,
        session=db_session,
    )

    assert result is not None
    event, alert = result

    assert event.source_type == "VIDEO_ANALYSIS"
    assert event.analysis_id == "analysis-test-01"
    assert event.camera_id is None
    assert event.video_timestamp_sec == 14.85
    assert event.severity == "HIGH"
    assert event.status == "NEW"
    assert "crossed line 'Perimeter Line'" in event.description


@pytest.mark.asyncio
async def test_event_deduplication_window(db_session):
    """Test that identical events within deduplication window are not duplicated in DB."""
    svc = EventService(deduplication_window_seconds=2.0)

    intrusion = IntrusionEvent(
        id="intr-003",
        camera_id="cam-dedup",
        zone_id="zone-dedup",
        zone_name="Sector Alpha",
        track_id=99,
        object_type="person",
        event_type="ZONE_DWELL",
        timestamp=datetime.now(timezone.utc),
        position=(100, 100),
        dwell_duration_seconds=5.0,
    )

    # First call: persisted
    res1 = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-dedup",
        session=db_session,
    )
    assert res1 is not None

    # Immediate second call: deduplicated
    res2 = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-dedup",
        session=db_session,
    )
    assert res2 is None


@pytest.mark.asyncio
async def test_event_status_lifecycle_valid_transitions(db_session):
    """Test valid event lifecycle: NEW -> ACKNOWLEDGED -> INVESTIGATING -> RESOLVED."""
    svc = EventService(deduplication_window_seconds=0.1)

    intrusion = IntrusionEvent(
        id="intr-lifecycle",
        camera_id="cam-lc",
        zone_id="zone-lc",
        zone_name="Zone LC",
        track_id=1,
        object_type="person",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(10, 10),
    )

    event, alert = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-lc",
        session=db_session,
    )
    assert event.status == "NEW"
    assert alert.status == "NEW"

    # NEW -> ACKNOWLEDGED
    event = await svc.acknowledge_event(event.id, db_session)
    assert event.status == "ACKNOWLEDGED"
    assert event.acknowledged_at is not None

    # Refresh alert to verify cascade
    alert = await svc.get_alert(alert.id, db_session)
    assert alert.status == "ACKNOWLEDGED"

    # ACKNOWLEDGED -> INVESTIGATING
    event = await svc.investigate_event(event.id, db_session)
    assert event.status == "INVESTIGATING"

    # INVESTIGATING -> RESOLVED
    event = await svc.resolve_event(event.id, db_session)
    assert event.status == "RESOLVED"
    assert event.resolved_at is not None

    # Refresh alert
    alert = await svc.get_alert(alert.id, db_session)
    assert alert.status == "RESOLVED"
    assert alert.resolved_at is not None


@pytest.mark.asyncio
async def test_event_status_lifecycle_invalid_transitions(db_session):
    """Test that invalid transitions raise InvalidStatusTransitionError."""
    svc = EventService(deduplication_window_seconds=0.1)

    intrusion = IntrusionEvent(
        id="intr-invalid",
        camera_id="cam-inv",
        zone_id="zone-inv",
        zone_name="Zone Inv",
        track_id=2,
        object_type="person",
        event_type="ZONE_EXIT",
        timestamp=datetime.now(timezone.utc),
        position=(10, 10),
    )

    event, _ = await svc.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-inv",
        session=db_session,
    )
    assert event.status == "NEW"

    # Invalid: NEW -> RESOLVED directly (must be acknowledged/investigated first)
    with pytest.raises(InvalidStatusTransitionError) as exc_info:
        await svc.resolve_event(event.id, db_session)
    assert exc_info.value.current_status == "NEW"
    assert exc_info.value.target_status == "RESOLVED"

    # Progress to RESOLVED
    await svc.acknowledge_event(event.id, db_session)
    await svc.resolve_event(event.id, db_session)

    # Invalid: RESOLVED -> ACKNOWLEDGED (RESOLVED is terminal)
    with pytest.raises(InvalidStatusTransitionError):
        await svc.acknowledge_event(event.id, db_session)


@pytest.mark.asyncio
async def test_nonexistent_event_and_alert_errors(db_session):
    """Test 404 error classes for missing event and alert IDs."""
    svc = EventService()

    with pytest.raises(EventNotFoundError):
        await svc.get_event("nonexistent-evt-id", db_session)

    with pytest.raises(AlertNotFoundError):
        await svc.get_alert("nonexistent-alt-id", db_session)
