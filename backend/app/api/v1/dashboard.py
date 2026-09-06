"""Unified Border Command Center Dashboard API routes (Phase 8).

Aggregates operational KPIs, live stream health, AI metrics, active threats,
interactive map positions, and real-time activity timelines.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_

from app.database import get_db
from app.models.camera import Camera
from app.models.event import Event, Alert
from app.models.video_analysis import VideoAnalysisJob
from app.services.stream import stream_manager
from app.ai.service import ai_service
from app.schemas.dashboard import (
    DashboardKPIResponse,
    CameraKPI,
    StreamKPI,
    AIKPI,
    AlertKPI,
    InvestigationKPI,
    DashboardActivityItem,
    DashboardActivityResponse,
    DashboardMapCamera,
    DashboardMapResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dashboard", tags=["Command Center Dashboard"])


@router.get(
    "/kpi",
    response_model=DashboardKPIResponse,
    summary="Get unified operational KPIs for the Command Center",
)
async def get_dashboard_kpis(
    db: AsyncSession = Depends(get_db),
):
    """Compute live platform KPIs across cameras, streams, AI perception, alerts, and investigations."""
    # 1. Camera KPIs
    cam_query = select(Camera.status, func.count(Camera.id)).group_by(Camera.status)
    cam_results = await db.execute(cam_query)
    cam_counts = dict(cam_results.all())

    total_cams = sum(cam_counts.values())
    active_cams = cam_counts.get("ACTIVE", 0)
    inactive_cams = cam_counts.get("INACTIVE", 0)
    deactivated_cams = cam_counts.get("DEACTIVATED", 0)

    # 2. Stream KPIs
    stream_statuses = stream_manager.get_all_stream_status()
    active_streams = [s for s in stream_statuses if s.get("status") == "ACTIVE"]
    active_stream_count = len(active_streams)
    total_frames = sum(s.get("frames_received", 0) for s in active_streams)
    avg_fps = (sum(s.get("fps", 0.0) for s in active_streams) / len(active_streams)) if active_streams else 0.0

    # 3. AI KPIs
    ai_status = ai_service.get_status()
    ai_kpi = AIKPI(
        status=ai_status.get("status", "READY"),
        model_name=ai_status.get("model_name", "YOLO26S"),
        active_profile=ai_status.get("active_profile", "LIVE_SURVEILLANCE"),
        profile_display_name=ai_status.get("profile_display_name", "Live Surveillance"),
        active_workers=ai_status.get("active_workers", 0),
        total_detections=ai_status.get("total_detections_count", 0),
    )

    # 4. Alert KPIs
    unresolved_res = await db.execute(
        select(func.count(Alert.id)).where(Alert.status != "RESOLVED")
    )
    unresolved_count = unresolved_res.scalar() or 0

    new_alerts_res = await db.execute(
        select(func.count(Alert.id)).where(Alert.status == "NEW")
    )
    new_alerts_count = new_alerts_res.scalar() or 0

    high_crit_res = await db.execute(
        select(func.count(Alert.id)).where(
            and_(
                Alert.status != "RESOLVED",
                Alert.severity.in_(["HIGH", "CRITICAL"]),
            )
        )
    )
    high_crit_count = high_crit_res.scalar() or 0

    # 5. Events count
    total_events_res = await db.execute(select(func.count(Event.id)))
    total_events_count = total_events_res.scalar() or 0

    # 6. Video Investigation KPIs
    total_jobs_res = await db.execute(select(func.count(VideoAnalysisJob.id)))
    total_jobs = total_jobs_res.scalar() or 0

    completed_jobs_res = await db.execute(
        select(func.count(VideoAnalysisJob.id)).where(VideoAnalysisJob.status == "COMPLETED")
    )
    completed_jobs = completed_jobs_res.scalar() or 0

    processing_jobs_res = await db.execute(
        select(func.count(VideoAnalysisJob.id)).where(VideoAnalysisJob.status.in_(["QUEUED", "PROCESSING"]))
    )
    processing_jobs = processing_jobs_res.scalar() or 0

    return DashboardKPIResponse(
        timestamp=datetime.now(timezone.utc),
        cameras=CameraKPI(
            total=total_cams,
            active=active_cams,
            inactive=inactive_cams,
            deactivated=deactivated_cams,
        ),
        streams=StreamKPI(
            active_streams=active_stream_count,
            total_frames_received=total_frames,
            avg_fps=round(avg_fps, 1),
        ),
        ai=ai_kpi,
        alerts=AlertKPI(
            unresolved=unresolved_count,
            new=new_alerts_count,
            high_critical=high_crit_count,
        ),
        investigations=InvestigationKPI(
            total_jobs=total_jobs,
            completed=completed_jobs,
            processing=processing_jobs,
        ),
        total_events=total_events_count,
    )


@router.get(
    "/activity",
    response_model=DashboardActivityResponse,
    summary="Get unified activity timeline for the Command Center",
)
async def get_dashboard_activity(
    limit: int = Query(25, ge=1, le=100, description="Max activity items to retrieve"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve recent chronological activity across events, alerts, and investigations."""
    # Query recent events
    events_query = select(Event).order_by(desc(Event.created_at)).limit(limit)
    events_result = await db.execute(events_query)
    events = events_result.scalars().all()

    items: List[DashboardActivityItem] = []
    for ev in events:
        title = f"{ev.event_type.replace('_', ' ').title()}"
        if ev.zone_name:
            title += f" in '{ev.zone_name}'"

        items.append(
            DashboardActivityItem(
                id=ev.id,
                item_type="EVENT",
                title=title,
                description=ev.description or f"Event {ev.event_type} on {ev.camera_id or 'offline video'}",
                severity=ev.severity,
                status=ev.status,
                source_type=ev.source_type,
                source_name=ev.camera_id or (f"Analysis #{ev.analysis_id[:8]}" if ev.analysis_id else None),
                timestamp=ev.created_at,
                action_target_id=ev.id,
            )
        )

    return DashboardActivityResponse(
        items=items,
        total=len(items),
    )


