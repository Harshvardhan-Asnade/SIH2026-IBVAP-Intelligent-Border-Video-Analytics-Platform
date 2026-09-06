"""Frame data packet — the internal frame representation for the IBVAP pipeline.

Stream Manager produces FramePackets. Future AI modules consume them.
These two responsibilities must not be mixed.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import numpy as np


@dataclass(frozen=False)
class FramePacket:
    """A single captured video frame with metadata.

    Attributes:
        camera_id: The ID of the camera that produced this frame.
        frame: The raw frame as a numpy array (BGR format from OpenCV).
        timestamp: UTC timestamp when the frame was captured.
        frame_number: Sequential frame counter for this stream session.
        width: Frame width in pixels.
        height: Frame height in pixels.
        source_fps: The source stream's reported FPS (from RTSP metadata).
    """
    camera_id: str
    frame: np.ndarray
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    frame_number: int = 0
    width: int = 0
    height: int = 0
    source_fps: float = 0.0
