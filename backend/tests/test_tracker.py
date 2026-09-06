import pytest
import numpy as np
from datetime import datetime, timezone

from app.ai.types import DetectionResult
from app.ai.tracking.types import TrackResult, TrackState
from app.ai.tracking.kalman import KalmanBoxTracker, xyxy_to_z, z_to_xyxy
from app.ai.tracking.bytetrack import ByteTracker
from app.ai.overlay import draw_tracking_on_frame


def test_kalman_box_tracker():
    """Verify Kalman box tracker predicts and updates bounding box coordinates."""
    bbox = (100, 100, 200, 200)
    tracker = KalmanBoxTracker(bbox)

    # Initial state
    current = tracker.current_bbox
    assert abs(current[0] - 100) <= 2
    assert abs(current[1] - 100) <= 2

    # Predict
    predicted = tracker.predict()
    assert len(predicted) == 4

    # Update with new measurement (moving right)
    new_bbox = (110, 100, 210, 200)
    updated = tracker.update(new_bbox)
    assert updated[0] > 100  # Should reflect rightward motion


def test_single_object_persistent_track_id():
    """Verify that the same object across consecutive frames retains its persistent Track ID."""
    tracker = ByteTracker(camera_id="cam-001", max_missed_frames=10)
    now = datetime.now(timezone.utc)

    # Frame 1: Person appears at (100, 100, 150, 250)
    det_f1 = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=1,
        object_type="person",
        confidence=0.92,
        bbox=(100, 100, 150, 250),
    )
    tracks_f1 = tracker.update([det_f1], frame_number=1, timestamp=now)
    assert len(tracks_f1) == 1
    track_id = tracks_f1[0].track_id
    assert track_id >= 1

    # Frame 2: Person slightly moves to (105, 100, 155, 250)
    det_f2 = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=2,
        object_type="person",
        confidence=0.94,
        bbox=(105, 100, 155, 250),
    )
    tracks_f2 = tracker.update([det_f2], frame_number=2, timestamp=now)
    assert len(tracks_f2) == 1
    assert tracks_f2[0].track_id == track_id  # Persistent Track ID
    assert tracks_f2[0].age == 2
    assert tracks_f2[0].time_since_update == 0

    # Frame 3: Person continues moving to (110, 100, 160, 250)
    det_f3 = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=3,
        object_type="person",
        confidence=0.95,
        bbox=(110, 100, 160, 250),
    )
    tracks_f3 = tracker.update([det_f3], frame_number=3, timestamp=now)
    assert len(tracks_f3) == 1
    assert tracks_f3[0].track_id == track_id  # Retained across 3 frames


def test_multiple_objects_tracking():
    """Verify distinct objects (person & car) receive and maintain separate Track IDs."""
    tracker = ByteTracker(camera_id="cam-multi")
    now = datetime.now(timezone.utc)

    # Frame 1: Person and Car
    det_person = DetectionResult(
        camera_id="cam-multi",
        timestamp=now,
        frame_number=1,
        object_type="person",
        confidence=0.91,
        bbox=(50, 50, 100, 180),
    )
    det_car = DetectionResult(
        camera_id="cam-multi",
        timestamp=now,
        frame_number=1,
        object_type="car",
        confidence=0.88,
        bbox=(300, 200, 500, 350),
    )

    tracks = tracker.update([det_person, det_car], frame_number=1, timestamp=now)
    assert len(tracks) == 2
    track_ids = {t.track_id for t in tracks}
    assert len(track_ids) == 2  # 2 distinct IDs

    person_track = next(t for t in tracks if t.object_type == "person")
    car_track = next(t for t in tracks if t.object_type == "car")
    assert person_track.track_id != car_track.track_id

    # Frame 2: Both objects move slightly
    det_person_f2 = DetectionResult(
        camera_id="cam-multi",
        timestamp=now,
        frame_number=2,
        object_type="person",
        confidence=0.93,
        bbox=(55, 50, 105, 180),
    )
    det_car_f2 = DetectionResult(
        camera_id="cam-multi",
        timestamp=now,
        frame_number=2,
        object_type="car",
        confidence=0.89,
        bbox=(310, 200, 510, 350),
    )

    tracks_f2 = tracker.update([det_person_f2, det_car_f2], frame_number=2, timestamp=now)
    assert len(tracks_f2) == 2

    p2 = next(t for t in tracks_f2 if t.object_type == "person")
    c2 = next(t for t in tracks_f2 if t.object_type == "car")

    assert p2.track_id == person_track.track_id
    assert c2.track_id == car_track.track_id


