"""Pydantic schemas for Security Events and Alerts (Phase 7)."""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class EventStatus(str, Enum):
    NEW = "NEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"


class AlertStatus(str, Enum):
    NEW = "NEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class EventSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EventSourceType(str, Enum):
    LIVE = "LIVE"
    VIDEO_ANALYSIS = "VIDEO_ANALYSIS"


class EventResponse(BaseModel):
    """API response schema for a single security event."""
    id: str
    event_type: str
    source_type: EventSourceType
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    zone_id: Optional[str] = None
    zone_name: Optional[str] = None
    track_id: Optional[int] = None
    object_type: str
    timestamp: datetime
    video_timestamp_sec: Optional[float] = None
    severity: EventSeverity
    status: EventStatus
    description: str
    extra_data: Optional[Dict[str, Any]] = None
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EventListResponse(BaseModel):
    """Paginated list of security events."""
    items: List[EventResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AlertResponse(BaseModel):
    """API response schema for an operator-facing security alert."""
    id: str
    event_id: str
    severity: EventSeverity
    status: AlertStatus
    title: str
    message: str
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    event: Optional[EventResponse] = None

    class Config:
        from_attributes = True


class AlertListResponse(BaseModel):
    """Paginated list of security alerts."""
    items: List[AlertResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class EventSummaryResponse(BaseModel):
    """Operational summary of events and active alerts."""
    total_events: int
    unresolved_alerts: int
    by_severity: Dict[str, int]
    by_status: Dict[str, int]
    by_source: Dict[str, int]
