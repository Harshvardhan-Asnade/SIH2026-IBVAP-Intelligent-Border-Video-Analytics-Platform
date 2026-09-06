import pytest
import time
import numpy as np
from unittest.mock import MagicMock, patch
from app.services.stream.stream_manager import StreamManager
from app.services.stream.rtsp_reader import RTSPReader
from app.services.stream.frame_packet import FramePacket


class DummyVideoCapture:
    """Mock OpenCV VideoCapture for deterministic unit testing."""
    def __init__(self, opened=True, fail_after=9999):
        self._opened = opened
        self._fail_after = fail_after
        self._count = 0
        self.released = False

    def isOpened(self):
        return self._opened and not self.released

    def read(self):
        if self.released or not self._opened:
            return False, None
        self._count += 1
        if self._count > self._fail_after:
            return False, None
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        # Add some color to make it non-empty
        frame[10:50, 10:50] = [0, 255, 0]
        return True, frame

    def get(self, prop_id):
        # 3: CAP_PROP_FRAME_WIDTH, 4: CAP_PROP_FRAME_HEIGHT, 5: CAP_PROP_FPS
        if prop_id == 3:
            return 1280.0
        elif prop_id == 4:
            return 720.0
        elif prop_id == 5:
            return 25.0
        return 0.0

    def release(self):
        self.released = True


def test_frame_packet_creation():
    """Verify FramePacket dataclass fields."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    packet = FramePacket(
        camera_id="cam-test-1",
        frame=frame,
        frame_number=42,
        width=640,
        height=480,
        source_fps=30.0,
    )
    assert packet.camera_id == "cam-test-1"
    assert packet.frame_number == 42
    assert packet.width == 640
    assert packet.height == 480
    assert packet.source_fps == 30.0
    assert packet.timestamp is not None


@patch("cv2.VideoCapture")
def test_rtsp_reader_lifecycle(mock_cv):
    """Verify RTSPReader start, frame read, metrics, and stop."""
    mock_cv.return_value = DummyVideoCapture()

    reader = RTSPReader(
        camera_id="cam-001",
        rtsp_url="rtsp://localhost:8554/bop01",
        reconnect_initial_delay=0.1,
    )
    reader.start()
    time.sleep(0.2)  # Allow thread to read a few frames

    assert reader.is_alive()
    metrics = reader.get_metrics()
    assert metrics["camera_id"] == "cam-001"
    assert metrics["status"] == "ACTIVE"
    assert metrics["frames_received"] > 0
    assert metrics["resolution"]["width"] == 1280
    assert metrics["resolution"]["height"] == 720
    assert metrics["last_frame_timestamp"] is not None

    frame = reader.get_latest_frame()
    assert frame is not None
    assert frame.width == 1280
    assert frame.height == 720

    reader.stop()
    assert not reader.is_alive()
    metrics_stopped = reader.get_metrics()
    assert metrics_stopped["status"] == "INACTIVE"


@patch("cv2.VideoCapture")
def test_stream_manager_lifecycle(mock_cv):
    """Verify StreamManager start, status, frame fetch, restart, stop, shutdown."""
    mock_cv.return_value = DummyVideoCapture()
    sm = StreamManager()

    # Start stream
    sm.start_stream("cam-1", "rtsp://localhost:8554/bop01")
    time.sleep(0.15)

    assert sm.is_stream_active("cam-1")
    status = sm.get_stream_status("cam-1")
    assert status["camera_id"] == "cam-1"
    assert status["status"] == "ACTIVE"
    assert status["frames_received"] > 0

    # Test duplicate start raises ValueError
    with pytest.raises(ValueError):
        sm.start_stream("cam-1", "rtsp://localhost:8554/bop01")

    # JPEG encoding
    jpeg_bytes = sm.encode_frame_as_jpeg("cam-1")
    assert jpeg_bytes is not None
    assert len(jpeg_bytes) > 0
    assert jpeg_bytes[:2] == b"\xff\xd8"  # JPEG magic bytes

    # Restart stream
    sm.restart_stream("cam-1", "rtsp://localhost:8554/bop01")
    time.sleep(0.1)
    assert sm.is_stream_active("cam-1")

    # Stop stream
    stopped_metrics = sm.stop_stream("cam-1")
    assert stopped_metrics["status"] == "INACTIVE"
    assert not sm.is_stream_active("cam-1")

    # Stop non-existent raises KeyError
    with pytest.raises(KeyError):
        sm.stop_stream("cam-1")


@patch("cv2.VideoCapture")
def test_multi_stream_isolation(mock_cv):
    """Verify one failing stream does not crash or affect other streams."""
    # cam-1 succeeds, cam-2 fails connection
    def side_effect(url, *args, **kwargs):
        if "cam1" in url:
            return DummyVideoCapture(opened=True)
        else:
            return DummyVideoCapture(opened=False)

    mock_cv.side_effect = side_effect
    sm = StreamManager()

    sm.start_stream("cam-1", "rtsp://localhost:8554/cam1")
    sm.start_stream("cam-2", "rtsp://localhost:8554/broken_cam")
    time.sleep(0.2)

    status_1 = sm.get_stream_status("cam-1")
    status_2 = sm.get_stream_status("cam-2")

    assert status_1["status"] == "ACTIVE"
    assert status_1["frames_received"] > 0
    assert status_2["status"] in ("ERROR", "RECONNECTING")

    all_statuses = sm.get_all_stream_status()
    assert len(all_statuses) == 2

    # Clean shutdown
    sm.shutdown()
    assert not sm.is_stream_active("cam-1")
    assert not sm.is_stream_active("cam-2")
