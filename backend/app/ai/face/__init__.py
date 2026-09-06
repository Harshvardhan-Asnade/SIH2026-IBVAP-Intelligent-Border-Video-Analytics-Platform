"""Face recognition module exports (Phase 10)."""

from app.ai.face.detector import FaceDetector, DetectedFace
from app.ai.face.embedder import FaceEmbedder

__all__ = [
    "FaceDetector",
    "DetectedFace",
    "FaceEmbedder",
]
