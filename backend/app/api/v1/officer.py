"""REST API routes for Officer Incident Response App (IBVAP Sentinel)."""

import logging
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.officer_service import (
    officer_service,
    OfficerIncidentNotFoundError,
    InvalidOfficerTransitionError,
)
from app.schemas.officer import (
    OfficerIncidentResponse,
    OfficerIncidentDetailResponse,
    OfficerIncidentListResponse,
    OfficerIncidentStatsResponse,
    IncidentAuditLogResponse,
    IncidentAcknowledgeRequest,
    IncidentAssignRequest,
    IncidentRespondRequest,
    IncidentEscalateRequest,
    IncidentResolveRequest,
    IncidentCommentRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/officer", tags=["Officer Response / Sentinel"])


def _extract_officer_name(req_name: Optional[str], header_name: Optional[str]) -> str:
    """Helper to resolve officer identity from body or header."""
    return (req_name or header_name or "Duty Officer").strip()


@router.get(
    "/incidents",
    response_model=OfficerIncidentListResponse,
    summary="List operational incidents for officer triage",
)
async def list_incidents(
    status: Optional[str] = Query(None, description="Filter by status: NEW, ACKNOWLEDGED, RESPONDING, ESCALATED, RESOLVED"),
    severity: Optional[str] = Query(None, description="Filter by severity: LOW, MEDIUM, HIGH, CRITICAL"),
    camera_id: Optional[str] = Query(None, description="Filter by Camera ID"),
    date_from: Optional[datetime] = Query(None, description="Filter incidents starting from UTC datetime"),
    date_to: Optional[datetime] = Query(None, description="Filter incidents ending at UTC datetime"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """Returns paginated incidents formatted for officer incident response."""
    items, total = await officer_service.list_incidents(
        session=db,
        status=status,
        severity=severity,
        camera_id=camera_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1
    return OfficerIncidentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/incidents/stats",
    response_model=OfficerIncidentStatsResponse,
    summary="Get operational KPI counts for Officer HUD",
)
async def get_stats(
    db: AsyncSession = Depends(get_db),
):
    """Returns active, critical, unacknowledged, and escalated incident counts."""
    return await officer_service.get_stats(session=db)


@router.get(
    "/incidents/{incident_id}",
    response_model=OfficerIncidentDetailResponse,
    summary="Get full incident dossier and timeline",
)
async def get_incident(
    incident_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full incident details, explainable reasons, and chronological audit trail."""
    try:
        return await officer_service.get_incident_detail(incident_id, session=db)
    except OfficerIncidentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": f"Incident '{incident_id}' not found."}},
        )


@router.post(
    "/incidents/{incident_id}/acknowledge",
    response_model=OfficerIncidentResponse,
    summary="Acknowledge incoming incident",
)
async def acknowledge_incident(
    incident_id: str,
    payload: IncidentAcknowledgeRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Transitions incident status to ACKNOWLEDGED."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.acknowledge_incident(
            incident_id=incident_id,
            officer_name=officer_name,
            notes=payload.notes,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")
    except InvalidOfficerTransitionError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))


@router.post(
    "/incidents/{incident_id}/respond",
    response_model=OfficerIncidentResponse,
    summary="Mark active response initiated",
)
async def respond_incident(
    incident_id: str,
    payload: IncidentRespondRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Transitions incident status to RESPONDING."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.respond_incident(
            incident_id=incident_id,
            officer_name=officer_name,
            unit_id=payload.unit_id,
            notes=payload.notes,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")
    except InvalidOfficerTransitionError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))


@router.post(
    "/incidents/{incident_id}/assign",
    response_model=OfficerIncidentResponse,
    summary="Assign incident to a patrol unit or officer",
)
async def assign_incident(
    incident_id: str,
    payload: IncidentAssignRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Assigns an incident to an authorized officer or squad."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.assign_incident(
            incident_id=incident_id,
            assigned_to=payload.assigned_to,
            officer_name=officer_name,
            notes=payload.notes,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")


@router.post(
    "/incidents/{incident_id}/escalate",
    response_model=OfficerIncidentResponse,
    summary="Escalate incident to supervisor",
)
async def escalate_incident(
    incident_id: str,
    payload: IncidentEscalateRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Escalates an incident to higher command."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.escalate_incident(
            incident_id=incident_id,
            officer_name=officer_name,
            escalated_to=payload.escalated_to,
            reason=payload.reason,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")
    except InvalidOfficerTransitionError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=OfficerIncidentResponse,
    summary="Resolve and close incident",
)
async def resolve_incident(
    incident_id: str,
    payload: IncidentResolveRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Closes incident with mandatory resolution details."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.resolve_incident(
            incident_id=incident_id,
            officer_name=officer_name,
            resolution_summary=payload.resolution_summary,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")
    except InvalidOfficerTransitionError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err))


@router.post(
    "/incidents/{incident_id}/comment",
    response_model=IncidentAuditLogResponse,
    summary="Add operational note or comment to incident timeline",
)
async def add_comment(
    incident_id: str,
    payload: IncidentCommentRequest,
    x_officer_name: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Appends an operational note to the audit trail."""
    officer_name = _extract_officer_name(payload.officer_name, x_officer_name)
    try:
        return await officer_service.add_comment(
            incident_id=incident_id,
            officer_name=officer_name,
            comment=payload.comment,
            session=db,
        )
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")


@router.get(
    "/incidents/{incident_id}/timeline",
    response_model=List[IncidentAuditLogResponse],
    summary="Get incident audit timeline",
)
async def get_timeline(
    incident_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Returns chronological audit steps taken on this incident."""
    try:
        detail = await officer_service.get_incident_detail(incident_id, session=db)
        return detail.timeline
    except OfficerIncidentNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found.")


@router.post(
    "/check-escalations",
    response_model=List[OfficerIncidentResponse],
    summary="Check and escalate overdue unacknowledged incidents",
)
async def check_escalations(
    timeout_seconds: int = 300,
    escalated_to: str = "Battalion Command HQ / Sector Supervisor",
    db: AsyncSession = Depends(get_db),
):
    """Triggers automated SLA escalation for unacknowledged critical/high breaches."""
    return await officer_service.check_and_escalate_unacknowledged(
        session=db,
        timeout_seconds=timeout_seconds,
        escalated_to=escalated_to,
    )



# =========================================================================
# Real-Time Officer WebSocket Endpoint (Phase 5)
# =========================================================================

import asyncio
from typing import Set
from fastapi import WebSocket, WebSocketDisconnect
from datetime import timezone
from app.database import AsyncSessionLocal


class OfficerWebSocketManager:
    """Manages active Officer App WebSocket connections, heartbeat, and real-time broadcasts."""

    def __init__(self) -> None:
        self._active_connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._active_connections.add(websocket)
        logger.info("Officer WebSocket client connected. Active: %d", len(self._active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._active_connections.discard(websocket)
        logger.info("Officer WebSocket client disconnected. Active: %d", len(self._active_connections))

    async def broadcast(self, message: dict) -> None:
        async with self._lock:
            if not self._active_connections:
                return
            dead = set()
            for ws in list(self._active_connections):
                try:
                    await ws.send_json(message)
                except Exception:
                    dead.add(ws)
            for ws in dead:
                self._active_connections.discard(ws)

    def broadcast_sync(self, message: dict) -> None:
        try:
            loop = self._loop
            if loop and loop.is_running():
                asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)
            else:
                try:
                    r_loop = asyncio.get_running_loop()
                    r_loop.create_task(self.broadcast(message))
                except RuntimeError:
                    pass
        except Exception as e:
            logger.debug("Failed broadcast_sync to officer ws: %s", e)


officer_ws_manager = OfficerWebSocketManager()


@router.websocket("/ws")
async def officer_websocket(websocket: WebSocket):
    """Dedicated real-time incident delivery channel for the Officer App."""
    await officer_ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
            elif msg_type == "sync":
                # Missed incident sync after reconnection
                since_str = data.get("since")
                since_dt = None
                if since_str:
                    try:
                        since_dt = datetime.fromisoformat(since_str.replace("Z", "+00:00"))
                    except Exception:
                        pass
                async with AsyncSessionLocal() as session:
                    incidents, total = await officer_service.list_incidents(
                        session=session,
                        date_from=since_dt,
                        page=1,
                        page_size=50,
                    )
                    await websocket.send_json({
                        "type": "sync_response",
                        "total": total,
                        "incidents": [inc.model_dump(mode="json") for inc in incidents],
                    })
    except WebSocketDisconnect:
        await officer_ws_manager.disconnect(websocket)
    except Exception as e:
        logger.debug("Officer WS disconnected: %s", e)
        await officer_ws_manager.disconnect(websocket)
