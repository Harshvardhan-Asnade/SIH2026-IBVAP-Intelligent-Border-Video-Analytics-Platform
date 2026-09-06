"""Multi-Object Tracking API routes.

Provides endpoints for querying tracker status, per-camera tracking metrics,
and in-memory recent object trajectories and persistent Track IDs.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.camera_service import CameraService
from app.ai.service import ai_service
from app.schemas.tracking import (
    AllTrackingStatusResponse,
    CameraTrackingStatusResponse,
    RecentTracksResponse,
    TrackResponse,
)
from app.schemas.camera import APIErrorResponse
from app.api.errors import camera_not_found

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tracking"])


@router.get(
    "/tracking/status",
    response_model=AllTrackingStatusResponse,
    status_code=status.HTTP_200_OK,
)
async def get_all_tracking_status():
    """Get aggregate tracking status, total active tracks, and per-camera tracking metrics."""
    data = ai_service.get_tracking_status()
    return AllTrackingStatusResponse(
        tracker_type=data["tracker_type"],
        active_tracks_total=data["active_tracks_total"],
        total_tracks_created=data["total_tracks_created"],
        active_camera_trackers=data["active_camera_trackers"],
        cameras=[CameraTrackingStatusResponse(**cam) for cam in data["cameras"]],
    )


@router.get(
    "/tracking/status/{camera_id}",
    response_model=CameraTrackingStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def get_camera_tracking_status(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get tracking metrics and active track counts for a specific camera."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    metrics = ai_service.get_camera_tracking_status(camera_id)
    return CameraTrackingStatusResponse(**metrics)


@router.get(
    "/tracking/recent",
    response_model=RecentTracksResponse,
    status_code=status.HTTP_200_OK,
)
async def get_recent_tracks(
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    object_type: Optional[str] = Query(None, description="Filter by object type (e.g. person, car, truck)"),
    track_id: Optional[int] = Query(None, description="Filter by persistent Track ID"),
    limit: int = Query(50, ge=1, le=200, description="Max tracks to return"),
):
    """Query recent in-memory tracked objects with trajectories across active cameras."""
    items = ai_service.get_recent_tracks(
        camera_id=camera_id,
        object_type=object_type,
        track_id=track_id,
        limit=limit,
    )
    return RecentTracksResponse(
        total=len(items),
        items=[TrackResponse(**item) for item in items],
    )
