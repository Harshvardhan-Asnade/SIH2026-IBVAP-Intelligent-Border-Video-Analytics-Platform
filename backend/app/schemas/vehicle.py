"""Pydantic schemas for Vehicle Identification and Sightings (Phase 15)."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class VehicleSightingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    vehicle_id: str
    source_type: str
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    track_id: Optional[int] = None
    plate_number: Optional[str] = None
    plate_confidence: Optional[float] = None
    vehicle_type: str = "car"
    bbox: Optional[List[int]] = None
    crop_path: Optional[str] = None
    timestamp: datetime
    video_timestamp_sec: Optional[float] = None
    created_at: datetime


class VehicleBase(BaseModel):
    plate_number: Optional[str] = None
    plate_confidence: Optional[float] = None
    vehicle_type: str = "car"
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    status: str = "ACTIVE"
    last_bbox: Optional[List[int]] = None
    last_track_id: Optional[int] = None
    crop_path: Optional[str] = None
    notes: Optional[str] = None


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(BaseModel):
    status: Optional[str] = None  # ACTIVE, EXITED, FLAGGED
    notes: Optional[str] = None
    vehicle_type: Optional[str] = None


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    plate_number: Optional[str] = None
    plate_confidence: Optional[float] = None
    vehicle_type: str
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    status: str
    first_seen: datetime
    last_seen: datetime
    last_bbox: Optional[List[int]] = None
    last_track_id: Optional[int] = None
    crop_path: Optional[str] = None
    total_sightings: int
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class VehicleDetailResponse(VehicleResponse):
    sightings: List[VehicleSightingResponse] = Field(default_factory=list)
    recent_events: List[Dict[str, Any]] = Field(default_factory=list)
    recent_anpr: List[Dict[str, Any]] = Field(default_factory=list)


class VehicleListResponse(BaseModel):
    items: List[VehicleResponse]
    total: int
    page: int
    page_size: int


class VehicleStatsResponse(BaseModel):
    total_vehicles: int
    active_vehicles: int
    identified_with_plate: int
    total_sightings: int
    by_type: Dict[str, int] = Field(default_factory=dict)
