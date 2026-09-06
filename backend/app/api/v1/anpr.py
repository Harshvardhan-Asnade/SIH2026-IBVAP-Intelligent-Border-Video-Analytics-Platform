"""REST API Router for ANPR (Automatic Number Plate Recognition) - Phase 9."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.anpr import ANPRRecordResponse, ANPRListResponse, ANPRStatsResponse
from app.services.anpr_service import anpr_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/anpr", tags=["anpr"])


@router.get("/records", response_model=ANPRListResponse)
async def list_anpr_records(
    plate_text: Optional[str] = Query(None, description="Search plate number (substring match)"),
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    analysis_id: Optional[str] = Query(None, description="Filter by offline video analysis ID"),
    source_type: Optional[str] = Query(None, description="Filter by source type (LIVE, VIDEO_ANALYSIS)"),
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0, description="Filter by minimum recognition confidence"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Records per page"),
    session: AsyncSession = Depends(get_db),
):
    """List and filter recognized vehicle license plates."""
    return await anpr_service.list_records(
        session=session,
        plate_text=plate_text,
        camera_id=camera_id,
        analysis_id=analysis_id,
        source_type=source_type,
        min_confidence=min_confidence,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=ANPRStatsResponse)
async def get_anpr_stats(session: AsyncSession = Depends(get_db)):
    """Retrieve operational statistics for license plate recognition."""
    return await anpr_service.get_stats(session=session)


@router.get("/records/{record_id}", response_model=ANPRRecordResponse)
async def get_anpr_record(record_id: str, session: AsyncSession = Depends(get_db)):
    """Retrieve details of a single license plate recognition record."""
    record = await anpr_service.get_record(session=session, record_id=record_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ANPR record '{record_id}' not found",
        )
    return record


@router.delete("/records/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_anpr_record(record_id: str, session: AsyncSession = Depends(get_db)):
    """Delete an ANPR record and its crop image."""
    success = await anpr_service.delete_record(session=session, record_id=record_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ANPR record '{record_id}' not found",
        )
    return None
