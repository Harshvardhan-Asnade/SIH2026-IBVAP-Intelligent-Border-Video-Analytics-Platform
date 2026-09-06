"""API routes for Zone Management, Virtual Fences, and Recent Intrusion Events."""

import logging
from typing import Optional, List
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.zone_service import ZoneService
from app.analytics.zones.zone_engine import zone_engine
from app.schemas.zone import (
    ZoneCreate,
    ZoneUpdate,
    ZoneResponse,
    ZoneListResponse,
    ZoneGeometry,
    ZoneConfiguration,
    RecentIntrusionEventsResponse,
    IntrusionEventResponse,
)
from app.api.errors import (
    zone_not_found,
    camera_not_found,
    invalid_zone_data,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/zones", tags=["Zones & Virtual Fences"])


def _serialize_zone(zone) -> ZoneResponse:
    """Helper to convert Zone DB model to ZoneResponse schema."""
    geom = zone.geometry if isinstance(zone.geometry, dict) else {}
    conf = zone.configuration if isinstance(zone.configuration, dict) else {}

    return ZoneResponse(
        id=zone.id,
        camera_id=zone.camera_id,
        name=zone.name,
        zone_type=zone.zone_type,
        geometry=ZoneGeometry(**geom),
        enabled=zone.enabled,
        configuration=ZoneConfiguration(**conf),
        created_at=zone.created_at.isoformat(),
        updated_at=zone.updated_at.isoformat(),
    )


@router.post(
    "",
    response_model=ZoneResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new virtual fence zone",
)
async def create_zone(
    zone_in: ZoneCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new Polygon or Line zone assigned to a camera."""
    try:
        zone = await ZoneService.create_zone(db, zone_in)
        return _serialize_zone(zone)
    except KeyError as e:
        raise camera_not_found(zone_in.camera_id)
    except ValueError as e:
        raise invalid_zone_data(str(e))
    except Exception as e:
        logger.error("Failed to create zone: %s", e, exc_info=True)
        raise invalid_zone_data(f"Failed to create zone: {str(e)}")


@router.get(
    "/events/recent",
    response_model=RecentIntrusionEventsResponse,
    status_code=status.HTTP_200_OK,
    summary="Query recent in-memory spatial intrusion events",
)
async def get_recent_intrusion_events(
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    zone_id: Optional[str] = Query(None, description="Filter by zone ID"),
    event_type: Optional[str] = Query(None, description="ZONE_ENTRY, ZONE_EXIT, ZONE_DWELL, LINE_CROSSING"),
    track_id: Optional[int] = Query(None, description="Filter by Track ID"),
    limit: int = Query(50, ge=1, le=100, description="Max events to return"),
):
    """Retrieve recent spatial intrusion events from the in-memory ring buffer."""
    events = zone_engine.get_recent_events(
        camera_id=camera_id,
        zone_id=zone_id,
        event_type=event_type,
        track_id=track_id,
        limit=limit,
    )
    items = [IntrusionEventResponse(**e) for e in events]
    return RecentIntrusionEventsResponse(total=len(items), items=items)


@router.get(
    "",
    response_model=ZoneListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all configured zones",
)
async def list_zones(
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled state"),
    zone_type: Optional[str] = Query(None, description="Filter by zone type: POLYGON, LINE"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a list of configured virtual fence zones with optional filters."""
    zones = await ZoneService.list_zones(
        db=db,
        camera_id=camera_id,
        enabled=enabled,
        zone_type=zone_type,
    )
    items = [_serialize_zone(z) for z in zones]
    return ZoneListResponse(total=len(items), items=items)


@router.get(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    summary="Get zone by ID",
)
async def get_zone(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details for a specific virtual fence zone."""
    zone = await ZoneService.get_zone(db, zone_id)
    if not zone:
        raise zone_not_found(zone_id)
    return _serialize_zone(zone)


@router.patch(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    summary="Update an existing zone",
)
async def patch_zone(
    zone_id: str,
    zone_in: ZoneUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update zone configuration or geometry."""
    try:
        zone = await ZoneService.update_zone(db, zone_id, zone_in)
        if not zone:
            raise zone_not_found(zone_id)
        return _serialize_zone(zone)
    except ValueError as e:
        raise invalid_zone_data(str(e))
    except Exception as e:
        logger.error("Failed to update zone %s: %s", zone_id, e, exc_info=True)
        raise invalid_zone_data(f"Failed to update zone: {str(e)}")


@router.put(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    summary="Replace or update zone",
)
async def put_zone(
    zone_id: str,
    zone_in: ZoneUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update or replace an existing zone."""
    return await patch_zone(zone_id, zone_in, db)


@router.delete(
    "/{zone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a zone",
)
async def delete_zone(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete a virtual fence zone configuration."""
    deleted = await ZoneService.delete_zone(db, zone_id)
    if not deleted:
        raise zone_not_found(zone_id)
