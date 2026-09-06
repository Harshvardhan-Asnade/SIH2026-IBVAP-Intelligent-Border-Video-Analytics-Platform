"""ByteTrack Multi-Object Tracker Implementation.

Implements the ByteTrack tracking algorithm with two-stage association,
Kalman filter motion modeling, and trajectory history tracking.
"""

import time
import logging
import numpy as np
from collections import deque
from datetime import datetime, timezone
from typing import List, Tuple, Dict, Any, Optional
from scipy.optimize import linear_sum_assignment

from app.config import settings
from app.ai.types import DetectionResult
from app.ai.tracking.types import TrackResult, TrackState
from app.ai.tracking.base import BaseTracker
from app.ai.tracking.kalman import KalmanBoxTracker

logger = logging.getLogger(__name__)


def calculate_iou_matrix(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Calculate IoU distance cost matrix (1 - IoU) between two sets of boxes [x1, y1, x2, y2]."""
    if len(boxes_a) == 0 or len(boxes_b) == 0:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=np.float32)

    boxes_a = np.ascontiguousarray(boxes_a, dtype=np.float32)
    boxes_b = np.ascontiguousarray(boxes_b, dtype=np.float32)

    x1 = np.maximum(boxes_a[:, 0:1], boxes_b[:, 0:1].T)
    y1 = np.maximum(boxes_a[:, 1:2], boxes_b[:, 1:2].T)
    x2 = np.minimum(boxes_a[:, 2:3], boxes_b[:, 2:3].T)
    y2 = np.minimum(boxes_a[:, 3:4], boxes_b[:, 3:4].T)

    intersection_w = np.maximum(0.0, x2 - x1)
    intersection_h = np.maximum(0.0, y2 - y1)
    intersection = intersection_w * intersection_h

    area_a = (boxes_a[:, 2] - boxes_a[:, 0]) * (boxes_a[:, 3] - boxes_a[:, 1])
    area_b = (boxes_b[:, 2] - boxes_b[:, 0]) * (boxes_b[:, 3] - boxes_b[:, 1])

    union = area_a[:, np.newaxis] + area_b[np.newaxis, :] - intersection
    union = np.maximum(union, 1e-6)

    iou = intersection / union
    return 1.0 - iou


class SingleTrack:
    """Represents a single tracked object trajectory over time."""

    def __init__(
        self,
        camera_id: str,
        track_id: int,
        detection: DetectionResult,
        max_trajectory_length: int = 50,
    ):
        self.camera_id = camera_id
        self.track_id = track_id
        self.object_type = detection.object_type
        self.confidence = float(detection.confidence)
        self.bbox: Tuple[int, int, int, int] = detection.bbox
        self.timestamp = detection.timestamp
        self.frame_number = detection.frame_number

        self.kalman = KalmanBoxTracker(self.bbox)
        self.state = TrackState.ACTIVE
        self.age = 1
        self.time_since_update = 0
        self.hits = 1
        self.max_trajectory_length = max_trajectory_length

        self.trajectory: deque = deque(maxlen=max_trajectory_length)
        self._record_center(self.bbox)

    def _record_center(self, bbox: Tuple[int, int, int, int]) -> None:
        """Add bounding box center point (cx, cy) to trajectory."""
        x1, y1, x2, y2 = bbox
        cx = int((x1 + x2) / 2)
        cy = int((y1 + y2) / 2)
        self.trajectory.append((cx, cy))

    def predict(self) -> Tuple[int, int, int, int]:
        """Predict bounding box using Kalman Filter."""
        self.bbox = self.kalman.predict()
        self.age += 1
        return self.bbox

    def update(self, detection: DetectionResult, frame_number: int, timestamp: datetime) -> None:
        """Update track with new matched detection observation."""
        self.bbox = self.kalman.update(detection.bbox)
        self.object_type = detection.object_type
        self.confidence = float(detection.confidence)
        self.timestamp = timestamp
        self.frame_number = frame_number
        self.time_since_update = 0
        self.hits += 1
        self.state = TrackState.ACTIVE
        self._record_center(self.bbox)

    def mark_missed(self) -> None:
        """Mark track as missed during current frame."""
        self.time_since_update += 1
        self.state = TrackState.LOST

    def to_result(self) -> TrackResult:
        """Produce standardized TrackResult dataclass."""
        return TrackResult(
            camera_id=self.camera_id,
            track_id=self.track_id,
            object_type=self.object_type,
            confidence=self.confidence,
            bbox=self.bbox,
            timestamp=self.timestamp,
            frame_number=self.frame_number,
            age=self.age,
            time_since_update=self.time_since_update,
            trajectory=list(self.trajectory),
            state=self.state.value,
        )


class ByteTracker(BaseTracker):
    """ByteTrack Multi-Object Tracking Engine for a single camera stream."""

    def __init__(
        self,
        camera_id: str,
        track_thresh: Optional[float] = None,
        match_thresh: Optional[float] = None,
        min_confidence: Optional[float] = None,
        max_missed_frames: Optional[int] = None,
        max_trajectory_length: Optional[int] = None,
    ):
        self.camera_id = camera_id
        self.track_thresh = track_thresh or settings.ai_confidence_threshold
        self.match_thresh = match_thresh or settings.track_match_threshold
        self.min_confidence = min_confidence or settings.track_min_confidence
        self.max_missed_frames = max_missed_frames or settings.track_max_missed_frames
        self.max_trajectory_length = max_trajectory_length or settings.track_trajectory_length

        self._next_track_id: int = 1
        self._tracks: List[SingleTrack] = []
        self._total_tracks_created: int = 0
        self._tracks_expired: int = 0
        self._detections_processed: int = 0

        # Performance sliding window
        self._update_timestamps: deque = deque(maxlen=30)
        self._last_update_time = time.time()
        self._avg_latency_ms: float = 0.0

        logger.info(
            "ByteTracker initialized for camera %s (thresh=%.2f, max_missed=%d)",
            camera_id,
            self.track_thresh,
            self.max_missed_frames,
        )

    def reset(self) -> None:
        """Reset internal tracking state and counters."""
        self._next_track_id = 1
        self._tracks = []
        self._total_tracks_created = 0
        self._tracks_expired = 0
        self._detections_processed = 0
        logger.info("ByteTracker reset for camera %s", self.camera_id)

    @property
    def active_tracks(self) -> List[TrackResult]:
        """Return list of currently active track results."""
        return [t.to_result() for t in self._tracks if t.state == TrackState.ACTIVE]

    @property
    def metrics(self) -> Dict[str, Any]:
        """Compute runtime tracking performance and lifecycle metrics."""
        now = time.time()
        fps = 0.0
        if len(self._update_timestamps) > 1:
            duration = self._update_timestamps[-1] - self._update_timestamps[0]
            if duration > 0:
                fps = (len(self._update_timestamps) - 1) / duration

        active = [t for t in self._tracks if t.state == TrackState.ACTIVE]
        avg_age = sum(t.age for t in active) / max(1, len(active))

        return {
            "camera_id": self.camera_id,
            "tracker_type": "ByteTrack",
            "active_tracks": len(active),
            "total_tracks_created": self._total_tracks_created,
            "tracks_expired": self._tracks_expired,
            "average_track_age": round(avg_age, 1),
            "detections_processed": self._detections_processed,
            "tracking_fps": round(fps, 1),
            "avg_latency_ms": round(self._avg_latency_ms, 2),
            "last_update_timestamp": datetime.fromtimestamp(self._last_update_time, tz=timezone.utc).isoformat(),
        }

    def update(
        self,
        detections: List[DetectionResult],
        frame_number: int,
        timestamp: datetime,
    ) -> List[TrackResult]:
        """Execute ByteTrack association across high and low confidence detections."""
        start_time = time.time()
        self._update_timestamps.append(start_time)
        self._last_update_time = start_time
        self._detections_processed += len(detections)

        # 1. Kalman prediction for all existing tracks
        for track in self._tracks:
            track.predict()

        # 2. Partition detections into high and low confidence buckets
        dets_high: List[DetectionResult] = []
        dets_low: List[DetectionResult] = []

        for d in detections:
            if d.confidence >= self.track_thresh:
                dets_high.append(d)
            elif d.confidence >= self.min_confidence:
                dets_low.append(d)

        # -------------------------------------------------------------
        # 1st Association: High-confidence detections with active tracks
        # -------------------------------------------------------------
        active_tracks = self._tracks
        track_boxes = np.array([t.bbox for t in active_tracks], dtype=np.float32) if active_tracks else np.empty((0, 4))
        high_det_boxes = np.array([d.bbox for d in dets_high], dtype=np.float32) if dets_high else np.empty((0, 4))

        matched_tracks_1, unmatched_tracks_1, unmatched_dets_high = self._associate(
            track_boxes,
            high_det_boxes,
            cost_threshold=(1.0 - self.match_thresh),
        )

        for track_idx, det_idx in matched_tracks_1:
            active_tracks[track_idx].update(dets_high[det_idx], frame_number, timestamp)

        # -------------------------------------------------------------
        # 2nd Association: Remaining unconfirmed/lost tracks with low-conf detections
        # -------------------------------------------------------------
        remaining_tracks = [active_tracks[i] for i in unmatched_tracks_1]
        rem_track_boxes = np.array([t.bbox for t in remaining_tracks], dtype=np.float32) if remaining_tracks else np.empty((0, 4))
        low_det_boxes = np.array([d.bbox for d in dets_low], dtype=np.float32) if dets_low else np.empty((0, 4))

        matched_tracks_2, unmatched_tracks_2, _ = self._associate(
            rem_track_boxes,
            low_det_boxes,
            cost_threshold=(1.0 - (self.match_thresh * 0.8)),  # slightly relaxed for low-confidence recovery
        )

        for rem_idx, low_idx in matched_tracks_2:
            remaining_tracks[rem_idx].update(dets_low[low_idx], frame_number, timestamp)

        # -------------------------------------------------------------
        # Mark truly unmatched tracks as missed
        # -------------------------------------------------------------
        for rem_idx in unmatched_tracks_2:
            remaining_tracks[rem_idx].mark_missed()

        # -------------------------------------------------------------
        # Initialize new tracks for unmatched high-confidence detections
        # -------------------------------------------------------------
        for det_idx in unmatched_dets_high:
            det = dets_high[det_idx]
            new_track = SingleTrack(
                camera_id=self.camera_id,
                track_id=self._next_track_id,
                detection=det,
                max_trajectory_length=self.max_trajectory_length,
            )
            self._next_track_id += 1
            self._total_tracks_created += 1
            self._tracks.append(new_track)

        # -------------------------------------------------------------
        # Purge expired tracks exceeding max_missed_frames
        # -------------------------------------------------------------
        surviving_tracks = []
        for track in self._tracks:
            if track.time_since_update <= self.max_missed_frames:
                surviving_tracks.append(track)
            else:
                track.state = TrackState.EXPIRED
                self._tracks_expired += 1

        self._tracks = surviving_tracks

        # Measure latency
        elapsed_ms = (time.time() - start_time) * 1000.0
        self._avg_latency_ms = 0.9 * self._avg_latency_ms + 0.1 * elapsed_ms

        # Return confirmed active tracks
        return [t.to_result() for t in self._tracks if t.state == TrackState.ACTIVE]

    def _associate(
        self,
        track_boxes: np.ndarray,
        det_boxes: np.ndarray,
        cost_threshold: float,
    ) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        """Perform linear sum assignment on IoU distance matrix."""
        if len(track_boxes) == 0 or len(det_boxes) == 0:
            unmatched_tracks = list(range(len(track_boxes)))
            unmatched_dets = list(range(len(det_boxes)))
            return [], unmatched_tracks, unmatched_dets

        cost_matrix = calculate_iou_matrix(track_boxes, det_boxes)
        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        matched: List[Tuple[int, int]] = []
        unmatched_tracks = set(range(len(track_boxes)))
        unmatched_dets = set(range(len(det_boxes)))

        for r, c in zip(row_indices, col_indices):
            if cost_matrix[r, c] <= cost_threshold:
                matched.append((int(r), int(c)))
                unmatched_tracks.discard(r)
                unmatched_dets.discard(c)

        return matched, list(unmatched_tracks), list(unmatched_dets)
