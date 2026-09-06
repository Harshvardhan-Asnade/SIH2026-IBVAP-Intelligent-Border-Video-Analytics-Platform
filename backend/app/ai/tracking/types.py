"""Data types and representations for Multi-Object Tracking.

Defines TrackState, TrackResult, and tracking metrics dataclasses.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Tuple, Dict, Any, Optional


class TrackState(str, Enum):
    """Lifecycle states of a tracked object."""
    NEW = "NEW"
    ACTIVE = "ACTIVE"
    LOST = "LOST"
    EXPIRED = "EXPIRED"


@dataclass
class TrackResult:
    """Standardized representation of an object track in IBVAP."""
    camera_id: str
    track_id: int
    object_type: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    timestamp: datetime
    frame_number: int
    age: int = 1
    time_since_update: int = 0
    trajectory: List[Tuple[int, int]] = field(default_factory=list)  # [(cx1, cy1), (cx2, cy2), ...]
    state: str = TrackState.ACTIVE.value
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def center(self) -> Tuple[int, int]:
        """Calculate the center point (cx, cy) of the bounding box."""
        x1, y1, x2, y2 = self.bbox
        return (int((x1 + x2) / 2), int((y1 + y2) / 2))

    def to_dict(self) -> Dict[str, Any]:
        """Convert TrackResult to a JSON-serializable dictionary."""
        return {
            "camera_id": self.camera_id,
            "track_id": self.track_id,
            "object_type": self.object_type,
            "confidence": round(float(self.confidence), 4),
            "bbox": [int(v) for v in self.bbox],
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp),
            "frame_number": int(self.frame_number),
            "age": int(self.age),
            "time_since_update": int(self.time_since_update),
            "trajectory": [[int(pt[0]), int(pt[1])] for pt in self.trajectory],
            "state": self.state,
            "metadata": self.metadata,
        }


@dataclass
class TrackingBatch:
    """Batch of tracks produced for a specific video frame."""
    camera_id: str
    frame_number: int
    timestamp: datetime
    tracks: List[TrackResult]
    tracking_time_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "camera_id": self.camera_id,
            "frame_number": self.frame_number,
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp),
            "tracks": [t.to_dict() for t in self.tracks],
            "tracking_time_ms": round(self.tracking_time_ms, 2),
        }
