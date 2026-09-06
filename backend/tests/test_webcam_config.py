"""Unit tests for Mac Webcam configuration, RTSP URL generation, and validation."""

import pytest
from app.models.camera import Camera
from app.schemas.camera import CameraCreate


class WebcamConfig:
    """Helper configuration parser for the host-side Mac webcam publisher."""

    def __init__(
        self,
        device_index: str = "0",
        width: int = 1280,
        height: int = 720,
        fps: int = 15,
        host: str = "127.0.0.1",
        port: int = 8554,
        path: str = "webcam01",
    ):
        if width <= 0 or height <= 0:
            raise ValueError(f"Invalid resolution: {width}x{height}")
        if fps <= 0 or fps > 60:
            raise ValueError(f"Invalid framerate: {fps}")

        self.device_index = str(device_index)
        self.width = width
        self.height = height
        self.fps = fps
        self.host = host
        self.port = port
        self.path = path.strip("/")

    @property
    def publisher_rtsp_url(self) -> str:
        """RTSP URL used by the host-side FFmpeg publisher."""
        return f"rtsp://{self.host}:{self.port}/{self.path}"

    @property
    def backend_rtsp_url(self) -> str:
        """RTSP URL used by the backend container inside Docker."""
        return f"rtsp://mediamtx:{self.port}/{self.path}"


def test_webcam_config_defaults():
    """Verify default webcam configuration values and URL generation."""
    config = WebcamConfig()
    assert config.device_index == "0"
    assert config.width == 1280
    assert config.height == 720
    assert config.fps == 15
    assert config.publisher_rtsp_url == "rtsp://127.0.0.1:8554/webcam01"
    assert config.backend_rtsp_url == "rtsp://mediamtx:8554/webcam01"


def test_webcam_config_custom_values():
    """Verify custom webcam resolution, port, and path configuration."""
    config = WebcamConfig(
        device_index="1",
        width=640,
        height=480,
        fps=30,
        host="localhost",
        port=8554,
        path="custom_webcam",
    )
    assert config.device_index == "1"
    assert config.width == 640
    assert config.height == 480
    assert config.fps == 30
    assert config.publisher_rtsp_url == "rtsp://localhost:8554/custom_webcam"
    assert config.backend_rtsp_url == "rtsp://mediamtx:8554/custom_webcam"


def test_webcam_config_validation_errors():
    """Verify validation errors for invalid resolutions or framerates."""
    with pytest.raises(ValueError, match="Invalid resolution"):
        WebcamConfig(width=0, height=720)

    with pytest.raises(ValueError, match="Invalid framerate"):
        WebcamConfig(fps=120)


def test_webcam_camera_model_compatibility():
    """Verify standard Camera model and schema handle webcam RTSP URLs correctly."""
    webcam_url = "rtsp://mediamtx:8554/webcam01"

    camera_in = CameraCreate(
        name="BOP-03 Mac Webcam Live",
        rtsp_url=webcam_url,
        location_description="Command Post Laptop Webcam",
        camera_type="WEBCAM",
    )
    assert camera_in.name == "BOP-03 Mac Webcam Live"
    assert camera_in.rtsp_url == webcam_url

    camera = Camera(
        id="cam-webcam-01",
        name=camera_in.name,
        rtsp_url=camera_in.rtsp_url,
        location_description=camera_in.location_description,
        camera_type=camera_in.camera_type,
        status="INACTIVE",
        active=True,
    )
    assert camera.status == "INACTIVE"
    assert camera.active is True
    assert camera.rtsp_url == webcam_url
