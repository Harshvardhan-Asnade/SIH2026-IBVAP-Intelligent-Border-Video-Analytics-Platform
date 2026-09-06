"""Unit and integration tests for ZoneEngine spatial rule evaluation and event deduplication."""

from datetime import datetime, timezone, timedelta
import pytest
from app.analytics.zones.types import ZoneDefinition, ZoneType, ZoneDirection, IntrusionEventType
from app.analytics.zones.zone_engine import ZoneEngine
from app.ai.tracking.types import TrackResult, TrackState


def _create_track(
    camera_id: str = "cam-001",
    track_id: int = 1,
    object_type: str = "person",
    bbox: tuple = (100, 100, 200, 200),
    trajectory: list = None,
    frame_number: int = 1,
) -> TrackResult:
    """Helper to construct a synthetic TrackResult."""
    cx = int((bbox[0] + bbox[2]) / 2)
    cy = int((bbox[1] + bbox[3]) / 2)
    traj = trajectory if trajectory is not None else [(cx, cy)]

    return TrackResult(
        camera_id=camera_id,
        track_id=track_id,
        object_type=object_type,
        confidence=0.92,
        bbox=bbox,
        timestamp=datetime.now(timezone.utc),
        frame_number=frame_number,
        age=1,
        time_since_update=0,
        trajectory=traj,
        state=TrackState.ACTIVE,
    )


def test_polygon_entry_exit_and_deduplication():
    """Verify single ZONE_ENTRY and single ZONE_EXIT without duplicate events while inside."""
    engine = ZoneEngine()
    now = datetime.now(timezone.utc)

    zone = ZoneDefinition(
        id="zone-poly-1",
        camera_id="cam-001",
        name="Perimeter Zone",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (300, 100), (300, 300), (100, 300)],
        enabled=True,
        target_object_types=["person"],
        dwell_threshold_seconds=10.0,
    )
    engine.load_camera_zones("cam-001", [zone])

    # 1. Track outside polygon (center at 50, 50)
    t1 = _create_track(track_id=10, bbox=(40, 40, 60, 60), frame_number=1)
    events = engine.evaluate_tracks("cam-001", [t1], now)
    assert len(events) == 0

    # 2. Track enters polygon (center at 200, 200) -> Exactly 1 ZONE_ENTRY
    t2 = _create_track(track_id=10, bbox=(150, 150, 250, 250), frame_number=2)
    events = engine.evaluate_tracks("cam-001", [t2], now + timedelta(seconds=1))
    assert len(events) == 1
    assert events[0].event_type == IntrusionEventType.ZONE_ENTRY.value
    assert events[0].track_id == 10
    assert events[0].zone_id == "zone-poly-1"

    # 3. Track stays inside next frame -> 0 duplicate events
    t3 = _create_track(track_id=10, bbox=(160, 160, 260, 260), frame_number=3)
    events = engine.evaluate_tracks("cam-001", [t3], now + timedelta(seconds=2))
    assert len(events) == 0

    # 4. Track exits polygon (center at 400, 400) -> Exactly 1 ZONE_EXIT
    t4 = _create_track(track_id=10, bbox=(380, 380, 420, 420), frame_number=4)
    events = engine.evaluate_tracks("cam-001", [t4], now + timedelta(seconds=3))
    assert len(events) == 1
    assert events[0].event_type == IntrusionEventType.ZONE_EXIT.value
    assert events[0].track_id == 10


