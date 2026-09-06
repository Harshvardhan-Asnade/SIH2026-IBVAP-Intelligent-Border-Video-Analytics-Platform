"""AI Perception Service orchestrator.

Coordinates object detection across multiple camera streams, manages worker lifecycles,
stores in-memory detection buffers, and provides API interfaces for AI status and recent detections.
"""

import os
import cv2
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

from app.config import settings
from app.services.stream.frame_packet import FramePacket
from app.services.stream.stream_manager import stream_manager
from app.ai.base import BaseDetector
from app.ai.yolo_detector import YOLODetector
from app.ai.worker import AIWorker
from app.ai.types import DetectionResult

logger = logging.getLogger(__name__)


class AIService:
    """Singleton service managing AI perception and per-camera inference workers."""

    def __init__(self, detector: Optional[BaseDetector] = None):
        self.detector: BaseDetector = detector or YOLODetector()
        self._workers: Dict[str, AIWorker] = {}
        self._is_initialized = False
        logger.info("AIService instantiated")

    def initialize(self) -> None:
        """Initialize the AI engine, load model, and attach frame ingestion listener."""
        if self._is_initialized:
            return

        logger.info("Initializing AIService...")
        try:
            self.detector.load_model()
        except Exception as e:
            logger.error("Failed to initialize AI detector: %s", e, exc_info=True)

        # Register frame callback with Stream Manager
        stream_manager.register_frame_callback(self.feed_frame)
        self._is_initialized = True
        logger.info("AIService initialized successfully")

    def feed_frame(self, packet: FramePacket) -> None:
        """Receive a FramePacket from Stream Manager and forward to the active AI worker."""
        if packet.camera_id in self._workers:
            worker = self._workers[packet.camera_id]
            worker.push_frame(packet)

    def start_camera_ai(self, camera_id: str) -> Dict[str, Any]:
        """Start AI detection worker for a specific camera.

        Args:
            camera_id: Camera identifier.

        Returns:
            Worker metrics dictionary.

        Raises:
            ValueError: If AI worker is already running for this camera.
            RuntimeError: If detector model is not ready.
        """
        if not self.detector.is_ready:
            raise RuntimeError(f"AI Detector is not ready. Status: {self.detector.model_info}")

        if camera_id in self._workers:
            worker = self._workers[camera_id]
            if worker.is_alive():
                raise ValueError(f"AI detection is already active for camera '{camera_id}'")
            del self._workers[camera_id]

        worker = AIWorker(
            camera_id=camera_id,
            detector=self.detector,
            inference_interval=settings.ai_inference_interval,
        )
        worker.start()
        self._workers[camera_id] = worker
        logger.info("AI detection started for camera %s", camera_id)
        return worker.get_metrics()

    def stop_camera_ai(self, camera_id: str) -> Dict[str, Any]:
        """Stop AI detection worker for a specific camera.

        Args:
            camera_id: Camera identifier.

        Returns:
            Worker metrics dictionary.

        Raises:
            KeyError: If no AI worker is running for this camera.
        """
        if camera_id not in self._workers:
            raise KeyError(f"No active AI worker found for camera '{camera_id}'")

        worker = self._workers.pop(camera_id)
        worker.stop()
        logger.info("AI detection stopped for camera %s", camera_id)
        return worker.get_metrics()

    def get_status(self) -> Dict[str, Any]:
        """Return overall AI engine status and aggregate metrics."""
        model_info = self.detector.model_info
        status = "READY" if self.detector.is_ready else ("ERROR" if model_info.get("error") else "UNINITIALIZED")

        model_path_str = str(getattr(self.detector, "model_path", "")).lower()
        if "yolo26m" in model_path_str:
            model_name = "YOLO26M"
            active_profile = "FORENSIC_HIGH_ACCURACY"
            profile_display_name = "Forensic / High Accuracy"
        else:
            model_name = "YOLO26S"
            active_profile = "LIVE_SURVEILLANCE"
            profile_display_name = "Live Surveillance"

        total_inferred = sum(w.get_metrics().get("frames_inferred", 0) for w in self._workers.values())
        total_detections = sum(w.get_metrics().get("detections_count", 0) for w in self._workers.values())

        return {
            "status": status,
            "model_name": model_name,
            "model_file": os.path.basename(getattr(self.detector, "model_path", "yolo26s.pt")),
            "active_profile": active_profile,
            "profile_display_name": profile_display_name,
            "detector_type": model_info.get("detector_type", "YOLO26"),
            "device": model_info.get("device", "cpu"),
            "confidence_threshold": model_info.get("confidence_threshold", settings.ai_confidence_threshold),
            "active_workers": len(self._workers),
            "total_frames_inferred": total_inferred,
            "total_detections_count": total_detections,
            "error_message": model_info.get("error"),
        }

    def get_camera_ai_status(self, camera_id: str) -> Dict[str, Any]:
        """Get AI status and metrics for a specific camera."""
        if camera_id in self._workers:
            return self._workers[camera_id].get_metrics()
        return {
            "camera_id": camera_id,
            "ai_status": "INACTIVE",
            "frames_received": 0,
            "frames_inferred": 0,
            "detections_count": 0,
            "inference_fps": 0.0,
            "avg_latency_ms": 0.0,
            "last_inference_timestamp": None,
            "error_message": None,
            "uptime_seconds": 0.0,
        }

    def is_ai_active(self, camera_id: str) -> bool:
        """Check if AI is actively processing frames for a camera."""
        if camera_id not in self._workers:
            return False
        return self._workers[camera_id].is_alive()

    def get_recent_detections(
        self,
        camera_id: Optional[str] = None,
        object_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Query recent detections across workers with optional filters."""
        all_detections: List[DetectionResult] = []

        if camera_id:
            if camera_id in self._workers:
                all_detections.extend(self._workers[camera_id].get_recent_detections())
        else:
            for worker in self._workers.values():
                all_detections.extend(worker.get_recent_detections())

        # Filter by object_type if requested
        if object_type:
            target_type = object_type.lower().strip()
            all_detections = [d for d in all_detections if d.object_type.lower() == target_type]

        # Sort descending by timestamp
        all_detections.sort(key=lambda d: d.timestamp, reverse=True)

        return [d.to_dict() for d in all_detections[:limit]]

    def get_tracking_status(self) -> Dict[str, Any]:
        """Get aggregate tracking status and metrics across all active cameras."""
        total_active_tracks = 0
        total_created = 0
        camera_statuses = []

        for cid, worker in self._workers.items():
            metrics = worker.get_tracking_metrics()
            total_active_tracks += metrics.get("active_tracks", 0)
            total_created += metrics.get("total_tracks_created", 0)
            camera_statuses.append(metrics)

        return {
            "tracker_type": settings.tracker_type,
            "active_tracks_total": total_active_tracks,
            "total_tracks_created": total_created,
            "active_camera_trackers": len(self._workers),
            "cameras": camera_statuses,
        }

    def get_camera_tracking_status(self, camera_id: str) -> Dict[str, Any]:
        """Get tracking metrics for a specific camera."""
        if camera_id in self._workers:
            return self._workers[camera_id].get_tracking_metrics()
        return {
            "camera_id": camera_id,
            "tracker_type": settings.tracker_type,
            "active_tracks": 0,
            "total_tracks_created": 0,
            "tracks_expired": 0,
            "average_track_age": 0.0,
            "detections_processed": 0,
            "tracking_fps": 0.0,
            "avg_latency_ms": 0.0,
            "last_update_timestamp": None,
        }

    def get_recent_tracks(
        self,
        camera_id: Optional[str] = None,
        object_type: Optional[str] = None,
        track_id: Optional[int] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Query recent tracks across workers with optional filters."""
        all_tracks: List[Any] = []

        if camera_id:
            if camera_id in self._workers:
                all_tracks.extend(self._workers[camera_id].get_recent_tracks())
        else:
            for worker in self._workers.values():
                all_tracks.extend(worker.get_recent_tracks())

        # Filter by object_type
        if object_type:
            target_type = object_type.lower().strip()
            all_tracks = [t for t in all_tracks if t.object_type.lower() == target_type]

        # Filter by track_id
        if track_id is not None:
            all_tracks = [t for t in all_tracks if t.track_id == track_id]

        # Sort descending by timestamp
        all_tracks.sort(key=lambda t: t.timestamp, reverse=True)

        return [t.to_dict() for t in all_tracks[:limit]]

    def get_annotated_frame_jpeg(self, camera_id: str) -> Optional[bytes]:
        """Get the latest frame with bounding boxes and trajectories rendered as JPEG bytes."""
        if camera_id not in self._workers:
            return None

        annotated = self._workers[camera_id].get_annotated_frame()
        if annotated is None:
            return None

        success, buffer = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not success:
            return None
        return buffer.tobytes()

    def shutdown(self) -> None:
        """Gracefully stop all AI workers on application exit."""
        logger.info("AIService shutting down, stopping %d workers...", len(self._workers))
        for camera_id in list(self._workers.keys()):
            try:
                worker = self._workers.pop(camera_id)
                worker.stop()
            except Exception as e:
                logger.error("Error stopping AI worker for camera %s: %s", camera_id, e)
        logger.info("AIService shutdown complete")


# Module-level singleton
ai_service = AIService()
