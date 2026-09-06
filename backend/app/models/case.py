"""SQLAlchemy models for Investigation Cases and Evidence Preservation (Phase 12)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    Text,
    JSON,
    ForeignKey,
    func,
    Table,
)
from sqlalchemy.orm import relationship
from app.database import Base

# Association table between InvestigationCase and Event
case_event_associations = Table(
    "case_event_associations",
    Base.metadata,
    Column("case_id", String(36), ForeignKey("investigation_cases.id", ondelete="CASCADE"), primary_key=True),
    Column("event_id", String(36), ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
    Column("linked_at", DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)),
)


class InvestigationCase(Base):
    """Investigation case tracking related security incidents, evidence, and audit logs."""
    __tablename__ = "investigation_cases"

    id = Column(String(36), primary_key=True, default=lambda: f"case-{uuid.uuid4().hex[:8]}")
    case_number = Column(String(50), nullable=False, unique=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False, default="")

    status = Column(String(50), nullable=False, default="OPEN", index=True)  # OPEN, INVESTIGATING, PENDING_REVIEW, CLOSED
    priority = Column(String(50), nullable=False, default="HIGH", index=True)  # LOW, MEDIUM, HIGH, CRITICAL

    lead_investigator = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)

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
    closed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    events = relationship(
        "Event",
        secondary=case_event_associations,
        lazy="selectin",
        backref="cases",
    )
    evidence_items = relationship(
        "CaseEvidence",
        back_populates="case",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="CaseEvidence.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<InvestigationCase(id={self.id}, number={self.case_number}, status={self.status})>"


class CaseEvidence(Base):
    """Preserved evidence item associated with an investigation case with SHA-256 integrity hash."""
    __tablename__ = "case_evidence_items"

    id = Column(String(36), primary_key=True, default=lambda: f"evi-{uuid.uuid4().hex[:8]}")
    case_id = Column(String(36), ForeignKey("investigation_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id = Column(String(36), ForeignKey("events.id", ondelete="SET NULL"), nullable=True, index=True)

    evidence_type = Column(String(50), nullable=False, index=True)  # SNAPSHOT, ANNOTATED_VIDEO, ORIGINAL_VIDEO, ANPR, FACE, BEHAVIOR
    title = Column(String(255), nullable=False)
    description = Column(String(1000), nullable=True)

    file_path = Column(String(500), nullable=True)
    file_url = Column(String(500), nullable=True)
    file_size_bytes = Column(Integer, nullable=True, default=0)
    mime_type = Column(String(100), nullable=True)

    # Cryptographic SHA-256 checksum for tamper-evident verification
    sha256_checksum = Column(String(64), nullable=True, index=True)

    metadata_json = Column(JSON, nullable=True)
    captured_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    case = relationship("InvestigationCase", back_populates="evidence_items", lazy="selectin")
    event = relationship("Event", lazy="selectin")

    def __repr__(self) -> str:
        return f"<CaseEvidence(id={self.id}, case={self.case_id}, type={self.evidence_type}, checksum={self.sha256_checksum[:8] if self.sha256_checksum else 'none'})>"
