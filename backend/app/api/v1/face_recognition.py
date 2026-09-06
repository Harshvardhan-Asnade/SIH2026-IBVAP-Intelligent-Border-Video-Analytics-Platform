"""REST API Router for Face Recognition surveillance logs (Phase 10)."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.identity import (
    FaceRecognitionListResponse,
    FaceRecognitionStatsResponse,
)
from app.services.face_service import face_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/face-recognition", tags=["face-recognition"])


@router.get("/records", response_model=FaceRecognitionListResponse)
async def list_face_recognition_records(
    match_status: Optional[str] = Query(None, description="Filter by match status (KNOWN, UNKNOWN, LOW_CONFIDENCE)"),
    identity_id: Optional[str] = Query(None, description="Filter by matched identity ID"),
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    analysis_id: Optional[str] = Query(None, description="Filter by analysis ID"),
    source_type: Optional[str] = Query(None, description="Filter by source type (LIVE, VIDEO_ANALYSIS)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Records per page"),
    session: AsyncSession = Depends(get_db),
):
    """List observed face recognition events."""
    return await face_service.list_recognition_records(
        session=session,
        match_status=match_status,
        identity_id=identity_id,
        camera_id=camera_id,
        analysis_id=analysis_id,
        source_type=source_type,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=FaceRecognitionStatsResponse)
async def get_face_recognition_stats(session: AsyncSession = Depends(get_db)):
    """Retrieve operational statistics for facial identification."""
    return await face_service.get_stats(session=session)
