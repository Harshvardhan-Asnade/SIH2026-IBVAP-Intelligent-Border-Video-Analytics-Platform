"""AI Perception & Tracking Module for IBVAP.

Exports:
    ai_service: Singleton AI orchestrator
    AIService: AI service class
    BaseDetector: Abstract detector interface
    YOLODetector: YOLO26 model implementation
    AIWorker: Decoupled per-camera inference & tracking worker
    DetectionResult: Standardized detection dataclass
    DetectionBatch: Batch detection result dataclass
    BaseTracker: Abstract tracker interface
    ByteTracker: ByteTrack multi-object tracking implementation
    TrackResult: Standardized track representation
    TrackState: Track lifecycle enum (NEW, ACTIVE, LOST, EXPIRED)
    draw_detections_on_frame: HUD detection overlay renderer
    draw_tracking_on_frame: HUD tracking & trajectory overlay renderer
"""

from app.ai.types import DetectionResult, DetectionBatch, COCO_CLASS_MAPPING, VALID_OBJECT_TYPES
from app.ai.base import BaseDetector
from app.ai.yolo_detector import YOLODetector
from app.ai.worker import AIWorker, AIMetrics
from app.ai.tracking import BaseTracker, ByteTracker, TrackResult, TrackState, KalmanBoxTracker
from app.ai.overlay import draw_detections_on_frame, draw_tracking_on_frame
from app.ai.service import AIService, ai_service

__all__ = [
    "ai_service",
    "AIService",
    "BaseDetector",
    "YOLODetector",
    "AIWorker",
    "AIMetrics",
    "BaseTracker",
    "ByteTracker",
    "TrackResult",
    "TrackState",
    "KalmanBoxTracker",
    "DetectionResult",
    "DetectionBatch",
    "COCO_CLASS_MAPPING",
    "VALID_OBJECT_TYPES",
    "draw_detections_on_frame",
    "draw_tracking_on_frame",
]
