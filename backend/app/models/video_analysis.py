"""SQLAlchemy database model for Video Investigation & Analysis jobs."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, BigInteger, JSON, DateTime, Text
from app.database import Base


def generate_analysis_id() -> str:
    return f"analysis-{uuid.uuid4().hex[:12]}"


class VideoAnalysisJob(Base):
    """Represents a batch video investigation and analysis job."""

    __tablename__ = "video_analysis_jobs"

    id = Column(String(36), primary_key=True, default=generate_analysis_id)
    filename = Column(String(255), nullable=False, index=True)
    storage_path = Column(String(1024), nullable=False)
    output_path = Column(String(1024), nullable=True)
    thumbnail_path = Column(String(1024), nullable=True)

    # Status: QUEUED, PROCESSING, COMPLETED, FAILED, CANCELLED
    status = Column(String(50), nullable=False, default="QUEUED", index=True)

    # Video stream metadata
    file_size_bytes = Column(BigInteger, nullable=False, default=0)
    mime_type = Column(String(100), nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    source_fps = Column(Float, nullable=True)
    frame_count = Column(Integer, nullable=True)
    duration_seconds = Column(Float, nullable=True)

    # Processing progress & metrics
    processed_frames = Column(Integer, nullable=False, default=0)
    progress_percent = Column(Float, nullable=False, default=0.0)
    detections_count = Column(Integer, nullable=False, default=0)
    tracks_count = Column(Integer, nullable=False, default=0)
    intrusion_events_count = Column(Integer, nullable=False, default=0)
    persons_detected = Column(Integer, nullable=False, default=0)
    vehicles_detected = Column(Integer, nullable=False, default=0)
    processing_time_seconds = Column(Float, nullable=False, default=0.0)
    avg_inference_fps = Column(Float, nullable=False, default=0.0)

    # Safe error description if failed
    error_message = Column(String(1024), nullable=True)

    # Video analysis configuration (detection toggles, confidence, etc.)
    configuration = Column(JSON, nullable=True)

    # Video-specific virtual zones (polygon / line definitions)
    zones = Column(JSON, nullable=True)

    # Aggregated results and timeline events list
    results_summary = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<VideoAnalysisJob(id='{self.id}', filename='{self.filename}', status='{self.status}')>"
