"""YOLO Detector implementation of the BaseDetector interface.

Supports YOLO models (Nano, Small, Medium, Large, XLarge) with configurable device
(CPU, CUDA, MPS), confidence thresholds, class filtering, and automatic CPU fallback.
"""

import os
import logging
from typing import List, Dict, Any, Optional
import numpy as np

from app.services.stream.frame_packet import FramePacket
from app.ai.base import BaseDetector
from app.ai.types import DetectionResult, COCO_CLASS_MAPPING
from app.config import settings

logger = logging.getLogger(__name__)


class YOLODetector(BaseDetector):
    """YOLO object detector for person and vehicle detection."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        device: Optional[str] = None,
        confidence_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        image_size: Optional[int] = None,
        class_filter: Optional[List[int]] = None,
    ):
        self.model_path = model_path or settings.ai_model_path
        self.requested_device = (device or settings.ai_device).lower()
        self.confidence_threshold = confidence_threshold or settings.ai_confidence_threshold
        self.iou_threshold = iou_threshold or settings.ai_iou_threshold
        self.image_size = image_size or settings.ai_image_size
        self.class_filter = class_filter if class_filter is not None else list(COCO_CLASS_MAPPING.keys())

        self._active_device = self._resolve_device(self.requested_device)
        self._model = None
        self._is_loaded = False
        self._load_error: Optional[str] = None

    def _resolve_device(self, requested: str) -> str:
        """Resolve requested device with fallback to CPU if CUDA is unavailable."""
        if requested.startswith("cuda"):
            try:
                import torch
                if torch.cuda.is_available():
                    return requested
                logger.warning("CUDA requested ('%s') but not available. Falling back to CPU.", requested)
            except ImportError:
                logger.warning("PyTorch not available to check CUDA. Falling back to CPU.")
            return "cpu"
        elif requested == "mps":
            try:
                import torch
                if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                    return "mps"
                logger.warning("MPS requested but not available. Falling back to CPU.")
            except ImportError:
                pass
            return "cpu"
        return "cpu"

    def load_model(self) -> None:
        """Load the YOLO model weights into memory."""
        try:
            logger.info(
                "Loading YOLO model from '%s' on device '%s' (conf=%.2f, imgsz=%d)...",
                self.model_path,
                self._active_device,
                self.confidence_threshold,
                self.image_size,
            )
            from ultralytics import YOLO

            # Load model
            self._model = YOLO(self.model_path)
            self._is_loaded = True
            self._load_error = None
            logger.info("YOLO model '%s' loaded successfully on '%s'", self.model_path, self._active_device)

            # Warm-up inference with a blank dummy frame
            dummy = np.zeros((self.image_size, self.image_size, 3), dtype=np.uint8)
            self._model.predict(
                dummy,
                device=self._active_device,
                verbose=False,
                conf=self.confidence_threshold,
            )
            logger.info("YOLO model warm-up completed")
        except Exception as e:
            self._is_loaded = False
            self._load_error = str(e)
            logger.error("Failed to load YOLO model '%s': %s", self.model_path, e, exc_info=True)

    @property
    def is_ready(self) -> bool:
        return self._is_loaded and self._model is not None

    @property
    def model_info(self) -> Dict[str, Any]:
        return {
            "model_name": os.path.basename(self.model_path),
            "model_path": self.model_path,
            "detector_type": "YOLO26",
            "device": self._active_device,
            "requested_device": self.requested_device,
            "confidence_threshold": self.confidence_threshold,
            "iou_threshold": self.iou_threshold,
            "image_size": self.image_size,
            "is_ready": self.is_ready,
            "error": self._load_error,
        }

    def detect(self, packet: FramePacket) -> List[DetectionResult]:
        """Perform detection on a FramePacket.

        Args:
            packet: FramePacket containing image data and metadata.

        Returns:
            List of DetectionResult instances.
        """
        if not self.is_ready:
            logger.warning("Detector not ready, skipping frame for camera %s", packet.camera_id)
            return []

        if packet.frame is None or not isinstance(packet.frame, np.ndarray) or packet.frame.size == 0:
            logger.warning("Invalid or empty frame received for camera %s", packet.camera_id)
            return []

        detections: List[DetectionResult] = []

        try:
            # Perform inference
            results = self._model.predict(
                source=packet.frame,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                imgsz=self.image_size,
                device=self._active_device,
                classes=self.class_filter,
                verbose=False,
            )

            if not results or len(results) == 0:
                return []

            boxes = results[0].boxes
            if boxes is None or len(boxes) == 0:
                return []

            frame_h, frame_w = packet.frame.shape[:2]

            for box in boxes:
                xyxy = box.xyxy[0].cpu().numpy()
                x1, y1, x2, y2 = int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])

                # Clamp bounding box within image boundaries
                x1 = max(0, min(frame_w, x1))
                y1 = max(0, min(frame_h, y1))
                x2 = max(0, min(frame_w, x2))
                y2 = max(0, min(frame_h, y2))

                # Discard zero-area boxes
                if x2 <= x1 or y2 <= y1:
                    continue

                conf = float(box.conf[0].cpu().numpy())
                cls_id = int(box.cls[0].cpu().numpy())
                object_type = COCO_CLASS_MAPPING.get(cls_id, "vehicle" if cls_id in (2, 3, 5, 7) else "unknown")

                detections.append(
                    DetectionResult(
                        camera_id=packet.camera_id,
                        timestamp=packet.timestamp,
                        frame_number=packet.frame_number,
                        object_type=object_type,
                        confidence=conf,
                        bbox=(x1, y1, x2, y2),
                        track_id=None,
                        metadata={"coco_class_id": cls_id},
                    )
                )

            return detections

        except Exception as e:
            logger.error(
                "Inference failed for camera %s frame #%d: %s",
                packet.camera_id,
                packet.frame_number,
                e,
                exc_info=True,
            )
            return []

    def detect_batch(self, packets: List[FramePacket]) -> List[List[DetectionResult]]:
        """Perform hardware-accelerated batch inference on a sequence of FramePackets.

        Preserves individual frame timestamps, frame numbers, camera IDs,
        and automatically maps bounding box coordinates back to each frame's original pixel dimensions.
        """
        if not packets:
            return []

        if not self.is_ready:
            logger.warning("Detector not ready, skipping batch of %d frames", len(packets))
            return [[] for _ in packets]

        frames = []
        valid_indices = []
        for idx, packet in enumerate(packets):
            if packet.frame is not None and isinstance(packet.frame, np.ndarray) and packet.frame.size > 0:
                frames.append(packet.frame)
                valid_indices.append(idx)

        all_detections: List[List[DetectionResult]] = [[] for _ in packets]
        if not frames:
            return all_detections

        try:
            results = self._model.predict(
                source=frames,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                imgsz=self.image_size,
                device=self._active_device,
                classes=self.class_filter,
                verbose=False,
            )

            for i, res_idx in enumerate(valid_indices):
                packet = packets[res_idx]
                frame_res = results[i]
                boxes = frame_res.boxes
                if boxes is None or len(boxes) == 0:
                    continue

                frame_h, frame_w = packet.frame.shape[:2]
                detections: List[DetectionResult] = []

                for box in boxes:
                    xyxy = box.xyxy[0].cpu().numpy()
                    x1, y1, x2, y2 = int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])

                    x1 = max(0, min(frame_w, x1))
                    y1 = max(0, min(frame_h, y1))
                    x2 = max(0, min(frame_w, x2))
                    y2 = max(0, min(frame_h, y2))

                    if x2 <= x1 or y2 <= y1:
                        continue

                    conf = float(box.conf[0].cpu().numpy())
                    cls_id = int(box.cls[0].cpu().numpy())
                    object_type = COCO_CLASS_MAPPING.get(cls_id, "vehicle" if cls_id in (2, 3, 5, 7) else "unknown")

                    detections.append(
                        DetectionResult(
                            camera_id=packet.camera_id,
                            timestamp=packet.timestamp,
                            frame_number=packet.frame_number,
                            object_type=object_type,
                            confidence=conf,
                            bbox=(x1, y1, x2, y2),
                            track_id=None,
                            metadata={"coco_class_id": cls_id},
                        )
                    )

                all_detections[res_idx] = detections

            return all_detections

        except Exception as e:
            logger.error("Batch inference failed for %d packets: %s", len(packets), e, exc_info=True)
            return [self.detect(p) for p in packets]
