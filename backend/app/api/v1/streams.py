import logging
from typing import Optional
from fastapi import APIRouter, Depends, Response, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.camera_service import CameraService
from app.services.stream import stream_manager
from app.schemas.stream import (
    StreamStatusResponse,
    StreamActionResponse,
    AllStreamsStatusResponse,
)
from app.schemas.camera import APIErrorResponse
from app.api.errors import (
    camera_not_found,
    stream_not_found,
    stream_already_running,
    stream_frame_not_available,
    APIError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/streams", tags=["streams"])


@router.post(
    "/{camera_id}/start",
    response_model=StreamActionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
        400: {"model": APIErrorResponse, "description": "Stream already running or camera deactivated"},
    },
)
async def start_stream(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Start video streaming and frame extraction for a camera."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    if camera.status == "DEACTIVATED" or not camera.active:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CAMERA_DEACTIVATED",
            message=f"Cannot start stream: Camera '{camera_id}' is deactivated",
        )

    try:
        metrics = stream_manager.start_stream(camera_id, camera.rtsp_url)
    except ValueError as e:
        raise stream_already_running(camera_id)

    return StreamActionResponse(
        camera_id=camera_id,
        status=metrics.get("status", "STARTING"),
        message="Stream started successfully",
    )


@router.post(
    "/{camera_id}/stop",
    response_model=StreamActionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera or stream not found"},
    },
)
async def stop_stream(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Stop video streaming for a camera."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    try:
        metrics = stream_manager.stop_stream(camera_id)
    except KeyError:
        raise stream_not_found(camera_id)

    return StreamActionResponse(
        camera_id=camera_id,
        status=metrics.get("status", "INACTIVE"),
        message="Stream stopped successfully",
    )


@router.post(
    "/{camera_id}/restart",
    response_model=StreamActionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
        400: {"model": APIErrorResponse, "description": "Camera deactivated"},
    },
)
async def restart_stream(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Restart video streaming for a camera."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    if camera.status == "DEACTIVATED" or not camera.active:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CAMERA_DEACTIVATED",
            message=f"Cannot restart stream: Camera '{camera_id}' is deactivated",
        )

    metrics = stream_manager.restart_stream(camera_id, camera.rtsp_url)

    return StreamActionResponse(
        camera_id=camera_id,
        status=metrics.get("status", "STARTING"),
        message="Stream restarted successfully",
    )


@router.get(
    "/status",
    response_model=AllStreamsStatusResponse,
    status_code=status.HTTP_200_OK,
)
async def get_all_stream_statuses():
    """Get status and metrics for all active camera streams."""
    statuses = stream_manager.get_all_stream_status()
    active_count = sum(1 for s in statuses if s.get("status") == "ACTIVE")
    return AllStreamsStatusResponse(
        active_streams=active_count,
        streams=[StreamStatusResponse(**s) for s in statuses],
    )


@router.get(
    "/{camera_id}/status",
    response_model=StreamStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def get_stream_status(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get status and metrics for a specific camera stream."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    try:
        metrics = stream_manager.get_stream_status(camera_id)
        return StreamStatusResponse(**metrics)
    except KeyError:
        return StreamStatusResponse(
            camera_id=camera_id,
            status="INACTIVE",
            fps=0.0,
            frames_received=0,
            reconnect_count=0,
            uptime_seconds=0.0,
        )


@router.get(
    "/{camera_id}/frame",
    status_code=status.HTTP_200_OK,
    responses={
        200: {
            "content": {"image/jpeg": {}},
            "description": "Latest captured frame as JPEG image with optional AI bounding box overlay",
        },
        404: {"model": APIErrorResponse, "description": "Frame not available"},
    },
)
async def get_stream_frame(
    camera_id: str,
    overlay: bool = Query(False, description="Whether to render AI detection bounding box HUD overlay"),
    db: AsyncSession = Depends(get_db),
):
    """Get the latest captured video frame for development preview with optional AI bounding box overlay."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)

    jpeg_bytes = None

    if overlay:
        from app.ai.service import ai_service
        jpeg_bytes = ai_service.get_annotated_frame_jpeg(camera_id)

    if jpeg_bytes is None:
        try:
            jpeg_bytes = stream_manager.encode_frame_as_jpeg(camera_id)
        except KeyError:
            raise stream_not_found(camera_id)

    if jpeg_bytes is None:
        raise stream_frame_not_available(camera_id)

    return Response(content=jpeg_bytes, media_type="image/jpeg")

