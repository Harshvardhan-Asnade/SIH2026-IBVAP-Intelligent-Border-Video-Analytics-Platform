"""Pydantic data contracts for the Officer Incident Response App (IBVAP Sentinel)."""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class OfficerIncidentStatus(str, Enum):
    NEW = "NEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESPONDING = "RESPONDING"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"


class OfficerActionType(str, Enum):
    ACKNOWLEDGE = "ACKNOWLEDGE"
    ASSIGN = "ASSIGN"
    RESPOND = "RESPOND"
    ESCALATE = "ESCALATE"
    RESOLVE = "RESOLVE"
    COMMENT = "COMMENT"


# State transition rules:
VALID_OFFICER_TRANSITIONS = {
    OfficerIncidentStatus.NEW: {
        OfficerIncidentStatus.ACKNOWLEDGED,
        OfficerIncidentStatus.ESCALATED,
    },
    OfficerIncidentStatus.ACKNOWLEDGED: {
        OfficerIncidentStatus.RESPONDING,
        OfficerIncidentStatus.ESCALATED,
        OfficerIncidentStatus.RESOLVED,
    },
    OfficerIncidentStatus.RESPONDING: {
        OfficerIncidentStatus.ESCALATED,
        OfficerIncidentStatus.RESOLVED,
    },
    OfficerIncidentStatus.ESCALATED: {
        OfficerIncidentStatus.RESPONDING,
        OfficerIncidentStatus.RESOLVED,
    },
    OfficerIncidentStatus.RESOLVED: set(),  # Terminal state
}


class OfficerIncidentResponse(BaseModel):
    """Normalized incident representation consumable by the Officer App."""
    id: str = Field(..., description="Incident unique identifier (inc-XXXXXXXX)")
    event_id: str
    alert_id: Optional[str] = None
    event_type: str
    source_type: str = "LIVE"
    severity: str = "HIGH"
    status: OfficerIncidentStatus = OfficerIncidentStatus.NEW

    # Spatial and Target Metadata
    object_type: str = "person"
    track_id: Optional[int] = None
    camera_id: Optional[str] = None
    camera_name: Optional[str] = None
    zone_id: Optional[str] = None
    zone_name: Optional[str] = None
    timestamp: datetime

    # Explainable AI Fields
    confidence: Optional[float] = None
    reason: Optional[str] = None
    explanation: Optional[str] = None
    description: str

    # Evidence and Vehicle Links
    evidence_url: Optional[str] = None
    snapshot_path: Optional[str] = None
    plate_number: Optional[str] = None
    vehicle_id: Optional[str] = None

    # Response & Lifecycle Tracking
    assigned_to: Optional[str] = None
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    response_started_at: Optional[datetime] = None
    escalated_by: Optional[str] = None
    escalated_to: Optional[str] = None
    escalated_at: Optional[datetime] = None
    escalation_reason: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None

    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class IncidentAuditLogResponse(BaseModel):
    """Chronological audit trail item for officer actions."""
    id: str
    incident_id: str
    actor_id: str
    action: str
    notes: Optional[str] = None
    timestamp: datetime
    extra_data: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class OfficerIncidentDetailResponse(OfficerIncidentResponse):
    """Detailed incident response with complete audit timeline and associated evidence."""
    timeline: List[IncidentAuditLogResponse] = []


class OfficerIncidentListResponse(BaseModel):
    """Paginated list of officer incidents."""
    items: List[OfficerIncidentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class OfficerIncidentStatsResponse(BaseModel):
    """Operational KPI summary for Officer App dashboard."""
    total_active: int
    critical_count: int
    high_count: int
    medium_count: int
    unacknowledged_count: int
    responding_count: int
    escalated_count: int


# =========================================================================
# Action Request Payloads
# =========================================================================

class IncidentAcknowledgeRequest(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=100, description="Name or callsign of acknowledging officer")
    notes: Optional[str] = Field(None, max_length=500)


class IncidentAssignRequest(BaseModel):
    assigned_to: str = Field(..., min_length=2, max_length=100, description="Officer or patrol unit assigned")
    officer_name: str = Field(..., min_length=2, max_length=100, description="Officer performing the assignment")
    notes: Optional[str] = Field(None, max_length=500)


class IncidentRespondRequest(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=100, description="Officer initiating field response")
    unit_id: Optional[str] = Field(None, max_length=50, description="Tactical unit / vehicle ID")
    notes: Optional[str] = Field(None, max_length=500)


class IncidentEscalateRequest(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=100, description="Officer requesting escalation")
    escalated_to: str = Field(..., min_length=2, max_length=100, description="Supervisor or Commander name/role")
    reason: str = Field(..., min_length=5, max_length=500, description="Operational justification for escalation")


class IncidentResolveRequest(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=100, description="Officer closing the incident")
    resolution_summary: str = Field(..., min_length=5, max_length=1000, description="Summary of tactical action taken")


class IncidentCommentRequest(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=100)
    comment: str = Field(..., min_length=2, max_length=1000)
