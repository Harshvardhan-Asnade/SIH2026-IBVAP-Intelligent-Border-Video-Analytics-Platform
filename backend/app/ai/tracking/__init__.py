"""Multi-Object Tracking Module for IBVAP.

Exports:
    BaseTracker: Abstract tracker interface
    ByteTracker: ByteTrack multi-object tracking implementation
    TrackResult: Standardized track representation
    TrackingBatch: Frame-level track batch
    TrackState: Track lifecycle enum (NEW, ACTIVE, LOST, EXPIRED)
    KalmanBoxTracker: Kalman filter for bounding box kinematics
"""

from app.ai.tracking.types import TrackResult, TrackingBatch, TrackState
from app.ai.tracking.base import BaseTracker
from app.ai.tracking.kalman import KalmanBoxTracker
from app.ai.tracking.bytetrack import ByteTracker

__all__ = [
    "BaseTracker",
    "ByteTracker",
    "TrackResult",
    "TrackingBatch",
    "TrackState",
    "KalmanBoxTracker",
]