def test_track_lifecycle_and_expiration():
    """Verify track transitions from ACTIVE to LOST on missed detection, and EXPIRED after max_missed_frames."""
    tracker = ByteTracker(camera_id="cam-exp", max_missed_frames=3)
    now = datetime.now(timezone.utc)

    # Frame 1: Create track
    det = DetectionResult(
        camera_id="cam-exp",
        timestamp=now,
        frame_number=1,
        object_type="truck",
        confidence=0.90,
        bbox=(100, 100, 300, 300),
    )
    tracks = tracker.update([det], frame_number=1, timestamp=now)
    assert len(tracks) == 1
    assert tracks[0].state == TrackState.ACTIVE.value

    # Frame 2: No detection (missed 1)
    tracker.update([], frame_number=2, timestamp=now)
    assert len(tracker._tracks) == 1
    assert tracker._tracks[0].time_since_update == 1
    assert tracker._tracks[0].state == TrackState.LOST

    # Frame 3: Missed 2
    tracker.update([], frame_number=3, timestamp=now)
    assert tracker._tracks[0].time_since_update == 2

    # Frame 4: Missed 3
    tracker.update([], frame_number=4, timestamp=now)
    assert tracker._tracks[0].time_since_update == 3

    # Frame 5: Missed 4 (> max_missed_frames=3) -> Track should expire and be purged
    tracker.update([], frame_number=5, timestamp=now)
    assert len(tracker._tracks) == 0
    assert tracker.metrics["tracks_expired"] == 1


def test_trajectory_recording_and_bounding():
    """Verify trajectory accumulates (center_x, center_y) and clamps to max length."""
    max_len = 5
    tracker = ByteTracker(camera_id="cam-traj", max_trajectory_length=max_len)
    now = datetime.now(timezone.utc)

    # Move object smoothly across 8 frames
    for i in range(1, 9):
        x1 = 100 + i * 3
        y1 = 100 + i * 2
        det = DetectionResult(
            camera_id="cam-traj",
            timestamp=now,
            frame_number=i,
            object_type="motorcycle",
            confidence=0.85,
            bbox=(x1, y1, x1 + 100, y1 + 150),
        )
        tracks = tracker.update([det], frame_number=i, timestamp=now)

    assert len(tracks) == 1
    track = tracks[0]
    # Trajectory should be clamped to max_len
    assert len(track.trajectory) == max_len
    # Verify center calculation for latest position (i=8: x1=124, y1=116, x2=224, y2=266 -> cx=174, cy=191)
    assert track.trajectory[-1] == (174, 191)


def test_multi_camera_tracker_isolation():
    """Verify camera A and camera B have independent tracker instances and ID spaces."""
    tracker_a = ByteTracker(camera_id="cam-a")
    tracker_b = ByteTracker(camera_id="cam-b")
    now = datetime.now(timezone.utc)

    det_a = DetectionResult(camera_id="cam-a", timestamp=now, frame_number=1, object_type="person", confidence=0.9, bbox=(10, 10, 50, 100))
    det_b = DetectionResult(camera_id="cam-b", timestamp=now, frame_number=1, object_type="person", confidence=0.9, bbox=(10, 10, 50, 100))

    tracks_a = tracker_a.update([det_a], frame_number=1, timestamp=now)
    tracks_b = tracker_b.update([det_b], frame_number=1, timestamp=now)

    assert len(tracks_a) == 1
    assert len(tracks_b) == 1
    assert tracks_a[0].camera_id == "cam-a"
    assert tracks_b[0].camera_id == "cam-b"
    assert tracks_a[0].track_id == 1
    assert tracks_b[0].track_id == 1  # Track IDs are scoped per camera


def test_draw_tracking_overlay():
    """Verify tracking overlay renders bounding boxes, Track IDs, and trajectory trails."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    now = datetime.now(timezone.utc)
    tracks = [
        TrackResult(
            camera_id="cam-1",
            track_id=17,
            object_type="person",
            confidence=0.93,
            bbox=(50, 50, 150, 300),
            timestamp=now,
            frame_number=10,
            trajectory=[(100, 150), (100, 160), (100, 175)],
        )
    ]

    annotated = draw_tracking_on_frame(frame, tracks, show_trajectory=True)
    assert annotated is not None
    assert annotated.shape == frame.shape
    assert np.count_nonzero(annotated) > 0
