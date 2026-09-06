"""Pydantic schemas for Person Identity and Face Recognition (Phase 10)."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class PersonIdentityCreate(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=255)
    category: str = Field(default="AUTHORIZED_STAFF")
    external_reference: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = None


class PersonIdentityUpdate(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    category: Optional[str] = None
    external_reference: Optional[str] = None
    active: Optional[bool] = None
    notes: Optional[str] = None


class PersonIdentityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    display_name: str
    category: str
    external_reference: Optional[str] = None
    face_image_path: Optional[str] = None
    face_image_url: Optional[str] = None
    active: bool
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PersonIdentityListResponse(BaseModel):
    items: List[PersonIdentityResponse]
    total: int


class FaceRecognitionRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_type: str
    camera_id: Optional[str] = None
    analysis_id: Optional[str] = None
    person_track_id: Optional[int] = None
    identity_id: Optional[str] = None
    identity_name: str
    match_status: str  # KNOWN, UNKNOWN, LOW_CONFIDENCE
    confidence: float
    bbox: Optional[List[int]] = None
    face_crop_path: Optional[str] = None
    face_crop_url: Optional[str] = None
    timestamp: datetime
    video_timestamp_sec: Optional[float] = None
    created_at: datetime


class FaceRecognitionListResponse(BaseModel):
    items: List[FaceRecognitionRecordResponse]
    total: int
    page: int
    page_size: int
    pages: int


class FaceRecognitionStatsResponse(BaseModel):
    total_scanned: int
    known_matches: int
    unknown_faces: int
    low_confidence: int
    enrolled_identities: int
    latest_match: Optional[FaceRecognitionRecordResponse] = None
