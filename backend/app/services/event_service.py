"""Event and Alert Service (Phase 7).

Handles deterministic severity derivation, deduplication, operational persistence,
strict status lifecycles, and real-time WebSocket notifications.
"""

import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any

from sqlalchemy import select, func, desc, and_, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import AsyncSessionLocal
from app.models.event import Event, Alert
from app.models.camera import Camera
from app.models.video_analysis import VideoAnalysisJob
from app.analytics.zones.types import IntrusionEvent, IntrusionEventType
from app.api.v1.websocket_manager import ws_manager

logger = logging.getLogger(__name__)


class InvalidStatusTransitionError(Exception):
    """Raised when an invalid event or alert status transition is requested."""
    def __init__(self, current_status: str, target_status: str, message: Optional[str] = None):
        self.current_status = current_status
        self.target_status = target_status
        self.message = message or f"Invalid status transition from '{current_status}' to '{target_status}'"
        super().__init__(self.message)


class EventNotFoundError(Exception):
    """Raised when an event ID does not exist."""
    def __init__(self, event_id: str):
        self.event_id = event_id
        super().__init__(f"Event with ID '{event_id}' not found")


class AlertNotFoundError(Exception):
    """Raised when an alert ID does not exist."""
    def __init__(self, alert_id: str):
        self.alert_id = alert_id
        super().__init__(f"Alert with ID '{alert_id}' not found")


