"""Abstract base class for object detectors.

Enforces model replaceability: any compatible object detector (YOLOv8, YOLOv9,
ONNX Runtime, RT-DETR) can implement this interface without modifying downstream consumers.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from app.services.stream.frame_packet import FramePacket
from app.ai.types import DetectionResult


class BaseDetector(ABC):
    """Abstract interface that all object detection models must implement."""

    @abstractmethod
    def load_model(self) -> None:
        """Load model weights into memory on the configured compute device."""
        pass

    @abstractmethod
    def detect(self, packet: FramePacket) -> List[DetectionResult]:
        """Perform object detection on a FramePacket.

        Args:
            packet: FramePacket produced by Stream Manager.

        Returns:
            List of standardized DetectionResult instances.

        Raises:
            RuntimeError: If model is not loaded or ready.
        """
        pass

    def detect_batch(self, packets: List[FramePacket]) -> List[List[DetectionResult]]:
        """Perform batch object detection on a sequence of FramePackets.

        Default implementation falls back to sequential detect() calls.
        Optimized detectors may override for true hardware-accelerated batch inference.
        """
        return [self.detect(p) for p in packets]

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """Return True if model is loaded and ready for inference."""
        pass

    @property
    @abstractmethod
    def model_info(self) -> Dict[str, Any]:
        """Return metadata describing the detector (name, type, device, version)."""
        pass