def test_polygon_dwell_detection():
    """Verify single ZONE_DWELL event triggered once duration reaches dwell threshold."""
    engine = ZoneEngine()
    start_time = datetime(2026, 8, 30, 12, 0, 0, tzinfo=timezone.utc)

    zone = ZoneDefinition(
        id="zone-dwell-1",
        camera_id="cam-001",
        name="Restricted Bunker",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (400, 100), (400, 400), (100, 400)],
        enabled=True,
        target_object_types=["person"],
        dwell_threshold_seconds=5.0,  # 5 second threshold
    )
    engine.load_camera_zones("cam-001", [zone])

    # 1. Entry at t=0s
    t_entry = _create_track(track_id=7, bbox=(200, 200, 300, 300), frame_number=1)
    evs = engine.evaluate_tracks("cam-001", [t_entry], start_time)
    assert len(evs) == 1
    assert evs[0].event_type == IntrusionEventType.ZONE_ENTRY.value

    # 2. Present at t=3s (< 5s threshold) -> No dwell event
    t_3s = _create_track(track_id=7, bbox=(200, 200, 300, 300), frame_number=45)
    evs = engine.evaluate_tracks("cam-001", [t_3s], start_time + timedelta(seconds=3))
    assert len(evs) == 0

    # 3. Present at t=5.5s (>= 5s threshold) -> Exactly 1 ZONE_DWELL
    t_5s = _create_track(track_id=7, bbox=(200, 200, 300, 300), frame_number=75)
    evs = engine.evaluate_tracks("cam-001", [t_5s], start_time + timedelta(seconds=5.5))
    assert len(evs) == 1
    assert evs[0].event_type == IntrusionEventType.ZONE_DWELL.value
    assert evs[0].dwell_duration_seconds == pytest.approx(5.5, 0.1)

    # 4. Present at t=8s -> No duplicate dwell event
    t_8s = _create_track(track_id=7, bbox=(200, 200, 300, 300), frame_number=120)
    evs = engine.evaluate_tracks("cam-001", [t_8s], start_time + timedelta(seconds=8))
    assert len(evs) == 0


def test_line_crossing_and_direction():
    """Verify virtual line crossing with directional constraint."""
    engine = ZoneEngine()
    now = datetime.now(timezone.utc)

    # Horizontal line from (100, 200) to (500, 200)
    # Side A (above line, y > 200 in screen coordinates) to Side B (below line, y < 200)
    line_zone = ZoneDefinition(
        id="zone-line-1",
        camera_id="cam-001",
        name="Border Fence Line",
        zone_type=ZoneType.LINE.value,
        points=[(100, 200), (500, 200)],
        enabled=True,
        target_object_types=["vehicle", "car"],
        direction="A_TO_B",
    )
    engine.load_camera_zones("cam-001", [line_zone])

    # 1. Car moves from (300, 250) [Side A] to (300, 150) [Side B] -> Crossing A_TO_B matches
    traj_valid = [(300, 250), (300, 150)]
    t1 = _create_track(
        track_id=3,
        object_type="car",
        bbox=(280, 130, 320, 170),
        trajectory=traj_valid,
        frame_number=2,
    )
    events = engine.evaluate_tracks("cam-001", [t1], now)
    assert len(events) == 1
    assert events[0].event_type == IntrusionEventType.LINE_CROSSING.value
    assert events[0].metadata["direction"] == "A_TO_B"

    # 2. Car moves backwards from (300, 150) to (300, 250) -> B_TO_A does not match rule A_TO_B
    traj_invalid = [(300, 150), (300, 250)]
    t2 = _create_track(
        track_id=4,
        object_type="car",
        bbox=(280, 230, 320, 270),
        trajectory=traj_invalid,
        frame_number=3,
    )
    events = engine.evaluate_tracks("cam-001", [t2], now + timedelta(seconds=1))
    assert len(events) == 0


def test_target_object_filtering():
    """Verify zones ignore object types not configured in target_object_types."""
    engine = ZoneEngine()
    now = datetime.now(timezone.utc)

    zone = ZoneDefinition(
        id="zone-persons-only",
        camera_id="cam-001",
        name="Pedestrian Zone",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (300, 100), (300, 300), (100, 300)],
        enabled=True,
        target_object_types=["person"],
    )
    engine.load_camera_zones("cam-001", [zone])

    # Car enters polygon -> Ignored
    car_track = _create_track(track_id=1, object_type="car", bbox=(150, 150, 250, 250))
    assert len(engine.evaluate_tracks("cam-001", [car_track], now)) == 0

    # Person enters polygon -> Triggered
    person_track = _create_track(track_id=2, object_type="person", bbox=(150, 150, 250, 250))
    assert len(engine.evaluate_tracks("cam-001", [person_track], now)) == 1


