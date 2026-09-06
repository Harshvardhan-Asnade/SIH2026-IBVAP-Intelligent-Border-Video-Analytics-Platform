"""RTSP Reader — connects to an RTSP URL and reads frames in a dedicated thread.

Each RTSPReader instance manages:
- OpenCV VideoCapture connection to an RTSP source
- Frame reading loop in a background thread
- Real FPS calculation via sliding window
- Exponential backoff reconnection on failure
- Thread-safe latest-frame storage
- Structured metrics for stream health monitoring

The reader never logs RTSP passwords.
"""

import cv2
import time
import logging
import threading
import numpy as np
from datetime import datetime, timezone
from typing import Optional, Tuple, Any
from app.services.stream.frame_packet import FramePacket
from app.services.camera_service import redact_rtsp_url

logger = logging.getLogger(__name__)


class StreamMetrics:
    """In-memory metrics for a single stream."""

    def __init__(self, camera_id: str):
        self.camera_id = camera_id
        self.status: str = "INACTIVE"
        self.frames_received: int = 0
        self.fps: float = 0.0
        self.last_frame_timestamp: Optional[datetime] = None
        self.width: int = 0
        self.height: int = 0
        self.reconnect_count: int = 0
        self.error_message: Optional[str] = None
        self.started_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        uptime = 0.0
        if self.started_at and self.status in ("ACTIVE", "RECONNECTING", "STARTING"):
            uptime = (datetime.now(timezone.utc) - self.started_at).total_seconds()
        return {
            "camera_id": self.camera_id,
            "status": self.status,
            "fps": round(self.fps, 1),
            "frames_received": self.frames_received,
            "resolution": {"width": self.width, "height": self.height},
            "last_frame_timestamp": self.last_frame_timestamp.isoformat() if self.last_frame_timestamp else None,
            "reconnect_count": self.reconnect_count,
            "error_message": self.error_message,
            "uptime_seconds": round(uptime, 1),
        }


