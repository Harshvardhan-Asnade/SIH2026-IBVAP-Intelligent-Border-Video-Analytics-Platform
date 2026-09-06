from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class DetectionResponse(BaseModel):
    camera_id: str
    timestamp: str
    frame_number: int
    object_type: str
    confidence: float
    bbox: List[int]
    track_id: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RecentDetectionsResponse(BaseModel):
    total: int
    items: List[DetectionResponse]


class AIProfileInfo(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    profile: str
    display_name: str
    model_name: str
    model_file: str
    purpose: str
    recommended_for: List[str] = Field(default_factory=list)


class AIProfilesResponse(BaseModel):
    items: List[AIProfileInfo]
    profiles: Optional[List[AIProfileInfo]] = None
    total: int


class AIStatusResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_name: str
    detector_type: str
    device: str
    confidence_threshold: float
    active_workers: int
    total_frames_inferred: int
    total_detections_count: int
    error_message: Optional[str] = None
    active_profile: Optional[str] = "LIVE_SURVEILLANCE"
    profile_display_name: Optional[str] = "Live Surveillance"


class CameraAIStatusResponse(BaseModel):
    camera_id: str
    ai_status: str
    frames_received: int = 0
    frames_inferred: int = 0
    detections_count: int = 0
    inference_fps: float = 0.0
    avg_latency_ms: float = 0.0
    last_inference_timestamp: Optional[str] = None
    error_message: Optional[str] = None
    uptime_seconds: float = 0.0


class AIActionResponse(BaseModel):
    camera_id: str
    status: str
    message: str