def test_multi_camera_zone_isolation():
    """Verify camera zones and evaluations remain strictly isolated."""
    engine = ZoneEngine()
    now = datetime.now(timezone.utc)

    # Zone on Camera 1 only
    z1 = ZoneDefinition(
        id="zone-cam1",
        camera_id="cam-001",
        name="BOP-01 Sector",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (400, 100), (400, 400), (100, 400)],
    )
    engine.load_camera_zones("cam-001", [z1])

    # Track on Camera 2 with coordinates inside Camera 1's zone -> No events on Cam 2
    track_cam2 = _create_track(camera_id="cam-002", track_id=5, bbox=(200, 200, 300, 300))
    assert len(engine.evaluate_tracks("cam-002", [track_cam2], now)) == 0


def test_track_state_cleanup_on_expired():
    """Verify internal track states are cleaned up when tracks disappear."""
    engine = ZoneEngine()
    now = datetime.now(timezone.utc)

    zone = ZoneDefinition(
        id="zone-1",
        camera_id="cam-001",
        name="Zone 1",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (400, 100), (400, 400), (100, 400)],
    )
    engine.load_camera_zones("cam-001", [zone])

    t1 = _create_track(track_id=99, bbox=(200, 200, 300, 300))
    engine.evaluate_tracks("cam-001", [t1], now)
    assert ("zone-1", 99) in engine._track_states["cam-001"]

    # Frame where track 99 is gone (empty tracks list)
    engine.evaluate_tracks("cam-001", [], now + timedelta(seconds=1))
    assert ("zone-1", 99) not in engine._track_states["cam-001"]


def test_zone_full_pipeline_integration():
    """Integration Test: FramePacket -> DetectionResult -> ByteTrack -> TrackResult -> ZoneEngine -> ZONE_ENTRY."""
    import numpy as np
    from app.services.stream.frame_packet import FramePacket
    from app.ai.types import DetectionResult
    from app.ai.tracking.bytetrack import ByteTracker

    engine = ZoneEngine()
    tracker = ByteTracker(camera_id="bop01", match_thresh=0.3)
    now = datetime(2026, 8, 30, 10, 0, 0, tzinfo=timezone.utc)

    # 1. Define Zone on BOP-01
    zone = ZoneDefinition(
        id="restricted-sector-a",
        camera_id="bop01",
        name="Restricted Sector A",
        zone_type=ZoneType.POLYGON.value,
        points=[(100, 100), (500, 100), (500, 400), (100, 400)],
        enabled=True,
        target_object_types=["person"],
    )
    engine.load_camera_zones("bop01", [zone])

    # 2. Frame 1: Person outside polygon at (50, 50)
    frame1 = np.zeros((720, 1280, 3), dtype=np.uint8)
    packet1 = FramePacket(camera_id="bop01", frame=frame1, frame_number=1, timestamp=now)
    det1 = [DetectionResult(camera_id="bop01", object_type="person", confidence=0.95, bbox=(40, 40, 60, 60), timestamp=now, frame_number=1)]
    tracks1 = tracker.update(det1, frame_number=1, timestamp=now)
    events1 = engine.evaluate_tracks("bop01", tracks1, now)
    assert len(events1) == 0

    # 3. Frame 2: Person enters polygon at (250, 250)
    now2 = now + timedelta(seconds=1)
    frame2 = np.zeros((720, 1280, 3), dtype=np.uint8)
    packet2 = FramePacket(camera_id="bop01", frame=frame2, frame_number=2, timestamp=now2)
    det2 = [DetectionResult(camera_id="bop01", object_type="person", confidence=0.94, bbox=(200, 200, 300, 300), timestamp=now2, frame_number=2)]
    tracks2 = tracker.update(det2, frame_number=2, timestamp=now2)
    events2 = engine.evaluate_tracks("bop01", tracks2, now2)

    # 4. Verify pipeline produced ZONE_ENTRY with the persistent Track ID
    assert len(events2) == 1
    assert events2[0].event_type == IntrusionEventType.ZONE_ENTRY.value
    assert events2[0].camera_id == "bop01"
    assert events2[0].zone_id == "restricted-sector-a"
    assert events2[0].object_type == "person"
    assert events2[0].track_id == tracks2[0].track_id

