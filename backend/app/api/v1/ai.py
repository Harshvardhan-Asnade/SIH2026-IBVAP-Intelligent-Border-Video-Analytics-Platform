"""AI Perception API routes.

Provides endpoints for monitoring AI engine status, controlling per-camera AI inference workers,
and querying recent in-memory person & vehicle detections.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.camera_service import CameraService
from app.ai.service import ai_service
from app.schemas.ai import (
    AIStatusResponse,
    CameraAIStatusResponse,
    AIActionResponse,
    RecentDetectionsResponse,
    DetectionResponse,
    AIProfilesResponse,
    AIProfileInfo,
)
from app.schemas.camera import APIErrorResponse
from app.api.errors import (
    camera_not_found,
    ai_already_running,
    ai_not_running,
    ai_detector_not_ready,
    APIError,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ai"])


@router.get(
    "/ai/profiles",
    response_model=AIProfilesResponse,
    status_code=status.HTTP_200_OK,
    summary="Get approved user-facing AI profiles (Live Surveillance & Forensic / High Accuracy)",
)
async def get_ai_profiles():
    """Return the official IBVAP AI profiles: LIVE_SURVEILLANCE (YOLO26S) and FORENSIC_HIGH_ACCURACY (YOLO26M)."""
    from app.ai.profiles import AI_PROFILES_METADATA
    items = [AIProfileInfo(**data) for data in AI_PROFILES_METADATA.values()]
    return AIProfilesResponse(items=items, profiles=items, total=len(items))


@router.get(
    "/ai/status",
    response_model=AIStatusResponse,
    status_code=status.HTTP_200_OK,
)
async def get_ai_engine_status():
    """Get global AI perception engine status, model configuration, and active worker metrics."""
    return AIStatusResponse(**ai_service.get_status())


@router.get(
    "/ai/status/{camera_id}",
    response_model=CameraAIStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def get_camera_ai_status(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get AI inference metrics and status for a specific camera stream."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    metrics = ai_service.get_camera_ai_status(camera_id)
    return CameraAIStatusResponse(**metrics)


@router.post(
    "/ai/{camera_id}/start",
    response_model=AIActionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
        400: {"model": APIErrorResponse, "description": "Camera deactivated or AI already running"},
        503: {"model": APIErrorResponse, "description": "AI model not ready"},
    },
)
async def start_camera_ai(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Start AI object detection worker on the camera stream."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    if camera.status == "DEACTIVATED" or not camera.active:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CAMERA_DEACTIVATED",
            message=f"Cannot start AI: Camera '{camera_id}' is deactivated",
        )

    try:
        metrics = ai_service.start_camera_ai(camera_id)
    except ValueError:
        raise ai_already_running(camera_id)
    except RuntimeError as re:
        raise ai_detector_not_ready({"reason": str(re)})

    return AIActionResponse(
        camera_id=camera_id,
        status=metrics.get("ai_status", "ACTIVE"),
        message="AI detection worker started successfully",
    )


@router.post(
    "/ai/{camera_id}/stop",
    response_model=AIActionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera or AI worker not found"},
    },
)
async def stop_camera_ai(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Stop AI object detection worker on the camera stream."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    try:
        metrics = ai_service.stop_camera_ai(camera_id)
    except KeyError:
        raise ai_not_running(camera_id)

    return AIActionResponse(
        camera_id=camera_id,
        status=metrics.get("ai_status", "STOPPED"),
        message="AI detection worker stopped successfully",
    )


@router.get(
    "/detections/recent",
    response_model=RecentDetectionsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_recent_detections(
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    object_type: Optional[str] = Query(None, description="Filter by object type (e.g. person, car, truck)"),
    limit: int = Query(50, ge=1, le=200, description="Max detections to return"),
):
    """Query recent in-memory detections across active cameras."""
    items = ai_service.get_recent_detections(
        camera_id=camera_id,
        object_type=object_type,
        limit=limit,
    )
    return RecentDetectionsResponse(
        total=len(items),
        items=[DetectionResponse(**item) for item in items],
    )
