from typing import Optional, List
from pydantic import BaseModel, Field


class Resolution(BaseModel):
    width: int = 0
    height: int = 0


class StreamStatusResponse(BaseModel):
    camera_id: str
    status: str = "INACTIVE"
    fps: float = 0.0
    frames_received: int = 0
    resolution: Resolution = Field(default_factory=Resolution)
    last_frame_timestamp: Optional[str] = None
    reconnect_count: int = 0
    error_message: Optional[str] = None
    uptime_seconds: float = 0.0


class StreamActionResponse(BaseModel):
    camera_id: str
    status: str
    message: str


class AllStreamsStatusResponse(BaseModel):
    active_streams: int
    streams: List[StreamStatusResponse]
