"""Service layer for Officer Incident Response and Lifecycle Management (Phase 20)."""

import logging
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict, Any

from sqlalchemy import select, func, desc, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.event import Event, Alert
from app.models.officer import IncidentResponse, IncidentAuditLog
from app.models.case import CaseEvidence
from app.models.vehicle import Vehicle
from app.schemas.officer import (
    OfficerIncidentResponse,
    OfficerIncidentDetailResponse,
    IncidentAuditLogResponse,
    OfficerIncidentStatsResponse,
    OfficerIncidentStatus,
    VALID_OFFICER_TRANSITIONS,
)

logger = logging.getLogger(__name__)


class OfficerIncidentNotFoundError(Exception):
    """Raised when incident response record is not found."""
    def __init__(self, incident_id: str):
        super().__init__(f"Incident '{incident_id}' not found.")
        self.incident_id = incident_id


class InvalidOfficerTransitionError(Exception):
    """Raised when an illegal lifecycle state transition is attempted."""
    def __init__(self, current_status: str, target_status: str):
        super().__init__(f"Cannot transition incident from '{current_status}' to '{target_status}'.")
        self.current_status = current_status
        self.target_status = target_status


class OfficerService:
    """Manages the officer incident lifecycle, triage state, and audit logs."""

    def _broadcast_incident_update(self, inc: IncidentResponse) -> None:
        """Helper to broadcast real-time incident status changes to connected officers and Command Center."""
        try:
            from app.api.v1.officer import officer_ws_manager
            payload = {
                "type": "incident_updated",
                "incident": self._serialize_incident(inc).model_dump(mode="json"),
            }
            officer_ws_manager.broadcast_sync(payload)
        except Exception as err:
            logger.debug("Officer WebSocket update broadcast skipped: %s", err)

        try:
            from app.api.v1.websocket_manager import ws_manager
            command_payload = {
                "type": "ALERT_STATUS_CHANGED",
                "alert": {
                    "id": inc.alert_id or inc.id,
                    "event_id": inc.event_id,
                    "status": inc.status,
                    "severity": inc.severity,
                    "assigned_to": inc.assigned_to,
                    "resolved_by": inc.resolved_by,
                    "updated_at": inc.updated_at.isoformat() if inc.updated_at else None,
                },
                "event": {
                    "id": inc.event_id,
                    "status": inc.status,
                    "updated_at": inc.updated_at.isoformat() if inc.updated_at else None,
                }
            }
            ws_manager.broadcast_sync(command_payload)
        except Exception as err:
            logger.debug("Command Center WebSocket update broadcast skipped: %s", err)

    async def get_or_create_incident(self, event_id: str, session: AsyncSession) -> IncidentResponse:
        """Ensure an IncidentResponse row exists for the specified Event."""
        stmt = select(IncidentResponse).where(IncidentResponse.event_id == event_id)
        result = await session.execute(stmt)
        inc = result.scalar_one_or_none()

        if not inc:
            # Fetch the underlying event to initialize severity & alert link
            ev_stmt = select(Event).options(selectinload(Event.alerts)).where(Event.id == event_id)
            ev_res = await session.execute(ev_stmt)
            event = ev_res.scalar_one_or_none()
            if not event:
                raise OfficerIncidentNotFoundError(event_id)

            alert_id = event.alerts[0].id if event.alerts else None
            inc = IncidentResponse(
                event_id=event.id,
                alert_id=alert_id,
                status="NEW",
                severity=event.severity or "HIGH",
            )
            session.add(inc)
            await session.flush()

            # Record initial audit entry
            log = IncidentAuditLog(
                incident_id=inc.id,
                actor_id="SYSTEM",
                action="CREATED",
                notes=f"Incident generated from security event '{event.event_type}' ({event.severity})",
            )
            session.add(log)
            await session.flush()

        return inc

    async def _resolve_incident_record(self, incident_id_or_event_id: str, session: AsyncSession) -> IncidentResponse:
        """Helper to find an incident by its primary key or underlying event_id."""
        stmt = (
            select(IncidentResponse)
            .options(
                selectinload(IncidentResponse.event).selectinload(Event.vehicle),
                selectinload(IncidentResponse.audit_logs),
            )
            .where(
                or_(
                    IncidentResponse.id == incident_id_or_event_id,
                    IncidentResponse.event_id == incident_id_or_event_id,
                )
            )
        )
        res = await session.execute(stmt)
        inc = res.scalar_one_or_none()

        if not inc:
            # Check if event exists and auto-create incident response
            ev_stmt = select(Event).where(Event.id == incident_id_or_event_id)
            ev_res = await session.execute(ev_stmt)
            ev = ev_res.scalar_one_or_none()
            if ev:
                inc = await self.get_or_create_incident(ev.id, session)
                await session.commit()
                # Re-query with relations
                return await self._resolve_incident_record(inc.id, session)
            raise OfficerIncidentNotFoundError(incident_id_or_event_id)

        return inc

    def _serialize_incident(self, inc: IncidentResponse) -> OfficerIncidentResponse:
        """Serializes an IncidentResponse and linked Event into OfficerIncidentResponse."""
        event: Event = inc.event
        extra = event.extra_data or {} if event else {}

        # Extract explainable fields
        confidence = extra.get("confidence")
        reason = extra.get("reason")
        explanation = extra.get("explanation")
        snapshot_path = extra.get("snapshot_path")
        evidence_url = extra.get("evidence_url")
        if not evidence_url and snapshot_path:
            evidence_url = f"/static/evidence/{snapshot_path}" if not snapshot_path.startswith("/") else snapshot_path
        if not evidence_url and event and (event.analysis_id or event.source_type == "VIDEO_ANALYSIS" or extra.get("metadata", {}).get("bbox") or extra.get("position")):
            evidence_url = f"/api/v1/evidence/{event.id}/snapshot"
            if not snapshot_path:
                snapshot_path = f"evi_{event.id}.jpg"

        plate_number = None
        if event and event.vehicle:
            plate_number = event.vehicle.plate_number
        elif extra.get("plate_number"):
            plate_number = extra.get("plate_number")

        return OfficerIncidentResponse(
            id=inc.id,
            event_id=inc.event_id,
            alert_id=inc.alert_id,
            event_type=event.event_type if event else "SECURITY_ALERT",
            source_type=event.source_type if event else "LIVE",
            severity=inc.severity,
            status=OfficerIncidentStatus(inc.status),
            object_type=event.object_type if event else "person",
            track_id=event.track_id if event else None,
            camera_id=event.camera_id if event else None,
            camera_name=extra.get("camera_name"),
            zone_id=event.zone_id if event else None,
            zone_name=event.zone_name if event else None,
            timestamp=event.timestamp if event else inc.created_at,
            confidence=float(confidence) if confidence is not None else None,
            reason=reason,
            explanation=explanation,
            description=event.description if event else "Operational incident",
            evidence_url=evidence_url,
            snapshot_path=snapshot_path,
            plate_number=plate_number,
            vehicle_id=event.vehicle_id if event else None,
            assigned_to=inc.assigned_to,
            acknowledged_by=inc.acknowledged_by,
            acknowledged_at=inc.acknowledged_at,
            response_started_at=inc.response_started_at,
            escalated_by=inc.escalated_by,
            escalated_to=inc.escalated_to,
            escalated_at=inc.escalated_at,
            escalation_reason=inc.escalation_reason,
            resolved_by=inc.resolved_by,
            resolved_at=inc.resolved_at,
            resolution_notes=inc.resolution_notes,
            created_at=inc.created_at,
            updated_at=inc.updated_at,
        )

    async def _sync_unmapped_events(self, session: AsyncSession) -> None:
        """Auto-sync any Events in the database that do not yet have an IncidentResponse row."""
        try:
            unmapped_stmt = (
                select(Event.id)
                .outerjoin(IncidentResponse, Event.id == IncidentResponse.event_id)
                .where(IncidentResponse.id.is_(None))
            )
            unmapped_res = await session.execute(unmapped_stmt)
            unmapped_ids = unmapped_res.scalars().all()
            if unmapped_ids:
                for eid in unmapped_ids:
                    await self.get_or_create_incident(eid, session)
                await session.commit()
        except Exception as e:
            logger.debug("Failed to auto-sync unmapped events to incidents: %s", e)

    async def list_incidents(
        self,
        session: AsyncSession,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        camera_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[OfficerIncidentResponse], int]:
        """List and paginate officer incidents with filtering."""
        await self._sync_unmapped_events(session)

        # Query matching events
        query = (
            select(IncidentResponse)
            .join(Event, IncidentResponse.event_id == Event.id)
            .options(
                selectinload(IncidentResponse.event).selectinload(Event.vehicle),
            )
        )
        count_query = (
            select(func.count(IncidentResponse.id))
            .join(Event, IncidentResponse.event_id == Event.id)
        )

        conditions = []
        if status:
            conditions.append(IncidentResponse.status == status.upper())
        if severity:
            conditions.append(IncidentResponse.severity == severity.upper())
        if camera_id:
            conditions.append(Event.camera_id == camera_id)
        if date_from:
            conditions.append(Event.timestamp >= date_from)
        if date_to:
            conditions.append(Event.timestamp <= date_to)

        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))

        # Order by newest first
        query = query.order_by(desc(IncidentResponse.created_at))

        # Pagination
        total = (await session.execute(count_query)).scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await session.execute(query)
        incidents = result.scalars().all()

        return [self._serialize_incident(inc) for inc in incidents], total

    async def get_stats(self, session: AsyncSession) -> OfficerIncidentStatsResponse:
        """Calculate dashboard operational KPIs for the Officer App."""
        await self._sync_unmapped_events(session)
        active_statuses = ["NEW", "ACKNOWLEDGED", "RESPONDING", "ESCALATED"]

        total_active_stmt = select(func.count(IncidentResponse.id)).where(IncidentResponse.status.in_(active_statuses))
        crit_stmt = select(func.count(IncidentResponse.id)).where(
            IncidentResponse.status.in_(active_statuses),
            IncidentResponse.severity == "CRITICAL",
        )
        high_stmt = select(func.count(IncidentResponse.id)).where(
            IncidentResponse.status.in_(active_statuses),
            IncidentResponse.severity == "HIGH",
        )
        med_stmt = select(func.count(IncidentResponse.id)).where(
            IncidentResponse.status.in_(active_statuses),
            IncidentResponse.severity == "MEDIUM",
        )
        unack_stmt = select(func.count(IncidentResponse.id)).where(IncidentResponse.status == "NEW")
        resp_stmt = select(func.count(IncidentResponse.id)).where(IncidentResponse.status == "RESPONDING")
        esc_stmt = select(func.count(IncidentResponse.id)).where(IncidentResponse.status == "ESCALATED")

        total_active = (await session.execute(total_active_stmt)).scalar() or 0
        crit = (await session.execute(crit_stmt)).scalar() or 0
        high = (await session.execute(high_stmt)).scalar() or 0
        med = (await session.execute(med_stmt)).scalar() or 0
        unack = (await session.execute(unack_stmt)).scalar() or 0
        resp = (await session.execute(resp_stmt)).scalar() or 0
        esc = (await session.execute(esc_stmt)).scalar() or 0

        return OfficerIncidentStatsResponse(
            total_active=total_active,
            critical_count=crit,
            high_count=high,
            medium_count=med,
            unacknowledged_count=unack,
            responding_count=resp,
            escalated_count=esc,
        )

    async def get_incident_detail(self, incident_id: str, session: AsyncSession) -> OfficerIncidentDetailResponse:
        """Retrieve full incident dossier including timeline and evidence."""
        inc = await self._resolve_incident_record(incident_id, session)
        base = self._serialize_incident(inc)

        timeline = [
            IncidentAuditLogResponse(
                id=log.id,
                incident_id=log.incident_id,
                actor_id=log.actor_id,
                action=log.action,
                notes=log.notes,
                timestamp=log.timestamp,
                extra_data=log.extra_data,
            )
            for log in inc.audit_logs
        ]

        return OfficerIncidentDetailResponse(
            **base.model_dump(),
            timeline=timeline,
        )

    async def acknowledge_incident(
        self,
        incident_id: str,
        officer_name: str,
        notes: Optional[str],
        session: AsyncSession,
    ) -> OfficerIncidentResponse:
        """Officer acknowledges incident, moving status from NEW to ACKNOWLEDGED."""
        inc = await self._resolve_incident_record(incident_id, session)
        current = OfficerIncidentStatus(inc.status)

        if OfficerIncidentStatus.ACKNOWLEDGED not in VALID_OFFICER_TRANSITIONS.get(current, set()):
            raise InvalidOfficerTransitionError(current.value, OfficerIncidentStatus.ACKNOWLEDGED.value)

        now = datetime.now(timezone.utc)
        inc.status = OfficerIncidentStatus.ACKNOWLEDGED.value
        inc.acknowledged_by = officer_name
        inc.acknowledged_at = now
        inc.updated_at = now

        # Synchronize Event & Alert state
        if inc.event:
            inc.event.status = "ACKNOWLEDGED"
            inc.event.acknowledged_at = now
            for alt in inc.event.alerts:
                alt.status = "ACKNOWLEDGED"
                alt.acknowledged_at = now

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="ACKNOWLEDGE",
            notes=notes or f"Incident acknowledged by {officer_name}",
        )
        try:
            session.add(log)
            await session.commit()
            await session.refresh(inc)
        except Exception:
            await session.rollback()
            raise
        self._broadcast_incident_update(inc)

        return self._serialize_incident(inc)

    async def respond_incident(
        self,
        incident_id: str,
        officer_name: str,
        unit_id: Optional[str],
        notes: Optional[str],
        session: AsyncSession,
    ) -> OfficerIncidentResponse:
        """Officer initiates tactical response, moving status to RESPONDING."""
        inc = await self._resolve_incident_record(incident_id, session)
        current = OfficerIncidentStatus(inc.status)

        if OfficerIncidentStatus.RESPONDING not in VALID_OFFICER_TRANSITIONS.get(current, set()):
            raise InvalidOfficerTransitionError(current.value, OfficerIncidentStatus.RESPONDING.value)

        now = datetime.now(timezone.utc)
        inc.status = OfficerIncidentStatus.RESPONDING.value
        if not inc.acknowledged_by:
            inc.acknowledged_by = officer_name
            inc.acknowledged_at = now
        if not inc.assigned_to:
            inc.assigned_to = officer_name

        inc.response_started_at = now
        inc.updated_at = now

        if inc.event:
            inc.event.status = "INVESTIGATING"

        audit_msg = f"Response commenced by {officer_name}"
        if unit_id:
            audit_msg += f" (Unit: {unit_id})"
        if notes:
            audit_msg += f" - {notes}"

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="RESPOND",
            notes=audit_msg,
            extra_data={"unit_id": unit_id} if unit_id else None,
        )
        try:
            session.add(log)
            await session.commit()
            await session.refresh(inc)
        except Exception:
            await session.rollback()
            raise
        self._broadcast_incident_update(inc)

        return self._serialize_incident(inc)

    async def assign_incident(
        self,
        incident_id: str,
        assigned_to: str,
        officer_name: str,
        notes: Optional[str],
        session: AsyncSession,
    ) -> OfficerIncidentResponse:
        """Assigns incident to a specific patrol officer or unit."""
        inc = await self._resolve_incident_record(incident_id, session)
        now = datetime.now(timezone.utc)
        inc.assigned_to = assigned_to
        inc.updated_at = now

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="ASSIGN",
            notes=notes or f"Assigned to {assigned_to} by {officer_name}",
            extra_data={"assigned_to": assigned_to},
        )
        try:
            session.add(log)
            await session.commit()
            await session.refresh(inc)
        except Exception:
            await session.rollback()
            raise
        self._broadcast_incident_update(inc)

        return self._serialize_incident(inc)

    async def escalate_incident(
        self,
        incident_id: str,
        officer_name: str,
        escalated_to: str,
        reason: str,
        session: AsyncSession,
    ) -> OfficerIncidentResponse:
        """Escalates an incident to command/supervisor level."""
        inc = await self._resolve_incident_record(incident_id, session)
        current = OfficerIncidentStatus(inc.status)

        if OfficerIncidentStatus.ESCALATED not in VALID_OFFICER_TRANSITIONS.get(current, set()):
            raise InvalidOfficerTransitionError(current.value, OfficerIncidentStatus.ESCALATED.value)

        now = datetime.now(timezone.utc)
        inc.status = OfficerIncidentStatus.ESCALATED.value
        inc.escalated_by = officer_name
        inc.escalated_to = escalated_to
        inc.escalated_at = now
        inc.escalation_reason = reason
        inc.updated_at = now

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="ESCALATE",
            notes=f"Escalated to {escalated_to}: {reason}",
            extra_data={"escalated_to": escalated_to, "reason": reason},
        )
        try:
            session.add(log)
            await session.commit()
            await session.refresh(inc)
        except Exception:
            await session.rollback()
            raise
        self._broadcast_incident_update(inc)

        return self._serialize_incident(inc)

    async def resolve_incident(
        self,
        incident_id: str,
        officer_name: str,
        resolution_summary: str,
        session: AsyncSession,
    ) -> OfficerIncidentResponse:
        """Resolves an incident with mandatory closing summary."""
        inc = await self._resolve_incident_record(incident_id, session)
        current = OfficerIncidentStatus(inc.status)

        if OfficerIncidentStatus.RESOLVED not in VALID_OFFICER_TRANSITIONS.get(current, set()):
            raise InvalidOfficerTransitionError(current.value, OfficerIncidentStatus.RESOLVED.value)

        now = datetime.now(timezone.utc)
        inc.status = OfficerIncidentStatus.RESOLVED.value
        inc.resolved_by = officer_name
        inc.resolved_at = now
        inc.resolution_notes = resolution_summary
        inc.updated_at = now

        # Synchronize Event & Alert state
        if inc.event:
            inc.event.status = "RESOLVED"
            inc.event.resolved_at = now
            for alt in inc.event.alerts:
                alt.status = "RESOLVED"
                alt.resolved_at = now

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="RESOLVE",
            notes=f"Resolved by {officer_name}: {resolution_summary}",
            extra_data={"summary": resolution_summary},
        )
        try:
            session.add(log)
            await session.commit()
            await session.refresh(inc)
        except Exception:
            await session.rollback()
            raise
        self._broadcast_incident_update(inc)

        return self._serialize_incident(inc)

    async def add_comment(
        self,
        incident_id: str,
        officer_name: str,
        comment: str,
        session: AsyncSession,
    ) -> IncidentAuditLogResponse:
        """Appends an operational remark/note into the audit trail."""
        inc = await self._resolve_incident_record(incident_id, session)
        now = datetime.now(timezone.utc)

        log = IncidentAuditLog(
            incident_id=inc.id,
            actor_id=officer_name,
            action="COMMENT",
            notes=comment,
        )
        try:
            session.add(log)
            inc.updated_at = now
            await session.commit()
            await session.refresh(log)
        except Exception:
            await session.rollback()
            raise

        return IncidentAuditLogResponse(
            id=log.id,
            incident_id=log.incident_id,
            actor_id=log.actor_id,
            action=log.action,
            notes=log.notes,
            timestamp=log.timestamp,
        )

    async def check_and_escalate_unacknowledged(
        self,
        session: AsyncSession,
        timeout_seconds: int = 300,
        escalated_to: str = "Battalion Command HQ / Sector Supervisor",
    ) -> List[OfficerIncidentResponse]:
        """Auto-escalates unacknowledged CRITICAL or HIGH incidents exceeding the SLA window."""
        now = datetime.now(timezone.utc)

        stmt = (
            select(IncidentResponse)
            .options(
                selectinload(IncidentResponse.event).selectinload(Event.vehicle),
                selectinload(IncidentResponse.audit_logs),
            )
            .where(
                IncidentResponse.status == OfficerIncidentStatus.NEW.value,
                IncidentResponse.severity.in_(["CRITICAL", "HIGH"]),
            )
        )
        result = await session.execute(stmt)
        candidates = result.scalars().all()

        escalated_list = []
        for inc in candidates:
            created_dt = inc.created_at
            if created_dt and created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            created_ts = created_dt.timestamp() if created_dt else now.timestamp()

            if (now.timestamp() - created_ts) >= timeout_seconds:
                inc.status = OfficerIncidentStatus.ESCALATED.value
                inc.escalated_to = escalated_to
                inc.escalated_at = now
                inc.escalation_reason = (
                    f"Automated SLA Escalation: Breach unacknowledged for >{timeout_seconds}s"
                )
                inc.updated_at = now

                log = IncidentAuditLog(
                    incident_id=inc.id,
                    actor_id="System Escalation Policy",
                    action="ESCALATE",
                    notes=f"Automated SLA breach escalation to {escalated_to}",
                    extra_data={"timeout_seconds": timeout_seconds, "severity": inc.severity},
                )
                session.add(log)
                escalated_list.append(inc)

        if escalated_list:
            await session.commit()
            for inc in escalated_list:
                await session.refresh(inc)
                self._broadcast_incident_update(inc)

        return [self._serialize_incident(inc) for inc in escalated_list]



officer_service = OfficerService()
