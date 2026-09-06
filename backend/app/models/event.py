"""SQLAlchemy models for Security Events and Alerts (Phase 7)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, func
from sqlalchemy.orm import relationship
from app.database import Base


class Event(Base):
    """Persistent operational security event generated from live surveillance or offline video analysis."""
    __tablename__ = "events"

    id = Column(String(36), primary_key=True, default=lambda: f"evt-{uuid.uuid4().hex[:8]}")
    event_type = Column(String(50), nullable=False, index=True)  # ZONE_ENTRY, ZONE_EXIT, ZONE_DWELL, LINE_CROSSING
    source_type = Column(String(50), nullable=False, index=True)  # LIVE, VIDEO_ANALYSIS

    # Nullable foreign keys / source references
    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(String(36), ForeignKey("video_analysis_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    vehicle_id = Column(String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True)

    # Spatial / Object metadata
    zone_id = Column(String(36), nullable=True, index=True)
    zone_name = Column(String(255), nullable=True)
    track_id = Column(Integer, nullable=True, index=True)
    object_type = Column(String(50), nullable=False, default="person")  # person, car, truck, etc.

    # Timestamps
    timestamp = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    video_timestamp_sec = Column(Float, nullable=True)  # For video analysis (e.g. 14.5s into video)

    # Operational status & Severity
    severity = Column(String(50), nullable=False, default="HIGH", index=True)  # LOW, MEDIUM, HIGH, CRITICAL
    status = Column(String(50), nullable=False, default="NEW", index=True)  # NEW, ACKNOWLEDGED, INVESTIGATING, RESOLVED

    description = Column(String(500), nullable=False)
    extra_data = Column(JSON, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    alerts = relationship("Alert", back_populates="event", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin")
    incident_response = relationship("IncidentResponse", back_populates="event", cascade="all, delete-orphan", passive_deletes=True, uselist=False)
    vehicle = relationship("Vehicle", back_populates="events")

    def __repr__(self) -> str:
        return f"<Event(id={self.id}, type={self.event_type}, source={self.source_type}, severity={self.severity}, status={self.status})>"


class Alert(Base):
    """Operator-facing persistent security alert generated from qualifying Events."""
    __tablename__ = "alerts"

    id = Column(String(36), primary_key=True, default=lambda: f"alt-{uuid.uuid4().hex[:8]}")
    event_id = Column(String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)

    severity = Column(String(50), nullable=False, default="HIGH", index=True)  # LOW, MEDIUM, HIGH, CRITICAL
    status = Column(String(50), nullable=False, default="NEW", index=True)  # NEW, ACKNOWLEDGED, RESOLVED

    title = Column(String(255), nullable=False)
    message = Column(String(1000), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    event = relationship("Event", back_populates="alerts", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Alert(id={self.id}, event_id={self.event_id}, severity={self.severity}, status={self.status})>"