class EventService:
    """Service managing security events, alerts, lifecycle state machines, and real-time delivery."""

    # Deterministic severity mapping
    SEVERITY_MAP: Dict[str, str] = {
        "ZONE_ENTRY": "HIGH",
        "ZONE_DWELL": "HIGH",
        "LINE_CROSSING": "HIGH",
        "ZONE_EXIT": "LOW",
        "LOITERING": "HIGH",
        "REPEATED_ZONE_ENTRY": "CRITICAL",
        "DIRECTION_VIOLATION": "HIGH",
        "RAPID_MOVEMENT": "MEDIUM",
        "RESTRICTED_ZONE_ACTIVITY": "CRITICAL",
        "WATCHLIST_PERSON_IDENTIFIED": "CRITICAL",
        "UNAUTHORIZED_VEHICLE_ANPR": "CRITICAL",
        "FLAGGED_VEHICLE_SIGHTING": "HIGH",
        "CAMERA_OFFLINE": "HIGH",
        "STREAM_ERROR": "MEDIUM",
        "SYSTEM_ALERT": "MEDIUM",
    }

    # Allowed status transition graphs
    EVENT_TRANSITIONS: Dict[str, List[str]] = {
        "NEW": ["ACKNOWLEDGED", "INVESTIGATING"],
        "ACKNOWLEDGED": ["INVESTIGATING", "RESOLVED"],
        "INVESTIGATING": ["RESOLVED"],
        "RESOLVED": [],  # Terminal state
    }

    ALERT_TRANSITIONS: Dict[str, List[str]] = {
        "NEW": ["ACKNOWLEDGED", "RESOLVED"],
        "ACKNOWLEDGED": ["RESOLVED"],
        "RESOLVED": [],  # Terminal state
    }

    def __init__(self, deduplication_window_seconds: float = 2.0) -> None:
        self.deduplication_window_seconds = deduplication_window_seconds
        self._dedup_cache: Dict[Tuple[str, str, str, int, str], float] = {}
        self._dedup_lock = threading.Lock()

    def get_severity(self, event_type: str) -> str:
        """Derive deterministic severity based on event type."""
        return self.SEVERITY_MAP.get(event_type.upper(), "MEDIUM")

    def _is_duplicate(
        self,
        source_type: str,
        source_id: str,
        zone_id: str,
        track_id: int,
        event_type: str,
        current_time: float,
    ) -> bool:
        """Check if an identical event occurred within the deduplication window."""
        key = (source_type, source_id, zone_id, int(track_id), event_type)
        with self._dedup_lock:
            last_time = self._dedup_cache.get(key)
            if last_time is not None and (current_time - last_time) < self.deduplication_window_seconds:
                return True
            self._dedup_cache[key] = current_time

            # Periodic cleanup of old cache keys
            if len(self._dedup_cache) > 2000:
                cutoff = current_time - 60.0
                self._dedup_cache = {k: v for k, v in self._dedup_cache.items() if v > cutoff}

            return False

    def _format_event_text(
        self,
        event_type: str,
        object_type: str,
        track_id: int,
        zone_name: Optional[str],
        dwell_seconds: float = 0.0,
    ) -> Tuple[str, str, str]:
        """Generate human-readable title, description, and message."""
        obj = object_type.upper()
        zname = zone_name or "Restricted Zone"

        if event_type == "ZONE_ENTRY":
            title = f"Zone Intrusion ({zname})"
            desc = f"{obj} #{track_id} entered '{zname}'"
            msg = f"{obj} #{track_id} entered security zone '{zname}'."
        elif event_type == "ZONE_DWELL":
            title = f"Zone Dwell Alert ({zname})"
            desc = f"{obj} #{track_id} dwelling in '{zname}' ({dwell_seconds:.1f}s)"
            msg = f"{obj} #{track_id} exceeded dwell threshold ({dwell_seconds:.1f}s) in '{zname}'."
        elif event_type == "LINE_CROSSING":
            title = f"Perimeter Line Crossing ({zname})"
            desc = f"{obj} #{track_id} crossed line '{zname}'"
            msg = f"{obj} #{track_id} crossed virtual perimeter fence '{zname}'."
        elif event_type == "ZONE_EXIT":
            title = f"Zone Exit ({zname})"
            desc = f"{obj} #{track_id} exited '{zname}'"
            msg = f"{obj} #{track_id} exited security zone '{zname}'."
        else:
            title = f"Security Event ({event_type})"
            desc = f"{obj} #{track_id} {event_type} in '{zname}'"
            msg = f"{obj} #{track_id} triggered {event_type} in '{zname}'."

        return title, desc, msg

    async def _ensure_incident_response(
        self,
        event: Event,
        alert: Optional[Alert],
        session: AsyncSession,
    ) -> None:
        """Ensure an IncidentResponse record exists for Sentinel officer triage."""
        try:
            from app.models.officer import IncidentResponse, IncidentAuditLog
            inc = IncidentResponse(
                event_id=event.id,
                alert_id=alert.id if alert else None,
                status="NEW",
                severity=event.severity or "HIGH",
            )
            session.add(inc)
            await session.flush()
            log = IncidentAuditLog(
                incident_id=inc.id,
                actor_id="SYSTEM",
                action="CREATED",
                notes=f"Incident generated from security event '{event.event_type}' ({event.severity})",
            )
            session.add(log)
            await session.flush()
        except Exception as e:
            logger.debug("Failed to auto-create incident response for event %s: %s", event.id, e)

    async def record_intrusion_event(
        self,
        intrusion_event: IntrusionEvent,
        source_type: str,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
        session: Optional[AsyncSession] = None,
    ) -> Optional[Tuple[Event, Alert]]:
        """Record an operational event and create matching alert. Deduplicates within time window."""
        now_epoch = time.time()
        source_id = camera_id or analysis_id or "unknown"

        if self._is_duplicate(
            source_type=source_type,
            source_id=source_id,
            zone_id=intrusion_event.zone_id,
            track_id=intrusion_event.track_id,
            event_type=intrusion_event.event_type,
            current_time=now_epoch,
        ):
            logger.debug("Deduplicated event: %s track #%d in zone %s", intrusion_event.event_type, intrusion_event.track_id, intrusion_event.zone_id)
            return None

        # Build records
        event_id = f"evt-{uuid.uuid4().hex[:8]}"
        alert_id = f"alt-{uuid.uuid4().hex[:8]}"
        severity = self.get_severity(intrusion_event.event_type)

        title, description, message = self._format_event_text(
            event_type=intrusion_event.event_type,
            object_type=intrusion_event.object_type,
            track_id=intrusion_event.track_id,
            zone_name=intrusion_event.zone_name,
            dwell_seconds=intrusion_event.dwell_duration_seconds,
        )

        event_ts = intrusion_event.timestamp
        if isinstance(event_ts, str):
            try:
                event_ts = datetime.fromisoformat(event_ts)
            except Exception:
                event_ts = datetime.now(timezone.utc)
        elif not isinstance(event_ts, datetime):
            event_ts = datetime.now(timezone.utc)

        vehicle_id = None
        try:
            from app.services.vehicle_service import vehicle_service
            source_id = camera_id if source_type == "LIVE" else analysis_id
            vehicle_id = vehicle_service.get_cached_vehicle_id(source_type, source_id, int(intrusion_event.track_id))
        except Exception:
            pass

        db_event = Event(
            id=event_id,
            event_type=intrusion_event.event_type,
            source_type=source_type,
            camera_id=camera_id,
            analysis_id=analysis_id,
            vehicle_id=vehicle_id,
            zone_id=intrusion_event.zone_id,
            zone_name=intrusion_event.zone_name,
            track_id=int(intrusion_event.track_id),
            object_type=intrusion_event.object_type,
            timestamp=event_ts,
            video_timestamp_sec=video_timestamp_sec,
            severity=severity,
            status="NEW",
            description=description,
            extra_data={
                "position": list(intrusion_event.position) if intrusion_event.position else [],
                "dwell_duration_seconds": round(intrusion_event.dwell_duration_seconds, 1),
                "metadata": intrusion_event.metadata,
                "evidence_url": (intrusion_event.metadata or {}).get("evidence_url") if hasattr(intrusion_event, "metadata") else None,
                "snapshot_path": (intrusion_event.metadata or {}).get("snapshot_path") if hasattr(intrusion_event, "metadata") else None,
            },
        )

        db_alert = Alert(
            id=alert_id,
            event_id=event_id,
            severity=severity,
            status="NEW",
            title=title,
            message=message,
        )

        # Persistence
        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            session.add(db_event)
            session.add(db_alert)
            await self._ensure_incident_response(db_event, db_alert, session)
            await session.commit()
            await session.refresh(db_event)
            await session.refresh(db_alert)

            evidence_url = db_event.extra_data.get("evidence_url") if db_event.extra_data else None
            snapshot_path = db_event.extra_data.get("snapshot_path") if db_event.extra_data else None

            # Broadcast real-time notification over WebSocket
            payload = {
                "type": "NEW_ALERT",
                "alert": {
                    "id": db_alert.id,
                    "event_id": db_alert.event_id,
                    "severity": db_alert.severity,
                    "status": db_alert.status,
                    "title": db_alert.title,
                    "message": db_alert.message,
                    "created_at": db_alert.created_at.isoformat() if db_alert.created_at else None,
                },
                "event": {
                    "id": db_event.id,
                    "event_type": db_event.event_type,
                    "source_type": db_event.source_type,
                    "camera_id": db_event.camera_id,
                    "analysis_id": db_event.analysis_id,
                    "zone_name": db_event.zone_name,
                    "track_id": db_event.track_id,
                    "object_type": db_event.object_type,
                    "severity": db_event.severity,
                    "status": db_event.status,
                    "description": db_event.description,
                    "evidence_url": evidence_url,
                    "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    "video_timestamp_sec": db_event.video_timestamp_sec,
                },
            }
            ws_manager.broadcast_sync(payload)

            # Deliver to Officer Incident Response channel (Phase 5)
            try:
                from app.api.v1.officer import officer_ws_manager
                officer_payload = {
                    "type": "new_incident",
                    "incident": {
                        "id": db_event.id,
                        "event_id": db_event.id,
                        "alert_id": db_alert.id if db_alert else None,
                        "event_type": db_event.event_type,
                        "severity": db_event.severity,
                        "status": "NEW",
                        "object_type": db_event.object_type,
                        "track_id": db_event.track_id,
                        "camera_id": db_event.camera_id,
                        "zone_id": db_event.zone_id,
                        "zone_name": db_event.zone_name,
                        "description": db_event.description,
                        "evidence_url": evidence_url,
                        "snapshot_path": snapshot_path,
                        "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    },
                }
                officer_ws_manager.broadcast_sync(officer_payload)
            except Exception as e:
                logger.debug("Officer WebSocket dispatch skipped: %s", e)

            logger.info("Persisted Event %s and Alert %s (%s, %s)", event_id, alert_id, db_event.event_type, severity)
            return db_event, db_alert
        finally:
            if should_close:
                await session.close()

    def record_intrusion_event_sync(
        self,
        intrusion_event: IntrusionEvent,
        source_type: str = "VIDEO_ANALYSIS",
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
    ) -> None:
        """Synchronous non-blocking dispatcher for video analysis and background workers."""
        import threading
        def _run():
            import asyncio
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(
                    self.record_intrusion_event(
                        intrusion_event=intrusion_event,
                        source_type=source_type,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        video_timestamp_sec=video_timestamp_sec,
                    )
                )
                loop.close()
            except Exception as e:
                logger.debug("record_intrusion_event_sync error: %s", e)
        threading.Thread(target=_run, daemon=True).start()

    async def record_behavior_event(
        self,
        observation: Any,
        source_type: str,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
        session: Optional[AsyncSession] = None,
    ) -> Optional[Tuple[Event, Alert]]:
        """Record an operational behavioral event (Phase 11) and matching alert. Deduplicates within time window."""
        now_epoch = time.time()
        source_id = camera_id or analysis_id or "unknown"
        zone_id = observation.zone_id or "corridor"

        if self._is_duplicate(
            source_type=source_type,
            source_id=source_id,
            zone_id=zone_id,
            track_id=int(observation.track_id),
            event_type=observation.rule_type,
            current_time=now_epoch,
        ):
            logger.debug("Deduplicated behavior event: %s track #%d in zone %s", observation.rule_type, observation.track_id, zone_id)
            return None

        event_id = f"evt-{uuid.uuid4().hex[:8]}"
        alert_id = f"alt-{uuid.uuid4().hex[:8]}"
        severity = observation.severity or self.get_severity(observation.rule_type)

        title = f"Behavior Alert: {observation.rule_type.replace('_', ' ').title()}"
        description = observation.explanation
        message = observation.explanation

        event_ts = observation.timestamp
        if isinstance(event_ts, str):
            try:
                event_ts = datetime.fromisoformat(event_ts)
            except Exception:
                event_ts = datetime.now(timezone.utc)
        elif not isinstance(event_ts, datetime):
            event_ts = datetime.now(timezone.utc)

        db_event = Event(
            id=event_id,
            event_type=observation.rule_type,
            source_type=source_type,
            camera_id=camera_id,
            analysis_id=analysis_id,
            zone_id=observation.zone_id,
            zone_name=observation.zone_name,
            track_id=int(observation.track_id),
            object_type=observation.object_type,
            timestamp=event_ts,
            video_timestamp_sec=video_timestamp_sec or observation.video_timestamp_sec,
            severity=severity,
            status="NEW",
            description=description,
            extra_data={
                "position": list(observation.position) if observation.position else [],
                "rule_id": observation.rule_id,
                "confidence": getattr(observation, "confidence", 0.95),
                "reason": getattr(observation, "reason", observation.explanation),
                "explanation": observation.explanation,
                "metadata": observation.metadata,
            },
        )

        db_alert = Alert(
            id=alert_id,
            event_id=event_id,
            severity=severity,
            status="NEW",
            title=title,
            message=message,
        )

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            session.add(db_event)
            session.add(db_alert)
            await self._ensure_incident_response(db_event, db_alert, session)
            await session.commit()
            await session.refresh(db_event)
            await session.refresh(db_alert)

            # Broadcast real-time notification over WebSocket
            payload = {
                "type": "NEW_ALERT",
                "alert": {
                    "id": db_alert.id,
                    "event_id": db_alert.event_id,
                    "severity": db_alert.severity,
                    "status": db_alert.status,
                    "title": db_alert.title,
                    "message": db_alert.message,
                    "created_at": db_alert.created_at.isoformat() if db_alert.created_at else None,
                },
                "event": {
                    "id": db_event.id,
                    "event_type": db_event.event_type,
                    "source_type": db_event.source_type,
                    "camera_id": db_event.camera_id,
                    "analysis_id": db_event.analysis_id,
                    "zone_name": db_event.zone_name,
                    "track_id": db_event.track_id,
                    "object_type": db_event.object_type,
                    "severity": db_event.severity,
                    "status": db_event.status,
                    "description": db_event.description,
                    "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    "video_timestamp_sec": db_event.video_timestamp_sec,
                },
            }
            ws_manager.broadcast_sync(payload)

            # Deliver to Officer Incident Response channel (Sentinel)
            try:
                from app.api.v1.officer import officer_ws_manager
                officer_payload = {
                    "type": "new_incident",
                    "incident": {
                        "id": db_event.id,
                        "event_id": db_event.id,
                        "alert_id": db_alert.id if db_alert else None,
                        "event_type": db_event.event_type,
                        "severity": db_event.severity,
                        "status": "NEW",
                        "object_type": db_event.object_type,
                        "track_id": db_event.track_id,
                        "camera_id": db_event.camera_id,
                        "zone_id": db_event.zone_id,
                        "zone_name": db_event.zone_name,
                        "description": db_event.description,
                        "explanation": observation.explanation,
                        "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    },
                }
                officer_ws_manager.broadcast_sync(officer_payload)
            except Exception as e:
                logger.debug("Officer WebSocket dispatch skipped: %s", e)

            logger.info("Persisted Behavioral Event %s and Alert %s (%s, %s)", event_id, alert_id, db_event.event_type, severity)
            return db_event, db_alert
        finally:
            if should_close:
                await session.close()

    async def record_watchlist_match_event(
        self,
        identity_id: str,
        name: str,
        category: str,
        confidence: float,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        track_id: Optional[int] = None,
        crop_path: Optional[str] = None,
        bbox: Optional[List[int]] = None,
        video_timestamp_sec: Optional[float] = None,
        session: Optional[AsyncSession] = None,
    ) -> Optional[Tuple[Event, Alert]]:
        """Record a security event when a person on the watchlist or POI gallery is detected."""
        now_epoch = time.time()
        source_id = camera_id or analysis_id or "unknown"
        if self._is_duplicate("FACE_MATCH", source_id, identity_id, int(track_id or 0), "WATCHLIST_MATCH", now_epoch):
            return None

        event_id = f"evt-{uuid.uuid4().hex[:8]}"
        alert_id = f"alt-{uuid.uuid4().hex[:8]}"
        severity = "CRITICAL" if category.upper() in ("SUSPECT", "POI", "WATCHLIST", "TERRORIST") else "HIGH"

        description = f"Watchlist person identified: '{name}' ({category}) with {int(round(confidence * 100))}% confidence"
        title = f"SECURITY ALERT: Watchlist Match — {name}"
        now_dt = datetime.now(timezone.utc)

        evidence_url = f"/static/faces/{crop_path}" if crop_path else None

        db_event = Event(
            id=event_id,
            event_type="WATCHLIST_PERSON_IDENTIFIED",
            source_type="LIVE" if camera_id else "VIDEO_ANALYSIS",
            camera_id=camera_id,
            analysis_id=analysis_id,
            track_id=track_id,
            object_type="person",
            timestamp=now_dt,
            video_timestamp_sec=video_timestamp_sec,
            severity=severity,
            status="NEW",
            description=description,
            extra_data={
                "identity_id": identity_id,
                "identity_name": name,
                "category": category,
                "confidence": round(confidence, 3),
                "bbox": bbox,
                "snapshot_path": crop_path,
                "evidence_url": evidence_url,
                "explanation": f"Facial recognition match against border watch list. Category: {category}.",
            },
        )
        db_alert = Alert(
            id=alert_id,
            event_id=event_id,
            severity=severity,
            status="NEW",
            title=title,
            message=description,
        )

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            session.add(db_event)
            session.add(db_alert)
            await self._ensure_incident_response(db_event, db_alert, session)
            await session.commit()
            await session.refresh(db_event)
            await session.refresh(db_alert)

            # Dual-channel broadcast
            ws_manager.broadcast_sync({
                "type": "NEW_ALERT",
                "alert": {
                    "id": db_alert.id,
                    "event_id": db_alert.event_id,
                    "severity": db_alert.severity,
                    "status": db_alert.status,
                    "title": db_alert.title,
                    "message": db_alert.message,
                    "created_at": db_alert.created_at.isoformat() if db_alert.created_at else None,
                },
                "event": {
                    "id": db_event.id,
                    "event_type": db_event.event_type,
                    "source_type": db_event.source_type,
                    "camera_id": db_event.camera_id,
                    "severity": db_event.severity,
                    "status": db_event.status,
                    "description": db_event.description,
                    "evidence_url": evidence_url,
                    "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                },
            })

            try:
                from app.api.v1.officer import officer_ws_manager
                officer_ws_manager.broadcast_sync({
                    "type": "new_incident",
                    "incident": {
                        "id": db_event.id,
                        "event_id": db_event.id,
                        "alert_id": db_alert.id,
                        "event_type": db_event.event_type,
                        "severity": db_event.severity,
                        "status": "NEW",
                        "object_type": "person",
                        "track_id": db_event.track_id,
                        "camera_id": db_event.camera_id,
                        "description": db_event.description,
                        "explanation": f"Facial feature matching detected {name} ({category})",
                        "evidence_url": evidence_url,
                        "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    },
                })
            except Exception as e:
                logger.debug("Officer WebSocket dispatch skipped: %s", e)

            return db_event, db_alert
        finally:
            if should_close:
                await session.close()

    async def record_flagged_vehicle_event(
        self,
        vehicle_id: str,
        plate_number: str,
        vehicle_type: str,
        status: str = "FLAGGED",
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        track_id: Optional[int] = None,
        crop_path: Optional[str] = None,
        bbox: Optional[List[int]] = None,
        video_timestamp_sec: Optional[float] = None,
        session: Optional[AsyncSession] = None,
        confidence: Optional[float] = None,
        source_type: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional[Tuple[Event, Alert]]:
        """Record a security event when a flagged/suspicious vehicle or ANPR target is sighted."""
        now_epoch = time.time()
        source_id = camera_id or analysis_id or "unknown"
        if self._is_duplicate("VEHICLE_FLAG", source_id, plate_number, int(track_id or 0), "ANPR_FLAGGED", now_epoch):
            return None

        event_id = f"evt-{uuid.uuid4().hex[:8]}"
        alert_id = f"alt-{uuid.uuid4().hex[:8]}"
        severity = "CRITICAL" if status.upper() in ("FLAGGED", "BLACKLISTED", "STOLEN") else "HIGH"

        description = f"Flagged vehicle sighting: Plate '{plate_number}' ({vehicle_type}) marked as {status}"
        title = f"SECURITY ALERT: Flagged Vehicle Sighted — {plate_number}"
        now_dt = datetime.now(timezone.utc)

        evidence_url = f"/static/anpr/{crop_path}" if crop_path else None

        db_event = Event(
            id=event_id,
            event_type="UNAUTHORIZED_VEHICLE_ANPR",
            source_type="LIVE" if camera_id else "VIDEO_ANALYSIS",
            camera_id=camera_id,
            analysis_id=analysis_id,
            vehicle_id=vehicle_id,
            track_id=track_id,
            object_type=vehicle_type,
            timestamp=now_dt,
            video_timestamp_sec=video_timestamp_sec,
            severity=severity,
            status="NEW",
            description=description,
            extra_data={
                "plate_number": plate_number,
                "vehicle_id": vehicle_id,
                "vehicle_type": vehicle_type,
                "status": status,
                "bbox": bbox,
                "snapshot_path": crop_path,
                "evidence_url": evidence_url,
                "explanation": f"Automatic Number Plate Recognition matched flagged vehicle register. Status: {status}.",
            },
        )
        db_alert = Alert(
            id=alert_id,
            event_id=event_id,
            severity=severity,
            status="NEW",
            title=title,
            message=description,
        )

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            session.add(db_event)
            session.add(db_alert)
            await self._ensure_incident_response(db_event, db_alert, session)
            await session.commit()
            await session.refresh(db_event)
            await session.refresh(db_alert)

            # Dual-channel broadcast
            ws_manager.broadcast_sync({
                "type": "NEW_ALERT",
                "alert": {
                    "id": db_alert.id,
                    "event_id": db_alert.event_id,
                    "severity": db_alert.severity,
                    "status": db_alert.status,
                    "title": db_alert.title,
                    "message": db_alert.message,
                    "created_at": db_alert.created_at.isoformat() if db_alert.created_at else None,
                },
                "event": {
                    "id": db_event.id,
                    "event_type": db_event.event_type,
                    "source_type": db_event.source_type,
                    "camera_id": db_event.camera_id,
                    "vehicle_id": vehicle_id,
                    "severity": db_event.severity,
                    "status": db_event.status,
                    "description": db_event.description,
                    "evidence_url": evidence_url,
                    "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                },
            })

            try:
                from app.api.v1.officer import officer_ws_manager
                officer_ws_manager.broadcast_sync({
                    "type": "new_incident",
                    "incident": {
                        "id": db_event.id,
                        "event_id": db_event.id,
                        "alert_id": db_alert.id,
                        "event_type": db_event.event_type,
                        "severity": db_event.severity,
                        "status": "NEW",
                        "object_type": vehicle_type,
                        "track_id": db_event.track_id,
                        "camera_id": db_event.camera_id,
                        "plate_number": plate_number,
                        "vehicle_id": vehicle_id,
                        "description": db_event.description,
                        "explanation": f"ANPR correlation matched flagged plate {plate_number}",
                        "evidence_url": evidence_url,
                        "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    },
                })
            except Exception as e:
                logger.debug("Officer WebSocket dispatch skipped: %s", e)

            return db_event, db_alert
        finally:
            if should_close:
                await session.close()

    async def record_system_event(
        self,
        event_type: str,
        camera_id: Optional[str] = None,
        severity: str = "HIGH",
        title: Optional[str] = None,
        message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        session: Optional[AsyncSession] = None,
        description: Optional[str] = None,
        extra_data: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Optional[Tuple[Event, Alert]]:
        """Record an operational system health event (e.g. CAMERA_OFFLINE, STREAM_ERROR)."""
        now_epoch = time.time()
        source_id = camera_id or "system"
        if self._is_duplicate("SYSTEM", source_id, "health", 0, event_type, now_epoch):
            return None

        event_id = f"evt-{uuid.uuid4().hex[:8]}"
        alert_id = f"alt-{uuid.uuid4().hex[:8]}"

        event_title = title or f"SYSTEM ALERT: {event_type.replace('_', ' ').title()}"
        event_desc = description or message or f"System health alert detected on {source_id}"
        event_extra = extra_data or details or {}
        now_dt = datetime.now(timezone.utc)

        db_event = Event(
            id=event_id,
            event_type=event_type,
            source_type="SYSTEM",
            camera_id=camera_id,
            object_type="system",
            timestamp=now_dt,
            severity=severity,
            status="NEW",
            description=event_desc,
            extra_data=event_extra,
        )
        db_alert = Alert(
            id=alert_id,
            event_id=event_id,
            severity=severity,
            status="NEW",
            title=event_title,
            message=event_desc,
        )

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            session.add(db_event)
            session.add(db_alert)
            await self._ensure_incident_response(db_event, db_alert, session)
            await session.commit()
            await session.refresh(db_event)
            await session.refresh(db_alert)

            # Dual-channel broadcast
            ws_manager.broadcast_sync({
                "type": "NEW_ALERT",
                "alert": {
                    "id": db_alert.id,
                    "event_id": db_alert.event_id,
                    "severity": db_alert.severity,
                    "status": db_alert.status,
                    "title": db_alert.title,
                    "message": db_alert.message,
                    "created_at": db_alert.created_at.isoformat() if db_alert.created_at else None,
                },
                "event": {
                    "id": db_event.id,
                    "event_type": db_event.event_type,
                    "source_type": db_event.source_type,
                    "camera_id": db_event.camera_id,
                    "severity": db_event.severity,
                    "status": db_event.status,
                    "description": db_event.description,
                    "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                },
            })

            try:
                from app.api.v1.officer import officer_ws_manager
                officer_ws_manager.broadcast_sync({
                    "type": "new_incident",
                    "incident": {
                        "id": db_event.id,
                        "event_id": db_event.id,
                        "alert_id": db_alert.id,
                        "event_type": db_event.event_type,
                        "severity": db_event.severity,
                        "status": "NEW",
                        "object_type": "system",
                        "camera_id": db_event.camera_id,
                        "description": db_event.description,
                        "explanation": f"System health notification: {event_desc}",
                        "timestamp": db_event.timestamp.isoformat() if db_event.timestamp else None,
                    },
                })
            except Exception as e:
                logger.debug("Officer WebSocket dispatch skipped: %s", e)

            return db_event, db_alert
        finally:
            if should_close:
                await session.close()


    # --- Lifecycle State Transitions ---

    async def acknowledge_event(self, event_id: str, session: AsyncSession) -> Event:
        """Acknowledge an event (transitions NEW -> ACKNOWLEDGED)."""
        result = await session.execute(
            select(Event).options(selectinload(Event.alerts)).where(Event.id == event_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise EventNotFoundError(event_id)

        target = "ACKNOWLEDGED"
        if target not in self.EVENT_TRANSITIONS.get(event.status, []):
            raise InvalidStatusTransitionError(event.status, target)

        now = datetime.now(timezone.utc)
        event.status = target
        event.acknowledged_at = now

        # Update linked alerts
        for alert in event.alerts:
            if alert.status == "NEW":
                alert.status = "ACKNOWLEDGED"
                alert.acknowledged_at = now

        await session.commit()
        await session.refresh(event)
        return event

    async def investigate_event(self, event_id: str, session: AsyncSession) -> Event:
        """Move event into investigation (transitions NEW|ACKNOWLEDGED -> INVESTIGATING)."""
        result = await session.execute(
            select(Event).options(selectinload(Event.alerts)).where(Event.id == event_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise EventNotFoundError(event_id)

        target = "INVESTIGATING"
        if target not in self.EVENT_TRANSITIONS.get(event.status, []):
            raise InvalidStatusTransitionError(event.status, target)

        event.status = target
        await session.commit()
        await session.refresh(event)
        return event

    async def resolve_event(self, event_id: str, session: AsyncSession) -> Event:
        """Resolve an event (transitions ACKNOWLEDGED|INVESTIGATING -> RESOLVED)."""
        result = await session.execute(
            select(Event).options(selectinload(Event.alerts)).where(Event.id == event_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise EventNotFoundError(event_id)

        target = "RESOLVED"
        if target not in self.EVENT_TRANSITIONS.get(event.status, []):
            raise InvalidStatusTransitionError(event.status, target)

        now = datetime.now(timezone.utc)
        event.status = target
        event.resolved_at = now

        # Resolve linked alerts
        for alert in event.alerts:
            if alert.status != "RESOLVED":
                alert.status = "RESOLVED"
                alert.resolved_at = now

        await session.commit()
        await session.refresh(event)
        return event

    async def acknowledge_alert(self, alert_id: str, session: AsyncSession) -> Alert:
        """Acknowledge an alert (transitions NEW -> ACKNOWLEDGED)."""
        result = await session.execute(
            select(Alert).options(selectinload(Alert.event)).where(Alert.id == alert_id)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise AlertNotFoundError(alert_id)

        target = "ACKNOWLEDGED"
        if target not in self.ALERT_TRANSITIONS.get(alert.status, []):
            raise InvalidStatusTransitionError(alert.status, target)

        now = datetime.now(timezone.utc)
        alert.status = target
        alert.acknowledged_at = now

        if alert.event and alert.event.status == "NEW":
            alert.event.status = "ACKNOWLEDGED"
            alert.event.acknowledged_at = now

        await session.commit()
        await session.refresh(alert)
        return alert

    async def resolve_alert(self, alert_id: str, session: AsyncSession) -> Alert:
        """Resolve an alert (transitions NEW|ACKNOWLEDGED -> RESOLVED)."""
        result = await session.execute(
            select(Alert).options(selectinload(Alert.event)).where(Alert.id == alert_id)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise AlertNotFoundError(alert_id)

        target = "RESOLVED"
        if target not in self.ALERT_TRANSITIONS.get(alert.status, []):
            raise InvalidStatusTransitionError(alert.status, target)

        now = datetime.now(timezone.utc)
        alert.status = target
        alert.resolved_at = now

        if alert.event and alert.event.status != "RESOLVED":
            alert.event.status = "RESOLVED"
            alert.event.resolved_at = now

        await session.commit()
        await session.refresh(alert)
        return alert

    async def get_event(self, event_id: str, session: AsyncSession) -> Event:
        """Get event details by ID."""
        result = await session.execute(
            select(Event).options(selectinload(Event.alerts)).where(Event.id == event_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise EventNotFoundError(event_id)
        return event

    async def get_alert(self, alert_id: str, session: AsyncSession) -> Alert:
        """Get alert details by ID."""
        result = await session.execute(
            select(Alert).options(selectinload(Alert.event)).where(Alert.id == alert_id)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise AlertNotFoundError(alert_id)
        return alert

    async def list_events(
        self,
        session: AsyncSession,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        event_type: Optional[str] = None,
        source_type: Optional[str] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Event], int]:
        """List events with multi-criteria filtering and pagination."""
        query = select(Event).options(selectinload(Event.alerts))
        count_query = select(func.count(Event.id))

        filters = []
        if status:
            filters.append(Event.status == status.upper())
        if severity:
            filters.append(Event.severity == severity.upper())
        if event_type:
            filters.append(Event.event_type == event_type.upper())
        if source_type:
            filters.append(Event.source_type == source_type.upper())
        if camera_id:
            filters.append(Event.camera_id == camera_id)
        if analysis_id:
            filters.append(Event.analysis_id == analysis_id)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total = (await session.execute(count_query)).scalar() or 0
        query = query.order_by(desc(Event.timestamp), desc(Event.created_at)).offset((page - 1) * page_size).limit(page_size)
        items = (await session.execute(query)).scalars().all()

        return list(items), total

    async def list_alerts(
        self,
        session: AsyncSession,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Alert], int]:
        """List alerts with filtering and pagination."""
        query = select(Alert).options(selectinload(Alert.event))
        count_query = select(func.count(Alert.id))

        filters = []
        if status:
            filters.append(Alert.status == status.upper())
        if severity:
            filters.append(Alert.severity == severity.upper())

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        total = (await session.execute(count_query)).scalar() or 0
        query = query.order_by(desc(Alert.created_at)).offset((page - 1) * page_size).limit(page_size)
        items = (await session.execute(query)).scalars().all()

        return list(items), total

    async def delete_event(self, event_id: str, session: AsyncSession) -> None:
        """Delete an event and cascaded alerts."""
        result = await session.execute(select(Event).where(Event.id == event_id))
        event = result.scalar_one_or_none()
        if not event:
            raise EventNotFoundError(event_id)

        await session.delete(event)
        await session.commit()

    async def get_summary(self, session: AsyncSession) -> Dict[str, Any]:
        """Compute operational KPIs for events and alerts."""
        total_events = (await session.execute(select(func.count(Event.id)))).scalar() or 0
        unresolved_alerts = (
            await session.execute(select(func.count(Alert.id)).where(Alert.status != "RESOLVED"))
        ).scalar() or 0

        # Severity breakdown
        sev_rows = (await session.execute(select(Event.severity, func.count(Event.id)).group_by(Event.severity))).all()
        by_severity = {row[0]: row[1] for row in sev_rows}

        # Status breakdown
        stat_rows = (await session.execute(select(Event.status, func.count(Event.id)).group_by(Event.status))).all()
        by_status = {row[0]: row[1] for row in stat_rows}

        # Source breakdown
        src_rows = (await session.execute(select(Event.source_type, func.count(Event.id)).group_by(Event.source_type))).all()
        by_source = {row[0]: row[1] for row in src_rows}

        return {
            "total_events": total_events,
            "unresolved_alerts": unresolved_alerts,
            "by_severity": by_severity,
            "by_status": by_status,
            "by_source": by_source,
        }


# Global singleton instance
event_service = EventService()
