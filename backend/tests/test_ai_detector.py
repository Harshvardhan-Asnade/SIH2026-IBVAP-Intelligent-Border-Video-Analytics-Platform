import pytest
import numpy as np
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app.services.stream.frame_packet import FramePacket
from app.ai.types import DetectionResult, DetectionBatch, COCO_CLASS_MAPPING
from app.ai.yolo_detector import YOLODetector
from app.ai.overlay import draw_detections_on_frame


class MockYOLOResultBox:
    """Mock YOLO prediction box."""
    def __init__(self, xyxy, conf, cls):
        self.xyxy = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(xyxy)))]
        self.conf = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(conf)))]
        self.cls = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(cls)))]


class MockYOLOResult:
    """Mock YOLO prediction output."""
    def __init__(self, boxes):
        self.boxes = boxes


def test_detection_result_structure():
    """Verify DetectionResult dataclass format and dictionary serialization."""
    now = datetime.now(timezone.utc)
    det = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=100,
        object_type="person",
        confidence=0.9452,
        bbox=(50, 60, 200, 350),
        track_id=None,
        metadata={"coco_class_id": 0},
    )

    assert det.camera_id == "cam-001"
    assert det.object_type == "person"
    assert det.confidence == 0.9452
    assert det.bbox == (50, 60, 200, 350)
    assert det.track_id is None

    d = det.to_dict()
    assert d["camera_id"] == "cam-001"
    assert d["object_type"] == "person"
    assert d["confidence"] == 0.9452
    assert d["bbox"] == [50, 60, 200, 350]
    assert d["track_id"] is None
    assert d["frame_number"] == 100


def test_detection_batch_structure():
    """Verify DetectionBatch structure and dictionary serialization."""
    now = datetime.now(timezone.utc)
    det1 = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=10,
        object_type="person",
        confidence=0.92,
        bbox=(10, 20, 100, 200),
    )
    det2 = DetectionResult(
        camera_id="cam-001",
        timestamp=now,
        frame_number=10,
        object_type="car",
        confidence=0.88,
        bbox=(200, 150, 500, 400),
    )

    batch = DetectionBatch(
        camera_id="cam-001",
        frame_number=10,
        timestamp=now,
        detections=[det1, det2],
        inference_time_ms=23.5,
    )

    assert len(batch.detections) == 2
    d = batch.to_dict()
    assert len(d["detections"]) == 2
    assert d["inference_time_ms"] == 23.5


def test_yolo_detector_device_fallback():
    """Verify detector falls back to CPU when CUDA is requested but not present."""
    with patch("torch.cuda.is_available", return_value=False):
        detector = YOLODetector(model_path="yolo26n.pt", device="cuda:0")
        assert detector._active_device == "cpu"
        assert detector.requested_device == "cuda:0"


@patch("ultralytics.YOLO")
def test_yolo_detector_predict(mock_yolo_class):
    """Verify YOLODetector processes FramePacket and returns standard DetectionResult objects."""
    # Setup mock YOLO model
    mock_model = MagicMock()
    mock_yolo_class.return_value = mock_model

    # Mock predictions: 1 person, 1 car
    box1 = MockYOLOResultBox([100, 50, 250, 400], 0.95, 0)  # person
    box2 = MockYOLOResultBox([300, 200, 600, 500], 0.89, 2)  # car
    mock_result = MockYOLOResult([box1, box2])
    mock_model.predict.return_value = [mock_result]

    detector = YOLODetector(model_path="yolo26n.pt", confidence_threshold=0.40)
    detector.load_model()
    assert detector.is_ready

    # Create synthetic test frame packet
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    packet = FramePacket(
        camera_id="cam-bop01",
        frame=frame,
        frame_number=42,
        width=1280,
        height=720,
    )

    detections = detector.detect(packet)

    assert len(detections) == 2
    assert detections[0].object_type == "person"
    assert detections[0].confidence == pytest.approx(0.95, 0.01)
    assert detections[0].bbox == (100, 50, 250, 400)
    assert detections[0].camera_id == "cam-bop01"
    assert detections[0].frame_number == 42

    assert detections[1].object_type == "car"
    assert detections[1].confidence == pytest.approx(0.89, 0.01)
    assert detections[1].bbox == (300, 200, 600, 500)


def test_yolo_detector_handles_invalid_frame():
    """Verify detector handles empty/invalid frames gracefully without crashing."""
    detector = YOLODetector()
    detector._is_loaded = True
    detector._model = MagicMock()

    # None frame
    packet_none = FramePacket(camera_id="cam-1", frame=None)
    assert detector.detect(packet_none) == []

    # Empty frame array
    packet_empty = FramePacket(camera_id="cam-1", frame=np.array([]))
    assert detector.detect(packet_empty) == []


def test_draw_detections_overlay():
    """Verify HUD bounding box overlay draws correctly on numpy frame."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    now = datetime.now(timezone.utc)
    detections = [
        DetectionResult(
            camera_id="cam-1",
            timestamp=now,
            frame_number=1,
            object_type="person",
            confidence=0.92,
            bbox=(50, 50, 150, 300),
        ),
        DetectionResult(
            camera_id="cam-1",
            timestamp=now,
            frame_number=1,
            object_type="car",
            confidence=0.85,
            bbox=(200, 100, 450, 350),
        ),
    ]

    annotated = draw_detections_on_frame(frame, detections)
    assert annotated is not None
    assert annotated.shape == frame.shape
    # Frame should have non-zero pixel values where boxes were rendered
    assert np.count_nonzero(annotated) > 0
