"""SQLAlchemy model for Virtual Fence and Intrusion Detection Zones."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, JSON, ForeignKey, func
from app.database import Base


class Zone(Base):
    """Virtual fence security zone (polygon or line) associated with a camera."""
    __tablename__ = "zones"

    id = Column(String(36), primary_key=True, default=lambda: f"zone-{uuid.uuid4().hex[:8]}")
    camera_id = Column(String(36), ForeignKey("cameras.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    zone_type = Column(String(50), nullable=False, default="POLYGON", index=True)  # POLYGON, LINE
    geometry = Column(JSON, nullable=False)  # {"type": "polygon"|"line", "points": [[x, y], ...]}
    enabled = Column(Boolean, default=True, nullable=False, index=True)
    configuration = Column(
        JSON,
        nullable=False,
        default=lambda: {
            "target_object_types": ["person", "car", "motorcycle", "bus", "truck", "bicycle", "vehicle"],
            "direction": "ANY",
            "dwell_threshold_seconds": 10,
        },
    )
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

    def __repr__(self) -> str:
        return f"<Zone(id={self.id}, camera_id={self.camera_id}, name={self.name}, type={self.zone_type}, enabled={self.enabled})>"
