"""Stream Manager — manages active camera streams.

The StreamManager is a singleton that:
- Maintains a registry of active RTSPReader instances
- Integrates with the Camera model from Phase 1 (retrieves RTSP URLs)
- Exposes start/stop/restart/status operations
- Handles graceful shutdown of all streams on app exit

Architecture:
    Camera Management → Stream Manager → RTSP Reader → Frame Queue → Future AI Pipeline
"""

import cv2
import logging
from typing import Dict, Optional, List, Any
from datetime import datetime, timezone
from app.services.stream.rtsp_reader import RTSPReader
from app.services.stream.frame_packet import FramePacket
from app.config import settings

logger = logging.getLogger(__name__)


class StreamManager:
    """Manages all active camera streams."""

    def __init__(self):
        self._streams: Dict[str, RTSPReader] = {}
        self._frame_callbacks: List[Any] = []
        logger.info("StreamManager initialized")

    def register_frame_callback(self, callback: Any) -> None:
        """Register a callback to receive every captured FramePacket."""
        if callback not in self._frame_callbacks:
            self._frame_callbacks.append(callback)

    def unregister_frame_callback(self, callback: Any) -> None:
        """Unregister a previously registered frame callback."""
        if callback in self._frame_callbacks:
            self._frame_callbacks.remove(callback)

    def _dispatch_frame(self, packet: FramePacket) -> None:
        """Dispatch a FramePacket to all registered listeners."""
        for cb in self._frame_callbacks:
            try:
                cb(packet)
            except Exception as e:
                logger.error("Error dispatching frame callback: %s", e)

    def start_stream(self, camera_id: str, rtsp_url: str) -> dict:
        """Start a stream for the given camera.

        Args:
            camera_id: The camera ID (from the Camera model).
            rtsp_url: The RTSP URL to connect to.

        Returns:
            Stream status dict.

        Raises:
            ValueError: If the stream is already running.
        """
        if camera_id in self._streams:
            reader = self._streams[camera_id]
            if reader.is_alive():
                raise ValueError(f"Stream for camera {camera_id} is already running")
            # Dead reader in registry — clean it up
            del self._streams[camera_id]

        reader = RTSPReader(
            camera_id=camera_id,
            rtsp_url=rtsp_url,
            reconnect_initial_delay=settings.rtsp_reconnect_initial_delay,
            reconnect_max_delay=settings.rtsp_reconnect_max_delay,
            frame_callback=self._dispatch_frame,
        )
        reader.start()
        self._streams[camera_id] = reader
        logger.info("Stream started for camera %s", camera_id)
        return reader.get_metrics()

    def stop_stream(self, camera_id: str) -> dict:
        """Stop a stream for the given camera.

        Args:
            camera_id: The camera ID.

        Returns:
            Stream status dict.

        Raises:
            KeyError: If no stream is registered for this camera.
        """
        if camera_id not in self._streams:
            raise KeyError(f"No active stream for camera {camera_id}")

        reader = self._streams.pop(camera_id)
        reader.stop()
        logger.info("Stream stopped for camera %s", camera_id)
        return reader.get_metrics()

    def restart_stream(self, camera_id: str, rtsp_url: str) -> dict:
        """Restart a stream for the given camera.

        Args:
            camera_id: The camera ID.
            rtsp_url: The RTSP URL to connect to.

        Returns:
            Stream status dict.
        """
        if camera_id in self._streams:
            reader = self._streams.pop(camera_id)
            reader.stop()

        return self.start_stream(camera_id, rtsp_url)

    def get_stream_status(self, camera_id: str) -> dict:
        """Get the status of a specific stream.

        Args:
            camera_id: The camera ID.

        Returns:
            Stream status dict.

        Raises:
            KeyError: If no stream is registered for this camera.
        """
        if camera_id not in self._streams:
            raise KeyError(f"No active stream for camera {camera_id}")

        return self._streams[camera_id].get_metrics()

    def get_all_stream_status(self) -> List[dict]:
        """Get the status of all registered streams.

        Returns:
            List of stream status dicts.
        """
        return [reader.get_metrics() for reader in self._streams.values()]

    def get_latest_frame(self, camera_id: str) -> Optional[FramePacket]:
        """Get the latest captured frame for a camera.

        Args:
            camera_id: The camera ID.

        Returns:
            FramePacket or None if no frame is available.

        Raises:
            KeyError: If no stream is registered for this camera.
        """
        if camera_id not in self._streams:
            raise KeyError(f"No active stream for camera {camera_id}")

        return self._streams[camera_id].get_latest_frame()

    def is_stream_active(self, camera_id: str) -> bool:
        """Check if a stream is currently active."""
        if camera_id not in self._streams:
            return False
        return self._streams[camera_id].is_alive()

    def shutdown(self):
        """Gracefully stop all active streams. Called on application shutdown."""
        logger.info("StreamManager shutting down, stopping %d streams...", len(self._streams))
        for camera_id in list(self._streams.keys()):
            try:
                reader = self._streams.pop(camera_id)
                reader.stop()
                logger.info("Stopped stream for camera %s", camera_id)
            except Exception as e:
                logger.error("Error stopping stream for camera %s: %s", camera_id, e)
        logger.info("StreamManager shutdown complete")

    def encode_frame_as_jpeg(self, camera_id: str) -> Optional[bytes]:
        """Encode the latest frame for a camera as JPEG bytes.

        Args:
            camera_id: The camera ID.

        Returns:
            JPEG bytes or None if no frame is available.

        Raises:
            KeyError: If no stream is registered for this camera.
        """
        packet = self.get_latest_frame(camera_id)
        if packet is None:
            return None

        success, buffer = cv2.imencode(".jpg", packet.frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not success:
            return None
        return buffer.tobytes()


# Module-level singleton
stream_manager = StreamManager()
