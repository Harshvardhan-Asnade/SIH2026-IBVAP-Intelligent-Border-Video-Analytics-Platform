import pytest
import time
import numpy as np
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.services.stream.frame_packet import FramePacket
from app.ai.base import BaseDetector
from app.ai.types import DetectionResult
from app.ai.worker import AIWorker
from app.ai.service import AIService


class DummyDetector(BaseDetector):
    """Deterministic dummy detector for AIWorker unit testing."""
    def __init__(self, should_fail=False):
        self.should_fail = should_fail
        self._ready = True

    def load_model(self):
        self._ready = True

    @property
    def is_ready(self) -> bool:
        return self._ready

    @property
    def model_info(self) -> dict:
        return {
            "model_name": "dummy.pt",
            "detector_type": "Dummy",
            "device": "cpu",
            "confidence_threshold": 0.4,
            "is_ready": True,
            "error": None,
        }

    def detect(self, packet: FramePacket):
        if self.should_fail:
            raise RuntimeError("Inference hardware failure simulation")

        # Return a simulated person detection
        return [
            DetectionResult(
                camera_id=packet.camera_id,
                timestamp=packet.timestamp,
                frame_number=packet.frame_number,
                object_type="person",
                confidence=0.91,
                bbox=(50, 50, 150, 300),
            )
        ]


def test_ai_worker_lifecycle():
    """Verify AIWorker starts, consumes frames, computes metrics, and stops."""
    detector = DummyDetector()
    worker = AIWorker(camera_id="cam-001", detector=detector, inference_interval=1)

    worker.start()
    assert worker.is_alive()

    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Push frames
    for i in range(1, 6):
        packet = FramePacket(
            camera_id="cam-001",
            frame=frame,
            frame_number=i,
            width=640,
            height=480,
        )
        worker.push_frame(packet)

    time.sleep(0.15)  # Allow worker thread to process

    metrics = worker.get_metrics()
    assert metrics["camera_id"] == "cam-001"
    assert metrics["ai_status"] == "ACTIVE"
    assert metrics["frames_received"] == 5
    assert metrics["frames_inferred"] > 0
    assert metrics["detections_count"] > 0

    latest = worker.get_latest_detections()
    assert len(latest) == 1
    assert latest[0].object_type == "person"

    recent = worker.get_recent_detections()
    assert len(recent) > 0

    annotated = worker.get_annotated_frame()
    assert annotated is not None
    assert annotated.shape == (480, 640, 3)

    worker.stop()
    assert not worker.is_alive()
    assert worker.get_metrics()["ai_status"] == "STOPPED"


def test_ai_worker_interval_skipping():
    """Verify inference interval reduces processed frames accordingly."""
    detector = DummyDetector()
    worker = AIWorker(camera_id="cam-002", detector=detector, inference_interval=3)
    worker.start()

    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Push 6 frames with interval=3
    for i in range(1, 7):
        packet = FramePacket(camera_id="cam-002", frame=frame, frame_number=i)
        worker.push_frame(packet)

    time.sleep(0.1)
    metrics = worker.get_metrics()
    assert metrics["frames_received"] == 6
    # Only frames 3 and 6 should be inferred
    assert metrics["frames_inferred"] == 2

    worker.stop()


def test_multi_camera_ai_isolation():
    """Verify failure in one camera AI worker does not affect other cameras."""
    detector_good = DummyDetector(should_fail=False)
    detector_bad = DummyDetector(should_fail=True)

    worker_good = AIWorker("cam-good", detector=detector_good)
    worker_bad = AIWorker("cam-bad", detector=detector_bad)

    worker_good.start()
    worker_bad.start()

    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    p_good = FramePacket(camera_id="cam-good", frame=frame, frame_number=1)
    p_bad = FramePacket(camera_id="cam-bad", frame=frame, frame_number=1)

    worker_good.push_frame(p_good)
    worker_bad.push_frame(p_bad)

    time.sleep(0.15)

    m_good = worker_good.get_metrics()
    m_bad = worker_bad.get_metrics()

    assert m_good["ai_status"] == "ACTIVE"
    assert m_good["detections_count"] == 1

    assert m_bad["ai_status"] == "ERROR"
    assert m_bad["error_message"] is not None

    worker_good.stop()
    worker_bad.stop()


def test_ai_service_orchestration():
    """Verify AIService starts/stops camera workers, queries status and recent detections."""
    detector = DummyDetector()
    service = AIService(detector=detector)
    service.initialize()

    status = service.get_status()
    assert status["status"] == "READY"
    assert status["active_workers"] == 0

    # Start camera AI
    service.start_camera_ai("cam-100")
    assert service.is_ai_active("cam-100")

    # Duplicate start raises ValueError
    with pytest.raises(ValueError):
        service.start_camera_ai("cam-100")

    # Feed a frame
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    packet = FramePacket(camera_id="cam-100", frame=frame, frame_number=1)
    service.feed_frame(packet)

    time.sleep(0.1)

    cam_status = service.get_camera_ai_status("cam-100")
    assert cam_status["ai_status"] == "ACTIVE"

    recent = service.get_recent_detections(camera_id="cam-100", object_type="person", limit=10)
    assert len(recent) > 0
    assert recent[0]["object_type"] == "person"

    # Frame JPEG encoding
    jpeg = service.get_annotated_frame_jpeg("cam-100")
    assert jpeg is not None
    assert jpeg[:2] == b"\xff\xd8"

    # Stop camera AI
    service.stop_camera_ai("cam-100")
    assert not service.is_ai_active("cam-100")

    service.shutdown()
