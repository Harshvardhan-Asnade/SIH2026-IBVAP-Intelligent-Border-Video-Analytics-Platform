import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Boolean, DateTime, func
from app.database import Base


class Camera(Base):
    __tablename__ = "cameras"

    id = Column(String(36), primary_key=True, default=lambda: f"cam-{uuid.uuid4().hex[:8]}")
    name = Column(String(255), nullable=False, index=True)
    rtsp_url = Column(String(1024), nullable=False)
    location_lat = Column(Float, nullable=True)
    location_lng = Column(Float, nullable=True)
    location_description = Column(String(500), nullable=True)
    camera_type = Column(String(50), default="FIXED", nullable=False)
    status = Column(String(20), default="INACTIVE", nullable=False, index=True)
    active = Column(Boolean, default=True, nullable=False, index=True)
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
        return f"<Camera(id={self.id}, name={self.name}, status={self.status}, active={self.active})>"
