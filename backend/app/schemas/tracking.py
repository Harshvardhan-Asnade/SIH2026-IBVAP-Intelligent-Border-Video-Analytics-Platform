"""Pydantic schemas for Multi-Object Tracking APIs."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class TrackResponse(BaseModel):
    """Schema representing an individual tracked object."""
    camera_id: str
    track_id: int
    object_type: str
    confidence: float
    bbox: List[int]
    timestamp: str
    frame_number: int
    age: int
    time_since_update: int
    trajectory: List[List[int]]
    state: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RecentTracksResponse(BaseModel):
    """Schema for querying recent tracked objects."""
    total: int
    items: List[TrackResponse]


class CameraTrackingStatusResponse(BaseModel):
    """Tracking performance and track count metrics for a single camera stream."""
    camera_id: str
    tracker_type: str = "ByteTrack"
    active_tracks: int = 0
    total_tracks_created: int = 0
    tracks_expired: int = 0
    average_track_age: float = 0.0
    detections_processed: int = 0
    tracking_fps: float = 0.0
    avg_latency_ms: float = 0.0
    last_update_timestamp: Optional[str] = None


class AllTrackingStatusResponse(BaseModel):
    """Aggregate tracking metrics across all cameras."""
    tracker_type: str
    active_tracks_total: int
    total_tracks_created: int
    active_camera_trackers: int
    cameras: List[CameraTrackingStatusResponse]
