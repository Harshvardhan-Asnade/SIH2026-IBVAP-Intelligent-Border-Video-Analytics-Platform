"""API Router for Explainable Behavioral Analytics (Phase 11)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.event import Event
from app.services.behavior_service import behavior_service
from app.schemas.behavior import (
    BehaviorRuleResponse,
    BehaviorRuleUpdateRequest,
    BehaviorStatsResponse,
)

router = APIRouter(prefix="/behavior", tags=["Behavioral Analytics"])


@router.get("/rules", response_model=List[BehaviorRuleResponse])
def get_rules() -> List[BehaviorRuleResponse]:
    """Retrieve all configured behavioral surveillance rules and their parameters."""
    rules = behavior_service.get_rules()
    return [BehaviorRuleResponse(**r) for r in rules]


@router.get("/rules/{rule_id}", response_model=BehaviorRuleResponse)
def get_rule(rule_id: str) -> BehaviorRuleResponse:
    """Retrieve configuration of a specific behavioral rule."""
    rule = behavior_service.get_rule(rule_id)
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Behavioral rule with ID '{rule_id}' not found",
        )
    return BehaviorRuleResponse(**rule)


@router.put("/rules/{rule_id}", response_model=BehaviorRuleResponse)
def update_rule(rule_id: str, payload: BehaviorRuleUpdateRequest) -> BehaviorRuleResponse:
    """Update rule configuration (enabled status, severity, or threshold parameters)."""
    updated = behavior_service.update_rule(
        rule_id=rule_id,
        enabled=payload.enabled,
        severity=payload.severity,
        parameters=payload.parameters,
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Behavioral rule with ID '{rule_id}' not found",
        )
    return BehaviorRuleResponse(**updated)


@router.get("/stats", response_model=BehaviorStatsResponse)
def get_stats() -> BehaviorStatsResponse:
    """Retrieve behavioral detection statistics and recent observations."""
    data = behavior_service.get_stats()
    return BehaviorStatsResponse(**data)


@router.get("/events")
async def get_behavior_events(
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    event_type: Optional[str] = Query(None, description="Filter by specific behavior type"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve historical behavioral security events from the database."""
    behavioral_types = [
        "LOITERING",
        "REPEATED_ZONE_ENTRY",
        "DIRECTION_VIOLATION",
        "RAPID_MOVEMENT",
        "RESTRICTED_ZONE_ACTIVITY",
    ]

    stmt = select(Event).order_by(desc(Event.timestamp)).limit(limit)

    if event_type:
        stmt = stmt.where(Event.event_type == event_type.upper())
    else:
        stmt = stmt.where(Event.event_type.in_(behavioral_types))

    if camera_id:
        stmt = stmt.where(Event.camera_id == camera_id)

    result = await db.execute(stmt)
    events = result.scalars().all()

    return [
        {
            "id": ev.id,
            "event_type": ev.event_type,
            "source_type": ev.source_type,
            "camera_id": ev.camera_id,
            "analysis_id": ev.analysis_id,
            "zone_name": ev.zone_name,
            "track_id": ev.track_id,
            "object_type": ev.object_type,
            "severity": ev.severity,
            "status": ev.status,
            "description": ev.description,
            "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
            "video_timestamp_sec": ev.video_timestamp_sec,
            "extra_data": ev.extra_data,
        }
        for ev in events
    ]
