"""REST API Router for Vehicle Identification and Lifecycle - Phase 15."""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.vehicle import (
    VehicleResponse,
    VehicleDetailResponse,
    VehicleSightingResponse,
    VehicleListResponse,
    VehicleStatsResponse,
    VehicleUpdate,
)
from app.services.vehicle_service import vehicle_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


@router.get("", response_model=VehicleListResponse)
async def list_vehicles(
    plate_number: Optional[str] = Query(None, description="Search plate number (substring match)"),
    vehicle_type: Optional[str] = Query(None, description="Filter by vehicle type (car, truck, bus, motorcycle)"),
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    status: Optional[str] = Query(None, description="Filter by status (ACTIVE, EXITED, FLAGGED)"),
    start_time: Optional[datetime] = Query(None, description="Filter seen on or after timestamp"),
    end_time: Optional[datetime] = Query(None, description="Filter seen on or before timestamp"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Records per page"),
    session: AsyncSession = Depends(get_db),
):
    """List and filter identified vehicles with pagination."""
    return await vehicle_service.list_vehicles(
        session=session,
        plate_number=plate_number,
        vehicle_type=vehicle_type,
        camera_id=camera_id,
        status=status,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )


@router.get("/stats", response_model=VehicleStatsResponse)
async def get_vehicle_stats(session: AsyncSession = Depends(get_db)):
    """Retrieve operational statistics and counts for identified vehicles."""
    return await vehicle_service.get_stats(session=session)


@router.get("/search", response_model=List[VehicleResponse])
async def search_vehicles(
    q: str = Query(..., min_length=1, description="Search term for plate number or vehicle type"),
    limit: int = Query(10, ge=1, le=50, description="Max results"),
    session: AsyncSession = Depends(get_db),
):
    """Search vehicles by plate number or vehicle type."""
    return await vehicle_service.search_vehicles(session=session, query=q, limit=limit)


@router.get("/{vehicle_id}", response_model=VehicleDetailResponse)
async def get_vehicle_detail(vehicle_id: str, session: AsyncSession = Depends(get_db)):
    """Retrieve detailed vehicle identity profile, sightings, and associated events."""
    detail = await vehicle_service.get_vehicle_detail(session=session, vehicle_id=vehicle_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle '{vehicle_id}' not found",
        )
    return detail


@router.get("/{vehicle_id}/history", response_model=List[VehicleSightingResponse])
async def get_vehicle_history(
    vehicle_id: str,
    limit: int = Query(100, ge=1, le=500, description="Max sightings"),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve chronological sighting observations for a vehicle across all cameras."""
    vehicle = await vehicle_service.get_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle '{vehicle_id}' not found",
        )
    return await vehicle_service.get_vehicle_history(session=session, vehicle_id=vehicle_id, limit=limit)


@router.get("/{vehicle_id}/events", response_model=List[Dict[str, Any]])
async def get_vehicle_events(
    vehicle_id: str,
    limit: int = Query(50, ge=1, le=200, description="Max events"),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve security events associated with this vehicle identity."""
    vehicle = await vehicle_service.get_vehicle(session, vehicle_id)
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle '{vehicle_id}' not found",
        )
    return await vehicle_service.get_vehicle_events(session=session, vehicle_id=vehicle_id, limit=limit)


@router.patch("/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle(
    vehicle_id: str,
    body: VehicleUpdate,
    session: AsyncSession = Depends(get_db),
):
    """Update vehicle operational status, notes, or classification."""
    updated = await vehicle_service.update_vehicle_status(
        session=session,
        vehicle_id=vehicle_id,
        status=body.status,
        notes=body.notes,
        vehicle_type=body.vehicle_type,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle '{vehicle_id}' not found",
        )
    return VehicleResponse.model_validate(updated)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vehicle(vehicle_id: str, session: AsyncSession = Depends(get_db)):
    """Delete a vehicle identity and all its sightings."""
    deleted = await vehicle_service.delete_vehicle(session=session, vehicle_id=vehicle_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle '{vehicle_id}' not found",
        )
