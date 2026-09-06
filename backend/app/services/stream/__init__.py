"""Stream module — RTSP stream ingestion for IBVAP.

Exports:
    StreamManager: Manages all active camera streams.
    RTSPReader: Threaded RTSP frame reader.
    FramePacket: Internal frame data representation.
"""

from app.services.stream.stream_manager import StreamManager, stream_manager
from app.services.stream.rtsp_reader import RTSPReader
from app.services.stream.frame_packet import FramePacket

__all__ = ["StreamManager", "stream_manager", "RTSPReader", "FramePacket"]
