"""SQLAlchemy models for Vehicle Identification, Tracking, and Sightings (Phase 15)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, func, Text
from sqlalchemy.orm import relationship
from app.database import Base


class Vehicle(Base):
    """Persistent vehicle identity maintaining tracking lifecycle and ANPR associations."""
    __tablename__ = "vehicles"

    id = Column(String(36), primary_key=True, default=lambda: f"veh-{uuid.uuid4().hex[:8]}")

    # Primary Plate Identity (Normalized uppercase alphanumeric, nullable if not yet recognized)
    plate_number = Column(String(32), nullable=True, index=True)
    plate_confidence = Column(Float, nullable=True)  # Best recognized confidence (0.0 to 1.0)

    # Classification (COCO vehicle classes: car, truck, bus, motorcycle)
    vehicle_type = Column(String(50), nullable=False, default="car", index=True)

    # Origin & Last Sighting Location References
    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(String(36), ForeignKey("video_analysis_jobs.id", ondelete="SET NULL"), nullable=True, index=True)

    # Operational Status: ACTIVE, EXITED, FLAGGED
    status = Column(String(50), nullable=False, default="ACTIVE", index=True)

    # Timestamps
    first_seen = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    last_seen = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    # Last Known Tracking State
    last_bbox = Column(JSON, nullable=True)  # [x1, y1, x2, y2]
    last_track_id = Column(Integer, nullable=True, index=True)
    crop_path = Column(String(255), nullable=True)  # Image path for vehicle or plate crop
    total_sightings = Column(Integer, nullable=False, default=1)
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
        onupdate=lambda: datetime.now(timezone.utc),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    sightings = relationship("VehicleSighting", back_populates="vehicle", cascade="all, delete-orphan", lazy="selectin")
    anpr_records = relationship("ANPRRecord", back_populates="vehicle", lazy="selectin")
    events = relationship("Event", back_populates="vehicle", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Vehicle(id={self.id}, plate='{self.plate_number}', type='{self.vehicle_type}', status='{self.status}')>"


class VehicleSighting(Base):
    """Observation log of a tracked vehicle across camera feeds or offline analyses."""
    __tablename__ = "vehicle_sightings"

    id = Column(String(36), primary_key=True, default=lambda: f"vs-{uuid.uuid4().hex[:8]}")
    vehicle_id = Column(String(36), ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)

    source_type = Column(String(50), nullable=False, default="LIVE", index=True)  # LIVE, VIDEO_ANALYSIS
    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(String(36), ForeignKey("video_analysis_jobs.id", ondelete="SET NULL"), nullable=True, index=True)

    track_id = Column(Integer, nullable=True, index=True)
    plate_number = Column(String(32), nullable=True, index=True)
    plate_confidence = Column(Float, nullable=True)
    vehicle_type = Column(String(50), nullable=False, default="car")

    bbox = Column(JSON, nullable=True)  # [x1, y1, x2, y2]
    crop_path = Column(String(255), nullable=True)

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
    )

    # Relationships
    vehicle = relationship("Vehicle", back_populates="sightings")

    def __repr__(self) -> str:
        return f"<VehicleSighting(id={self.id}, vehicle_id='{self.vehicle_id}', track={self.track_id}, ts={self.timestamp})>"