@router.get(
    "/map",
    response_model=DashboardMapResponse,
    summary="Get camera geographical positions and operational threat states",
)
async def get_dashboard_map(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all cameras formatted for the Command Center tactical sector map."""
    cams_query = select(Camera).order_by(Camera.created_at.asc())
    cams_res = await db.execute(cams_query)
    cameras = cams_res.scalars().all()

    # Query active alerts grouped by camera
    alerts_query = (
        select(Event.camera_id, Alert.severity, func.count(Alert.id))
        .join(Alert, Alert.event_id == Event.id)
        .where(Alert.status != "RESOLVED", Event.camera_id != None)
        .group_by(Event.camera_id, Alert.severity)
    )
    alerts_res = await db.execute(alerts_query)
    camera_alerts_map = {}
    for cid, sev, cnt in alerts_res.all():
        if cid not in camera_alerts_map:
            camera_alerts_map[cid] = {"count": 0, "severities": set()}
        camera_alerts_map[cid]["count"] += cnt
        camera_alerts_map[cid]["severities"].add(sev)

    map_cams: List[DashboardMapCamera] = []
    for c in cameras:
        alert_info = camera_alerts_map.get(c.id, {"count": 0, "severities": set()})
        threat_level = "NORMAL"
        if "CRITICAL" in alert_info["severities"]:
            threat_level = "CRITICAL"
        elif "HIGH" in alert_info["severities"]:
            threat_level = "ALERT"
        elif alert_info["count"] > 0:
            threat_level = "ALERT"

        is_streaming = stream_manager.is_stream_active(c.id) if hasattr(stream_manager, "is_stream_active") else (c.status == "ACTIVE")
        ai_active = ai_service.is_ai_active(c.id)

        map_cams.append(
            DashboardMapCamera(
                id=c.id,
                name=c.name,
                location_description=c.location_description,
                location_lat=c.location_lat,
                location_lng=c.location_lng,
                camera_type=c.camera_type,
                status=c.status,
                is_streaming=is_streaming,
                ai_active=ai_active,
                recent_threat_level=threat_level,
                active_alerts_count=alert_info["count"],
            )
        )

    return DashboardMapResponse(
        cameras=map_cams,
        total=len(map_cams),
    )
