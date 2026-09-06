"""REST and WebSocket API routes for Security Events and Alerts (Phase 7)."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.event_service import (
    event_service,
    EventNotFoundError,
    AlertNotFoundError,
    InvalidStatusTransitionError,
)
from app.schemas.event import (
    EventResponse,
    EventListResponse,
    AlertResponse,
    AlertListResponse,
    EventSummaryResponse,
)
from app.api.errors import (
    event_not_found,
    alert_not_found,
    invalid_status_transition,
)
from app.api.v1.websocket_manager import ws_manager

logger = logging.getLogger(__name__)

events_router = APIRouter(prefix="/events", tags=["Events & Alerts"])
alerts_router = APIRouter(prefix="/alerts", tags=["Events & Alerts"])


def _serialize_event(event) -> EventResponse:
    """Helper to convert Event model to EventResponse schema."""
    return EventResponse(
        id=event.id,
        event_type=event.event_type,
        source_type=event.source_type,
        camera_id=event.camera_id,
        analysis_id=event.analysis_id,
        zone_id=event.zone_id,
        zone_name=event.zone_name,
        track_id=event.track_id,
        object_type=event.object_type,
        timestamp=event.timestamp,
        video_timestamp_sec=event.video_timestamp_sec,
        severity=event.severity,
        status=event.status,
        description=event.description,
        extra_data=event.extra_data,
        created_at=event.created_at,
        acknowledged_at=event.acknowledged_at,
        resolved_at=event.resolved_at,
    )


def _serialize_alert(alert) -> AlertResponse:
    """Helper to convert Alert model to AlertResponse schema."""
    ev_resp = _serialize_event(alert.event) if alert.event else None
    return AlertResponse(
        id=alert.id,
        event_id=alert.event_id,
        severity=alert.severity,
        status=alert.status,
        title=alert.title,
        message=alert.message,
        created_at=alert.created_at,
        acknowledged_at=alert.acknowledged_at,
        resolved_at=alert.resolved_at,
        event=ev_resp,
    )


# =========================================================================
# Events Endpoints
# =========================================================================

@events_router.get(
    "",
    response_model=EventListResponse,
    summary="List operational security events with filtering & pagination",
)
async def list_events(
    status: Optional[str] = Query(None, description="Filter by status: NEW, ACKNOWLEDGED, INVESTIGATING, RESOLVED"),
    severity: Optional[str] = Query(None, description="Filter by severity: LOW, MEDIUM, HIGH, CRITICAL"),
    event_type: Optional[str] = Query(None, description="Filter by event type: ZONE_ENTRY, ZONE_EXIT, ZONE_DWELL, LINE_CROSSING"),
    source_type: Optional[str] = Query(None, description="Filter by source: LIVE, VIDEO_ANALYSIS"),
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    analysis_id: Optional[str] = Query(None, description="Filter by analysis ID"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve paginated events matching filter criteria."""
    items, total = await event_service.list_events(
        session=db,
        status=status,
        severity=severity,
        event_type=event_type,
        source_type=source_type,
        camera_id=camera_id,
        analysis_id=analysis_id,
        page=page,
        page_size=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return EventListResponse(
        items=[_serialize_event(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@events_router.get(
    "/summary",
    response_model=EventSummaryResponse,
    summary="Get operational events and active alerts summary KPIs",
)
async def get_events_summary(
    db: AsyncSession = Depends(get_db),
):
    """Get count of total events, unresolved alerts, and breakdown by severity/status."""
    summary = await event_service.get_summary(db)
    return EventSummaryResponse(**summary)


@events_router.get(
    "/{event_id}",
    response_model=EventResponse,
    summary="Get security event details",
)
async def get_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get single security event by ID."""
    try:
        event = await event_service.get_event(event_id, db)
        return _serialize_event(event)
    except EventNotFoundError:
        raise event_not_found(event_id)


@events_router.post(
    "/{event_id}/acknowledge",
    response_model=EventResponse,
    summary="Acknowledge a security event",
)
async def acknowledge_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Transition event from NEW to ACKNOWLEDGED."""
    try:
        event = await event_service.acknowledge_event(event_id, db)
        return _serialize_event(event)
    except EventNotFoundError:
        raise event_not_found(event_id)
    except InvalidStatusTransitionError as e:
        raise invalid_status_transition(e.message, {"current": e.current_status, "target": e.target_status})


@events_router.post(
    "/{event_id}/investigate",
    response_model=EventResponse,
    summary="Move security event into investigation",
)
async def investigate_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Transition event from NEW or ACKNOWLEDGED to INVESTIGATING."""
    try:
        event = await event_service.investigate_event(event_id, db)
        return _serialize_event(event)
    except EventNotFoundError:
        raise event_not_found(event_id)
    except InvalidStatusTransitionError as e:
        raise invalid_status_transition(e.message, {"current": e.current_status, "target": e.target_status})


@events_router.post(
    "/{event_id}/resolve",
    response_model=EventResponse,
    summary="Resolve a security event",
)
async def resolve_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Transition event to RESOLVED."""
    try:
        event = await event_service.resolve_event(event_id, db)
        return _serialize_event(event)
    except EventNotFoundError:
        raise event_not_found(event_id)
    except InvalidStatusTransitionError as e:
        raise invalid_status_transition(e.message, {"current": e.current_status, "target": e.target_status})


@events_router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a security event",
)
async def delete_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete event and cascaded alerts."""
    try:
        await event_service.delete_event(event_id, db)
    except EventNotFoundError:
        raise event_not_found(event_id)


# =========================================================================
# Alerts Endpoints
# =========================================================================

@alerts_router.get(
    "",
    response_model=AlertListResponse,
    summary="List operator alerts with filtering & pagination",
)
async def list_alerts(
    status: Optional[str] = Query(None, description="Filter by alert status: NEW, ACKNOWLEDGED, RESOLVED"),
    severity: Optional[str] = Query(None, description="Filter by severity: LOW, MEDIUM, HIGH, CRITICAL"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve paginated alerts."""
    items, total = await event_service.list_alerts(
        session=db,
        status=status,
        severity=severity,
        page=page,
        page_size=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return AlertListResponse(
        items=[_serialize_alert(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@alerts_router.get(
    "/{alert_id}",
    response_model=AlertResponse,
    summary="Get alert details",
)
async def get_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get single alert by ID."""
    try:
        alert = await event_service.get_alert(alert_id, db)
        return _serialize_alert(alert)
    except AlertNotFoundError:
        raise alert_not_found(alert_id)


@alerts_router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertResponse,
    summary="Acknowledge an alert",
)
async def acknowledge_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Transition alert to ACKNOWLEDGED."""
    try:
        alert = await event_service.acknowledge_alert(alert_id, db)
        return _serialize_alert(alert)
    except AlertNotFoundError:
        raise alert_not_found(alert_id)
    except InvalidStatusTransitionError as e:
        raise invalid_status_transition(e.message, {"current": e.current_status, "target": e.target_status})


@alerts_router.post(
    "/{alert_id}/resolve",
    response_model=AlertResponse,
    summary="Resolve an alert",
)
async def resolve_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Transition alert to RESOLVED."""
    try:
        alert = await event_service.resolve_alert(alert_id, db)
        return _serialize_alert(alert)
    except AlertNotFoundError:
        raise alert_not_found(alert_id)
    except InvalidStatusTransitionError as e:
        raise invalid_status_transition(e.message, {"current": e.current_status, "target": e.target_status})


# =========================================================================
# Real-Time WebSocket Endpoint
# =========================================================================

@events_router.websocket("/ws")
async def events_websocket_endpoint(websocket: WebSocket):
    """Real-time WebSocket connection for streaming new security alerts."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep-alive receive loop
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as e:
        logger.debug("WebSocket client closed connection: %s", e)
        await ws_manager.disconnect(websocket)
