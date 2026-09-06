"""Standardized internal detection data representations.

These types are independent of any specific model framework (YOLO, ONNX, PyTorch).
Future tracking and analytics modules consume DetectionResult objects without knowing
which detector produced them.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List

# Standard COCO target class mappings for perimeter security
COCO_CLASS_MAPPING: Dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# Standard application-level object categories
VALID_OBJECT_TYPES = {
    "person",
    "car",
    "motorcycle",
    "bus",
    "truck",
    "bicycle",
    "vehicle",
}


@dataclass
class DetectionResult:
    """Standardized representation of a single detected object in a video frame.

    Attributes:
        camera_id: Identifier of the source camera.
        timestamp: UTC timestamp when the frame was captured.
        frame_number: Sequential frame counter.
        object_type: Detected object class ('person', 'car', 'truck', etc.).
        confidence: Detection confidence score (0.0 to 1.0).
        bbox: Bounding box coordinates [x1, y1, x2, y2] in pixel coordinates.
        track_id: Persistent track identifier (None in Phase 3; assigned in Phase 4).
        metadata: Optional type-specific metadata dictionary.
    """
    camera_id: str
    timestamp: datetime
    frame_number: int
    object_type: str
    confidence: float
    bbox: Tuple[int, int, int, int]
    track_id: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert detection to a JSON-serializable dictionary."""
        ts_str = self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp)
        return {
            "camera_id": self.camera_id,
            "timestamp": ts_str,
            "frame_number": self.frame_number,
            "object_type": self.object_type,
            "confidence": round(float(self.confidence), 4),
            "bbox": list(self.bbox),
            "track_id": self.track_id,
            "metadata": self.metadata,
        }


@dataclass
class DetectionBatch:
    """A batch of detections for a single video frame with inference latency metadata."""
    camera_id: str
    frame_number: int
    timestamp: datetime
    detections: List[DetectionResult] = field(default_factory=list)
    inference_time_ms: float = 0.0

    def to_dict(self) -> dict:
        ts_str = self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp)
        return {
            "camera_id": self.camera_id,
            "frame_number": self.frame_number,
            "timestamp": ts_str,
            "detections": [d.to_dict() for d in self.detections],
            "inference_time_ms": round(self.inference_time_ms, 2),
        }
