"""SQLAlchemy models for Officer Incident Response and Audit Trail (Phase 19)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    DateTime,
    Text,
    JSON,
    ForeignKey,
    func,
)
from sqlalchemy.orm import relationship
from app.database import Base


class IncidentResponse(Base):
    """Tracks officer triage, assignment, response, escalation, and resolution for security events."""
    __tablename__ = "incident_responses"

    id = Column(String(36), primary_key=True, default=lambda: f"inc-{uuid.uuid4().hex[:8]}")
    event_id = Column(String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    alert_id = Column(String(36), ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True, index=True)

    status = Column(String(50), nullable=False, default="NEW", index=True)  # NEW, ACKNOWLEDGED, RESPONDING, ESCALATED, RESOLVED
    severity = Column(String(50), nullable=False, default="HIGH", index=True)  # LOW, MEDIUM, HIGH, CRITICAL

    assigned_to = Column(String(100), nullable=True, index=True)
    acknowledged_by = Column(String(100), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)

    response_started_at = Column(DateTime(timezone=True), nullable=True)

    escalated_by = Column(String(100), nullable=True)
    escalated_to = Column(String(100), nullable=True)
    escalated_at = Column(DateTime(timezone=True), nullable=True)
    escalation_reason = Column(String(500), nullable=True)

    resolved_by = Column(String(100), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_notes = Column(String(1000), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    event = relationship("Event", back_populates="incident_response", lazy="selectin", passive_deletes=True)
    audit_logs = relationship(
        "IncidentAuditLog",
        back_populates="incident",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="IncidentAuditLog.timestamp.asc()",
    )

    def __repr__(self) -> str:
        return f"<IncidentResponse(id={self.id}, event_id={self.event_id}, status={self.status}, assigned={self.assigned_to})>"


class IncidentAuditLog(Base):
    """Append-only audit trail logging every action taken by an officer or system."""
    __tablename__ = "incident_audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: f"ial-{uuid.uuid4().hex[:8]}")
    incident_id = Column(String(36), ForeignKey("incident_responses.id", ondelete="CASCADE"), nullable=False, index=True)

    actor_id = Column(String(100), nullable=False, index=True)  # Officer name, ID, or "SYSTEM"
    action = Column(String(50), nullable=False, index=True)  # CREATED, ACKNOWLEDGE, ASSIGN, RESPOND, ESCALATE, RESOLVE, COMMENT
    notes = Column(Text, nullable=True)

    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    extra_data = Column(JSON, nullable=True)

    # Relationship
    incident = relationship("IncidentResponse", back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<IncidentAuditLog(id={self.id}, incident_id={self.incident_id}, actor={self.actor_id}, action={self.action})>"
