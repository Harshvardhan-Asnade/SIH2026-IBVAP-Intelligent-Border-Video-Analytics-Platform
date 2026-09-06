"""Pydantic schemas for the Unified Evidence Subsystem (Phase 6)."""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class EventEvidenceResponse(BaseModel):
    """Visual and forensic evidence metadata for an operational security event."""
    event_id: str = Field(..., description="Unique event identifier")
    event_type: str = Field(..., description="Type of security event")
    camera_id: Optional[str] = Field(None, description="Camera source ID")
    zone_name: Optional[str] = Field(None, description="Monitored border sector / zone")
    timestamp: Optional[datetime] = Field(None, description="Incident timestamp")
    severity: str = Field(..., description="Alert severity level")
    status: str = Field(..., description="Event operational status")
    snapshot_path: Optional[str] = Field(None, description="Relative filename of visual snapshot")
    evidence_url: Optional[str] = Field(None, description="Web-accessible evidence URL")
    has_evidence_file: bool = Field(False, description="Whether the physical file exists on storage")
    file_size_bytes: Optional[int] = Field(0, description="Size of preserved evidence in bytes")
    sha256_checksum: Optional[str] = Field(None, description="Cryptographic SHA-256 integrity hash")
    mime_type: Optional[str] = Field("image/jpeg", description="MIME content type")
    explanation: Optional[str] = Field(None, description="AI detection and behavior explanation")
    plate_number: Optional[str] = Field(None, description="ANPR recognized plate number if applicable")
    identity_name: Optional[str] = Field(None, description="Face recognition recognized identity if applicable")
    extra_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context metadata")

    class Config:
        from_attributes = True
