"""Pydantic schemas for Video Investigation & Analysis jobs, requests, and results."""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any, Tuple
from pydantic import BaseModel, Field, ConfigDict, field_validator


class VideoAnalysisStatus(str, Enum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class VideoAnalysisConfig(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    detect_person: bool = Field(True, description="Enable YOLO person detection")
    detect_vehicle: bool = Field(True, description="Enable YOLO vehicle detection (car, truck, bus, motorcycle, bicycle)")
    enable_tracking: bool = Field(True, description="Enable ByteTrack multi-object tracking and trajectories")
    enable_zones: bool = Field(True, description="Enable virtual fence spatial rule evaluation")
    confidence_threshold: Optional[float] = Field(0.35, ge=0.05, le=1.0, description="Minimum detection confidence threshold")
    frame_stride: Optional[int] = Field(None, ge=1, le=10, description="Sampling stride: process every Nth frame")
    batch_size: Optional[int] = Field(None, ge=1, le=16, description="Batch size for YOLO inference")
    device: Optional[str] = Field(None, description="Compute device: cpu, mps, cuda, or auto")
    ai_profile: Optional[str] = Field("FORENSIC_HIGH_ACCURACY", description="AI Profile: LIVE_SURVEILLANCE or FORENSIC_HIGH_ACCURACY")
    model_variant: Optional[str] = Field(None, description="Deprecated model variant alias")

    @field_validator("ai_profile")
    @classmethod
    def validate_profile_field(cls, v: Optional[str]) -> str:
        if not v:
            return "FORENSIC_HIGH_ACCURACY"
        from app.ai.profiles import validate_ai_profile
        try:
            return validate_ai_profile(v).value
        except ValueError as e:
            raise ValueError(str(e))


class VideoZoneCreate(BaseModel):
    id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=255)
    zone_type: str = Field("POLYGON", description="Zone type: POLYGON or LINE")
    points: List[Tuple[float, float]] = Field(..., description="List of (x, y) coordinates in original video pixels")
    enabled: bool = Field(True)
    target_object_types: List[str] = Field(default_factory=lambda: ["person", "car", "vehicle"])
    direction: Optional[str] = Field("ANY", description="Line crossing direction: ANY, A_TO_B, B_TO_A")
    dwell_threshold_seconds: Optional[float] = Field(5.0, ge=0.0)


class VideoAnalysisStartRequest(BaseModel):
    configuration: Optional[VideoAnalysisConfig] = Field(default_factory=VideoAnalysisConfig)
    zones: Optional[List[VideoZoneCreate]] = Field(default_factory=list)


class TimelineEvent(BaseModel):
    timestamp_sec: float
    timestamp_formatted: str
    event_type: str  # DETECTION, ZONE_ENTRY, ZONE_DWELL, ZONE_EXIT, LINE_CROSSING, LOITERING, ANPR, etc.
    category: str = Field("SECURITY", description="Event classification: SECURITY, INTELLIGENCE, or TELEMETRY")
    track_id: Optional[int] = None
    object_type: str
    zone_name: Optional[str] = None
    description: str


class VideoAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    status: VideoAnalysisStatus
    file_size_bytes: int
    mime_type: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    source_fps: Optional[float] = None
    frame_count: Optional[int] = None
    duration_seconds: Optional[float] = None
    processed_frames: int
    progress_percent: float
    detections_count: int
    tracks_count: int
    intrusion_events_count: int
    persons_detected: int
    vehicles_detected: int
    processing_time_seconds: float
    avg_inference_fps: float
    error_message: Optional[str] = None
    configuration: Optional[Dict[str, Any]] = None
    zones: Optional[List[Dict[str, Any]]] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class VideoAnalysisProgressResponse(BaseModel):
    id: str
    filename: str
    status: VideoAnalysisStatus
    progress_percent: float
    frames_total: int
    frames_processed: int
    detections_count: int
    tracks_count: int
    intrusion_events_count: int
    current_fps: Optional[float] = None
    elapsed_seconds: Optional[float] = None


class VideoAnalysisResultsResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    job_id: str
    filename: str
    status: VideoAnalysisStatus
    duration_seconds: float
    processing_time_seconds: float
    avg_inference_fps: float
    source_fps: Optional[float] = None
    processing_fps: Optional[float] = None
    realtime_factor: Optional[float] = None
    device: Optional[str] = None
    model_variant: Optional[str] = None
    ai_profile: Optional[str] = "FORENSIC_HIGH_ACCURACY"
    profile_display_name: Optional[str] = "Forensic / High Accuracy"
    model_name: Optional[str] = "YOLO26M"
    total_frames: int
    processed_frames: int
    persons_detected: int
    vehicles_detected: int
    total_detections: int
    unique_tracks: int
    intrusion_events: int
    security_events_count: int = 0
    intelligence_events_count: int = 0
    telemetry_count: int = 0
    timeline: List[TimelineEvent]
    video_url: str
    thumbnail_url: str


class VideoAnalysisListResponse(BaseModel):
    items: List[VideoAnalysisResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
