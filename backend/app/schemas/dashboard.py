"""Pydantic schemas for Command Center Dashboard APIs (Phase 8)."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class CameraKPI(BaseModel):
    total: int = 0
    active: int = 0
    inactive: int = 0
    deactivated: int = 0


class StreamKPI(BaseModel):
    active_streams: int = 0
    total_frames_received: int = 0
    avg_fps: float = 0.0


class AIKPI(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str = "READY"
    model_name: str = "YOLO26S"
    active_profile: str = "LIVE_SURVEILLANCE"
    profile_display_name: str = "Live Surveillance"
    active_workers: int = 0
    total_detections: int = 0


class AlertKPI(BaseModel):
    unresolved: int = 0
    new: int = 0
    high_critical: int = 0


class InvestigationKPI(BaseModel):
    total_jobs: int = 0
    completed: int = 0
    processing: int = 0


class DashboardKPIResponse(BaseModel):
    timestamp: datetime
    cameras: CameraKPI
    streams: StreamKPI
    ai: AIKPI
    alerts: AlertKPI
    investigations: InvestigationKPI
    total_events: int = 0


class DashboardActivityItem(BaseModel):
    id: str
    item_type: str  # EVENT, ALERT, INVESTIGATION
    title: str
    description: str
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL, INFO
    status: str
    source_type: str  # LIVE, VIDEO_ANALYSIS
    source_name: Optional[str] = None
    timestamp: datetime
    action_target_id: Optional[str] = None


class DashboardActivityResponse(BaseModel):
    items: List[DashboardActivityItem]
    total: int


class DashboardMapCamera(BaseModel):
    id: str
    name: str
    location_description: Optional[str] = None
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None
    camera_type: str = "FIXED"
    status: str = "INACTIVE"
    is_streaming: bool = False
    ai_active: bool = False
    recent_threat_level: str = "NORMAL"  # NORMAL, ALERT, CRITICAL
    active_alerts_count: int = 0


class DashboardMapResponse(BaseModel):
    cameras: List[DashboardMapCamera]
    total: int
