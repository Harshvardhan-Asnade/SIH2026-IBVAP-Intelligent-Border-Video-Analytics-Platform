"""Pydantic schemas for Zone Management and Intrusion Detection APIs."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator


class ZoneGeometry(BaseModel):
    """Geometry representation for a polygon or line zone in 2D image pixel space."""
    type: str = Field(..., description="'polygon' or 'line'")
    points: List[List[int]] = Field(..., description="List of [x, y] coordinates")

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        t = v.lower().strip()
        if t not in {"polygon", "line"}:
            raise ValueError("Geometry type must be 'polygon' or 'line'")
        return t

    @field_validator("points")
    @classmethod
    def validate_points(cls, v: List[List[int]]) -> List[List[int]]:
        if not v:
            raise ValueError("Geometry points list cannot be empty")
        for pt in v:
            if len(pt) != 2:
                raise ValueError(f"Each point must have exactly 2 coordinates [x, y], got {pt}")
            if pt[0] < 0 or pt[1] < 0:
                raise ValueError(f"Coordinates cannot be negative: {pt}")
        return v


class ZoneConfiguration(BaseModel):
    """Behavioral parameters for zone spatial rule evaluation."""
    target_object_types: List[str] = Field(
        default_factory=lambda: ["person", "car", "motorcycle", "bus", "truck", "bicycle", "vehicle"],
        description="Object classes targeted by this zone",
    )
    direction: str = Field(default="ANY", description="Direction for line crossing: ANY, A_TO_B, B_TO_A")
    dwell_threshold_seconds: float = Field(default=10.0, ge=1.0, le=3600.0, description="Dwell trigger threshold in seconds")


class ZoneCreate(BaseModel):
    """Payload for creating a new security zone."""
    camera_id: str
    name: str = Field(..., min_length=1, max_length=255)
    zone_type: str = Field(default="POLYGON", description="'POLYGON' or 'LINE'")
    geometry: ZoneGeometry
    enabled: bool = True
    configuration: Optional[ZoneConfiguration] = None

    @field_validator("zone_type")
    @classmethod
    def validate_zone_type(cls, v: str) -> str:
        zt = v.upper().strip()
        if zt not in {"POLYGON", "LINE"}:
            raise ValueError("zone_type must be 'POLYGON' or 'LINE'")
        return zt


class ZoneUpdate(BaseModel):
    """Payload for updating an existing zone."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    zone_type: Optional[str] = None
    geometry: Optional[ZoneGeometry] = None
    enabled: Optional[bool] = None
    configuration: Optional[ZoneConfiguration] = None


class ZoneResponse(BaseModel):
    """Complete zone configuration returned by the API."""
    id: str
    camera_id: str
    name: str
    zone_type: str
    geometry: ZoneGeometry
    enabled: bool
    configuration: ZoneConfiguration
    created_at: str
    updated_at: str


class ZoneListResponse(BaseModel):
    """List of configured zones."""
    total: int
    items: List[ZoneResponse]


class IntrusionEventResponse(BaseModel):
    """Representation of an individual spatial intrusion event."""
    id: str
    camera_id: str
    zone_id: str
    zone_name: str
    track_id: int
    object_type: str
    event_type: str
    timestamp: str
    position: List[int]
    dwell_duration_seconds: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RecentIntrusionEventsResponse(BaseModel):
    """Response containing recent spatial intrusion events."""
    total: int
    items: List[IntrusionEventResponse]