class RTSPReader:
    """Threaded RTSP frame reader with reconnection and metrics.

    Usage:
        reader = RTSPReader("cam-001", "rtsp://host:554/stream")
        reader.start()
        ...
        frame_packet = reader.get_latest_frame()
        metrics = reader.get_metrics()
        ...
        reader.stop()
    """

    FPS_WINDOW_SIZE = 30  # Number of frames for FPS sliding window

    def __init__(
        self,
        camera_id: str,
        rtsp_url: str,
        reconnect_initial_delay: float = 1.0,
        reconnect_max_delay: float = 30.0,
        frame_callback: Optional[Any] = None,
    ):
        self.camera_id = camera_id
        self.rtsp_url = rtsp_url
        self._redacted_url = redact_rtsp_url(rtsp_url)
        self._reconnect_initial_delay = reconnect_initial_delay
        self._reconnect_max_delay = reconnect_max_delay
        self._frame_callback = frame_callback

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_frame: Optional[FramePacket] = None
        self._metrics = StreamMetrics(camera_id)
        self._capture: Optional[cv2.VideoCapture] = None

        # FPS calculation sliding window
        self._frame_timestamps: list = []

    def start(self):
        """Start the RTSP reading thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("Stream %s already running", self.camera_id)
            return

        self._stop_event.clear()
        self._metrics = StreamMetrics(self.camera_id)
        self._metrics.status = "STARTING"
        self._metrics.started_at = datetime.now(timezone.utc)
        self._frame_timestamps = []

        self._thread = threading.Thread(
            target=self._run,
            name=f"rtsp-reader-{self.camera_id}",
            daemon=True,
        )
        self._thread.start()
        logger.info("Stream %s starting, url=%s", self.camera_id, self._redacted_url)

    def stop(self):
        """Stop the RTSP reading thread and release resources."""
        if not self._thread:
            return

        logger.info("Stopping stream %s", self.camera_id)
        self._metrics.status = "STOPPING"
        self._stop_event.set()

        if self._thread.is_alive():
            self._thread.join(timeout=5.0)

        self._release_capture()
        with self._lock:
            self._latest_frame = None
        self._metrics.status = "INACTIVE"
        self._metrics.error_message = None
        logger.info("Stream %s stopped", self.camera_id)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def get_latest_frame(self) -> Optional[FramePacket]:
        """Get the most recently captured frame (thread-safe)."""
        with self._lock:
            return self._latest_frame

    def get_metrics(self) -> dict:
        """Get current stream metrics as a dictionary."""
        return self._metrics.to_dict()

    def _release_capture(self):
        """Release the OpenCV capture resource."""
        if self._capture is not None:
            try:
                self._capture.release()
            except Exception:
                pass
            self._capture = None

    def _connect(self) -> bool:
        """Attempt to connect to the RTSP stream."""
        self._release_capture()
        logger.info("Connecting to RTSP stream %s url=%s", self.camera_id, self._redacted_url)

        cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            logger.error("Failed to open RTSP stream %s url=%s", self.camera_id, self._redacted_url)
            return False

        # Read source FPS from metadata
        source_fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        self._capture = cap
        self._metrics.width = width
        self._metrics.height = height

        logger.info(
            "Connected to RTSP stream %s, resolution=%dx%d, source_fps=%.1f",
            self.camera_id, width, height, source_fps,
        )
        return True

    def _calculate_fps(self) -> float:
        """Calculate actual FPS from the sliding window of frame timestamps."""
        if len(self._frame_timestamps) < 2:
            return 0.0
        elapsed = self._frame_timestamps[-1] - self._frame_timestamps[0]
        if elapsed <= 0:
            return 0.0
        return (len(self._frame_timestamps) - 1) / elapsed

    def _run(self):
        """Main reading loop running in a background thread."""
        retry_delay = self._reconnect_initial_delay

        while not self._stop_event.is_set():
            # Attempt connection
            if not self._connect():
                self._metrics.status = "RECONNECTING" if self._metrics.frames_received > 0 else "ERROR"
                self._metrics.error_message = f"Failed to connect to {self._redacted_url}"
                self._metrics.reconnect_count += 1
                if self._metrics.reconnect_count == 3:
                    self._dispatch_health_alert("CAMERA_OFFLINE", f"Camera stream {self.camera_id} is unreachable or offline")
                logger.warning(
                    "Stream %s reconnect attempt %d, waiting %.1fs",
                    self.camera_id, self._metrics.reconnect_count, retry_delay,
                )
                if self._stop_event.wait(retry_delay):
                    break
                retry_delay = min(retry_delay * 2, self._reconnect_max_delay)
                continue

            # Connection succeeded — reset backoff, enter ACTIVE
            retry_delay = self._reconnect_initial_delay
            self._metrics.status = "ACTIVE"
            self._metrics.error_message = None

            # Frame reading loop
            source_fps = self._capture.get(cv2.CAP_PROP_FPS) if self._capture else 0.0

            while not self._stop_event.is_set():
                try:
                    ret, frame = self._capture.read()
                except Exception as e:
                    logger.error("Frame read exception on stream %s: %s", self.camera_id, e)
                    ret = False
                    frame = None

                if not ret or frame is None:
                    logger.warning("Frame read failed on stream %s, reconnecting...", self.camera_id)
                    self._metrics.status = "RECONNECTING"
                    self._metrics.error_message = "Frame read failure"
                    self._metrics.reconnect_count += 1
                    if self._metrics.reconnect_count == 3:
                        self._dispatch_health_alert("CAMERA_OFFLINE", f"Camera {self.camera_id} frame feed interrupted")
                    self._release_capture()
                    if self._stop_event.wait(retry_delay):
                        break
                    retry_delay = min(retry_delay * 2, self._reconnect_max_delay)
                    break  # Break inner loop to reconnect in outer loop

                # Successful frame
                now = datetime.now(timezone.utc)
                h, w = frame.shape[:2]
                self._metrics.frames_received += 1
                self._metrics.last_frame_timestamp = now
                self._metrics.width = w
                self._metrics.height = h
                self._metrics.status = "ACTIVE"
                self._metrics.error_message = None

                # FPS sliding window
                now_mono = time.monotonic()
                self._frame_timestamps.append(now_mono)
                if len(self._frame_timestamps) > self.FPS_WINDOW_SIZE:
                    self._frame_timestamps = self._frame_timestamps[-self.FPS_WINDOW_SIZE:]
                self._metrics.fps = self._calculate_fps()

                # Store latest frame
                packet = FramePacket(
                    camera_id=self.camera_id,
                    frame=frame,
                    timestamp=now,
                    frame_number=self._metrics.frames_received,
                    width=w,
                    height=h,
                    source_fps=source_fps,
                )
                with self._lock:
                    self._latest_frame = packet

                if self._frame_callback is not None:
                    try:
                        self._frame_callback(packet)
                    except Exception as cb_err:
                        logger.error("Error in frame_callback for camera %s: %s", self.camera_id, cb_err)

        # Cleanup on exit
        self._release_capture()
        logger.info("RTSP reader thread for %s exited", self.camera_id)

    def _dispatch_health_alert(self, event_type: str, message: str) -> None:
        """Asynchronously dispatch camera health event to EventService and WebSocket channels."""
        import threading
        def _run():
            import asyncio
            from app.services.event_service import event_service
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(
                    event_service.record_system_event(
                        event_type=event_type,
                        camera_id=self.camera_id,
                        description=message,
                        extra_data={"reconnect_count": self._metrics.reconnect_count},
                    )
                )
                loop.close()
            except Exception as e:
                logger.debug("Failed to record camera health event: %s", e)
        threading.Thread(target=_run, daemon=True).start()
