"""Abstract Base Tracker interface for IBVAP.

Enables algorithm replaceability (e.g. ByteTrack, SORT, DeepSORT) without
modifying upstream perception workers or downstream analytics.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from datetime import datetime

from app.ai.types import DetectionResult
from app.ai.tracking.types import TrackResult


class BaseTracker(ABC):
    """Abstract interface that all tracking algorithms must implement."""

    @abstractmethod
    def update(
        self,
        detections: List[DetectionResult],
        frame_number: int,
        timestamp: datetime,
    ) -> List[TrackResult]:
        """Associate detections with tracks and update state.

        Args:
            detections: List of raw AI detections in the current frame.
            frame_number: Sequential video frame index.
            timestamp: UTC capture timestamp.

        Returns:
            List of active/confirmed TrackResult instances for this frame.
        """
        pass

    @abstractmethod
    def reset(self) -> None:
        """Reset tracker state, active tracks, and track ID sequence."""
        pass

    @property
    @abstractmethod
    def active_tracks(self) -> List[TrackResult]:
        """Return list of currently active tracks."""
        pass

    @property
    @abstractmethod
    def metrics(self) -> Dict[str, Any]:
        """Return runtime metrics (e.g. active count, total created, FPS)."""
        pass
