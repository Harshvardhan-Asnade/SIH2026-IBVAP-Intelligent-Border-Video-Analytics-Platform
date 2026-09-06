"""SQLAlchemy models for Face Detection, Identity Gallery, and Recognition (Phase 10)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, JSON, ForeignKey, func, Text
from sqlalchemy.orm import relationship
from app.database import Base


class PersonIdentity(Base):
    """Registered authorized or watchlisted person in the border identity gallery."""
    __tablename__ = "person_identities"

    id = Column(String(36), primary_key=True, default=lambda: f"id-{uuid.uuid4().hex[:8]}")
    display_name = Column(String(255), nullable=False, index=True)
    category = Column(String(50), nullable=False, default="AUTHORIZED_STAFF", index=True)  # AUTHORIZED_STAFF, WATCHLIST, SUSPECT, VIP, OFFICER
    external_reference = Column(String(100), nullable=True, index=True)  # Badge number, Government ID, etc.
    face_image_path = Column(String(255), nullable=True)  # Relative path under data/faces/gallery
    embedding = Column(JSON, nullable=False)  # Normalized 128-dimensional float array
    active = Column(Boolean, nullable=False, default=True, index=True)
    notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    records = relationship("FaceRecognitionRecord", back_populates="identity", cascade="all, delete-orphan", lazy="selectin")

    def __repr__(self) -> str:
        return f"<PersonIdentity(id={self.id}, name='{self.display_name}', cat='{self.category}', active={self.active})>"


class FaceRecognitionRecord(Base):
    """Observation log of a detected face from live stream or video analysis."""
    __tablename__ = "face_recognition_records"

    id = Column(String(36), primary_key=True, default=lambda: f"fr-{uuid.uuid4().hex[:8]}")
    source_type = Column(String(50), nullable=False, default="LIVE", index=True)  # LIVE, VIDEO_ANALYSIS

    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(String(36), ForeignKey("video_analysis_jobs.id", ondelete="SET NULL"), nullable=True, index=True)

    person_track_id = Column(Integer, nullable=True, index=True)
    identity_id = Column(String(36), ForeignKey("person_identities.id", ondelete="SET NULL"), nullable=True, index=True)
    identity_name = Column(String(255), nullable=False, default="UNKNOWN", index=True)

    match_status = Column(String(50), nullable=False, default="UNKNOWN", index=True)  # KNOWN, UNKNOWN, LOW_CONFIDENCE
    confidence = Column(Float, nullable=False, default=0.0)

    bbox = Column(JSON, nullable=True)  # [x1, y1, x2, y2]
    face_crop_path = Column(String(255), nullable=True)

    timestamp = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    video_timestamp_sec = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    identity = relationship("PersonIdentity", back_populates="records", lazy="selectin")

    def __repr__(self) -> str:
        return f"<FaceRecognitionRecord(id={self.id}, match='{self.identity_name}', status='{self.match_status}', conf={self.confidence:.2f})>"
