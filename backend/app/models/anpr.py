"""SQLAlchemy model for Automatic Number Plate Recognition (ANPR) records (Phase 9)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, func
from app.database import Base


from sqlalchemy.orm import relationship

class ANPRRecord(Base):
    """Persistent vehicle identification record with license plate number, confidence, and crops."""
    __tablename__ = "anpr_records"

    id = Column(String(36), primary_key=True, default=lambda: f"anpr-{uuid.uuid4().hex[:8]}")
    source_type = Column(String(50), nullable=False, default="LIVE", index=True)  # LIVE, VIDEO_ANALYSIS

    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(String(36), ForeignKey("video_analysis_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    vehicle_id = Column(String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True)

    vehicle_track_id = Column(Integer, nullable=True, index=True)
    vehicle_type = Column(String(50), nullable=False, default="car")  # car, truck, bus, motorcycle

    plate_text = Column(String(32), nullable=False, index=True)  # Normalized uppercase alphanumeric
    raw_text = Column(String(64), nullable=True)  # Original OCR output prior to sanitization
    confidence = Column(Float, nullable=False, default=0.0)  # 0.0 to 1.0

    bbox = Column(JSON, nullable=True)  # [x1, y1, x2, y2]
    crop_path = Column(String(255), nullable=True)  # File path to cropped plate image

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

    # Relationships
    vehicle = relationship("Vehicle", back_populates="anpr_records")

    def __repr__(self) -> str:
        return f"<ANPRRecord(id={self.id}, plate='{self.plate_text}', conf={self.confidence:.2f}, vehicle='{self.vehicle_type}')>"
