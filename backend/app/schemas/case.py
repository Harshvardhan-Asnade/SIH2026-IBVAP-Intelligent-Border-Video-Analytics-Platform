"""Pydantic schemas for Investigation Cases and Evidence (Phase 12)."""

from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class CaseCreateRequest(BaseModel):
    """Payload to initialize a new investigation case."""
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field("", max_length=5000)
    priority: str = Field("HIGH", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    lead_investigator: Optional[str] = None
    notes: Optional[str] = None
    initial_event_ids: Optional[List[str]] = None


class CaseUpdateRequest(BaseModel):
    """Payload to update an investigation case."""
    title: Optional[str] = Field(None, min_length=3, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(OPEN|INVESTIGATING|PENDING_REVIEW|CLOSED)$")
    priority: Optional[str] = Field(None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    lead_investigator: Optional[str] = None
    notes: Optional[str] = None


class CaseLinkEventRequest(BaseModel):
    """Payload to associate an event to a case."""
    event_id: str


class CaseEvidenceResponse(BaseModel):
    """Preserved evidence item with SHA-256 cryptographic checksum."""
    id: str
    case_id: str
    event_id: Optional[str] = None
    evidence_type: str
    title: str
    description: Optional[str] = None
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = 0
    mime_type: Optional[str] = None
    sha256_checksum: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    captured_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class CaseResponse(BaseModel):
    """Summary representation of an investigation case."""
    id: str
    case_number: str
    title: str
    description: str
    status: str
    priority: str
    lead_investigator: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None
    events_count: int = 0
    evidence_count: int = 0

    class Config:
        from_attributes = True


class CaseDetailResponse(CaseResponse):
    """Complete detail representation of a case including events and evidence items."""
    events: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_items: List[CaseEvidenceResponse] = Field(default_factory=list)


class CaseListResponse(BaseModel):
    """Paginated list of investigation cases."""
    items: List[CaseResponse]
    total: int
    page: int
    page_size: int
    pages: int
