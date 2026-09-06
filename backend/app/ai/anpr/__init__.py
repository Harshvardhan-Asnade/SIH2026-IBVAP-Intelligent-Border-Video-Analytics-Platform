"""ANPR module exports (Phase 9)."""

from app.ai.anpr.detector import PlateDetector, CandidatePlate
from app.ai.anpr.recognizer import PlateRecognizer, PlateRecognitionResult

__all__ = [
    "PlateDetector",
    "CandidatePlate",
    "PlateRecognizer",
    "PlateRecognitionResult",
]
