import re
from datetime import datetime
from enum import Enum
from typing import Optional, List, Any, Dict
from pydantic import BaseModel, Field, field_validator, ConfigDict


class CameraStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ERROR = "ERROR"
    DEACTIVATED = "DEACTIVATED"


class CameraType(str, Enum):
    FIXED = "FIXED"
    PTZ = "PTZ"
    THERMAL = "THERMAL"
    DOME = "DOME"
    PANORAMIC = "PANORAMIC"


RTSP_REGEX = re.compile(
    r"^rtsp://(?:(?P<user>[^:@/]+)(?::(?P<password>[^@/]+))?@)?(?P<host>[a-zA-Z0-9.\-_]+|\d{1,3}(?:\.\d{1,3}){3})(?::(?P<port>\d+))?(?P<path>/.*)?$"
)


def validate_rtsp_url_format(url: str) -> str:
    if not url or not isinstance(url, str):
        raise ValueError("RTSP URL must be a non-empty string")
    stripped = url.strip()
    if not stripped.startswith("rtsp://"):
        raise ValueError("RTSP URL must start with 'rtsp://'")
    match = RTSP_REGEX.match(stripped)
    if not match:
        raise ValueError("Invalid RTSP URL format. Expected: rtsp://[user:password@]host[:port]/path")
    return stripped


class CameraBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Camera human-readable name")
    location_lat: Optional[float] = Field(None, ge=-90.0, le=90.0, description="Latitude in decimal degrees")
    location_lng: Optional[float] = Field(None, ge=-180.0, le=180.0, description="Longitude in decimal degrees")
    location_description: Optional[str] = Field(None, max_length=500, description="Description of camera location")
    camera_type: Optional[str] = Field("FIXED", max_length=50, description="Camera type (e.g., FIXED, PTZ, THERMAL)")

    @field_validator("name")
    @classmethod
    def validate_name_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Camera name cannot be empty or whitespace only")
        return v.strip()


class CameraCreate(CameraBase):
    rtsp_url: str = Field(..., max_length=1024, description="RTSP Stream URL")

    @field_validator("rtsp_url")
    @classmethod
    def validate_rtsp(cls, v: str) -> str:
        return validate_rtsp_url_format(v)


class CameraUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    rtsp_url: Optional[str] = Field(None, max_length=1024)
    location_lat: Optional[float] = Field(None, ge=-90.0, le=90.0)
    location_lng: Optional[float] = Field(None, ge=-180.0, le=180.0)
    location_description: Optional[str] = Field(None, max_length=500)
    camera_type: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, max_length=50)
    active: Optional[bool] = Field(None)

    @field_validator("name")
    @classmethod
    def validate_name_not_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v.strip():
                raise ValueError("Camera name cannot be empty or whitespace only")
            return v.strip()
        return v

    @field_validator("rtsp_url")
    @classmethod
    def validate_rtsp(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_rtsp_url_format(v)
        return v


class CameraStatusUpdate(BaseModel):
    status: CameraStatus


class CameraResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    rtsp_url: str
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None
    location_description: Optional[str] = None
    camera_type: str
    status: str
    active: bool
    created_at: datetime
    updated_at: datetime


class CameraListResponse(BaseModel):
    items: List[CameraResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)


class APIErrorResponse(BaseModel):
    error: ErrorDetail
