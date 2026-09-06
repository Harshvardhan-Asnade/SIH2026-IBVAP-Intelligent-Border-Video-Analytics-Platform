import math
from typing import Optional
from fastapi import APIRouter, Depends, Query, status, Response
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.camera import (
    CameraCreate,
    CameraUpdate,
    CameraResponse,
    CameraListResponse,
    APIErrorResponse,
)
from app.services.camera_service import CameraService, to_camera_response
from app.api.errors import camera_not_found, camera_already_deactivated

router = APIRouter(prefix="/cameras", tags=["cameras"])


@router.post(
    "",
    response_model=CameraResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": APIErrorResponse, "description": "Invalid camera data or RTSP format"},
    },
)
async def create_camera(
    camera_in: CameraCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new camera. Default status is INACTIVE."""
    camera = await CameraService.create_camera(db, camera_in)
    return to_camera_response(camera)


@router.get(
    "",
    response_model=CameraListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_cameras(
    status: Optional[str] = Query(None, description="Filter by status (ACTIVE, INACTIVE, ERROR, DEACTIVATED)"),
    active: Optional[bool] = Query(None, description="Filter by active status"),
    search: Optional[str] = Query(None, description="Search by camera name or description"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """List cameras with optional filtering, search, and pagination."""
    cameras, total = await CameraService.list_cameras(
        db=db,
        status=status,
        active=active,
        search=search,
        page=page,
        page_size=page_size,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return CameraListResponse(
        items=[to_camera_response(c) for c in cameras],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{camera_id}",
    response_model=CameraResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def get_camera(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a camera by ID."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)
    return to_camera_response(camera)


@router.patch(
    "/{camera_id}",
    response_model=CameraResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
        400: {"model": APIErrorResponse, "description": "Invalid update data"},
    },
)
async def update_camera(
    camera_id: str,
    camera_in: CameraUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update camera configuration."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)
    updated = await CameraService.update_camera(db, camera, camera_in)
    return to_camera_response(updated)


@router.post(
    "/{camera_id}/deactivate",
    response_model=CameraResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
        400: {"model": APIErrorResponse, "description": "Already deactivated"},
    },
)
async def deactivate_camera(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Deactivate a camera (sets status to DEACTIVATED and active to False)."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)
    if camera.status == "DEACTIVATED" and not camera.active:
        raise camera_already_deactivated(camera_id)
    deactivated = await CameraService.deactivate_camera(db, camera)
    return to_camera_response(deactivated)


@router.post(
    "/{camera_id}/activate",
    response_model=CameraResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def activate_camera(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Reactivate a deactivated camera (sets status to INACTIVE and active to True)."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)
    camera.status = "INACTIVE"
    camera.active = True
    await db.commit()
    await db.refresh(camera)
    return to_camera_response(camera)


@router.delete(
    "/{camera_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": APIErrorResponse, "description": "Camera not found"},
    },
)
async def delete_camera(
    camera_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a camera permanently."""
    camera = await CameraService.get_camera(db, camera_id)
    if not camera:
        raise camera_not_found(camera_id)
    await CameraService.delete_camera(db, camera)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
