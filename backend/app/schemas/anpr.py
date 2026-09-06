"""Pydantic schemas for ANPR (Automatic Number Plate Recognition) - Phase 9."""

from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, ConfigDict


class ANPRRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_type: str
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    vehicle_track_id: Optional[int] = None
    vehicle_type: str
    plate_text: str
    raw_text: Optional[str] = None
    confidence: float
    bbox: Optional[List[int]] = None
    crop_path: Optional[str] = None
    crop_url: Optional[str] = None
    timestamp: datetime
    video_timestamp_sec: Optional[float] = None
    created_at: datetime


class ANPRListResponse(BaseModel):
    items: List[ANPRRecordResponse]
    total: int
    page: int
    page_size: int
    pages: int


class ANPRStatsResponse(BaseModel):
    total_records: int
    high_confidence_records: int
    medium_low_confidence_records: int
    unique_plates: int
    latest_record: Optional[ANPRRecordResponse] = None
