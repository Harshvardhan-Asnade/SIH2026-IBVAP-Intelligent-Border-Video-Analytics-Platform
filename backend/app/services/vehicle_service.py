"""Vehicle Identification and Lifecycle Service (Phase 15).

Maintains persistent vehicle identities across tracking lifecycles, handles
ANPR license plate association and deduplication, records multi-camera sighting histories,
and links vehicle identities to security events.
"""

import os
import uuid
import time
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple

from sqlalchemy import select, func, desc, and_, or_, delete, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import AsyncSessionLocal
from app.models.vehicle import Vehicle, VehicleSighting
from app.models.anpr import ANPRRecord
from app.models.event import Event
from app.schemas.vehicle import (
    VehicleResponse,
    VehicleDetailResponse,
    VehicleSightingResponse,
    VehicleListResponse,
    VehicleStatsResponse,
)

logger = logging.getLogger(__name__)


class VehicleService:
    """Core service for vehicle tracking lifecycle, ANPR binding, and history."""

    def __init__(self):
        # In-memory track-to-vehicle session binding:
        # cache_key -> vehicle_id
        # where cache_key = f"{source_type}:{camera_or_analysis_id}:{track_id}"
        self._track_to_vehicle: Dict[str, str] = {}
        self._track_last_seen: Dict[str, float] = {}

    def _get_cache_key(self, source_type: str, source_id: Optional[str], track_id: Optional[int]) -> str:
        return f"{source_type}:{source_id or 'none'}:{track_id or 'none'}"

    def _prune_expired_sessions(self, ttl_seconds: float = 300.0) -> None:
        """Prune active tracking sessions that have been silent for more than TTL."""
        now = time.monotonic()
        expired = [k for k, last_ts in self._track_last_seen.items() if (now - last_ts) > ttl_seconds]
        for k in expired:
            self._track_to_vehicle.pop(k, None)
            self._track_last_seen.pop(k, None)

    def get_cached_vehicle_id(
        self,
        source_type: str,
        source_id: Optional[str],
        track_id: Optional[int],
    ) -> Optional[str]:
        """Look up the active vehicle ID associated with an active track."""
        if track_id is None:
            return None
        key = self._get_cache_key(source_type, source_id, track_id)
        return self._track_to_vehicle.get(key)

    def record_vehicle_track_sync(
        self,
        track_id: int,
        vehicle_type: str = "car",
        bbox: Optional[List[int]] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: str = "LIVE",
        video_timestamp_sec: Optional[float] = None,
        crop_path: Optional[str] = None,
    ) -> None:
        """Non-blocking dispatch of vehicle track recording for synchronous worker threads."""
        import threading
        import asyncio

        def _worker():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(
                    self.record_vehicle_track(
                        track_id=track_id,
                        vehicle_type=vehicle_type,
                        bbox=bbox,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        source_type=source_type,
                        video_timestamp_sec=video_timestamp_sec,
                        crop_path=crop_path,
                    )
                )
            except Exception as ex:
                logger.debug("Error in record_vehicle_track_sync: %s", ex)
            finally:
                loop.close()

        threading.Thread(target=_worker, daemon=True).start()

    async def record_vehicle_track(
        self,
        track_id: int,
        vehicle_type: str = "car",
        bbox: Optional[List[int]] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: str = "LIVE",
        video_timestamp_sec: Optional[float] = None,
        crop_path: Optional[str] = None,
        vehicle_id: Optional[str] = None,
        session: Optional[AsyncSession] = None,
    ) -> Vehicle:
        """Record or update a vehicle track observation.
        
        Creates a provisional vehicle identity if no existing identity is bound to this track,
        or updates the existing vehicle and appends a sighting observation.
        """
        self._prune_expired_sessions()
        source_id = camera_id if source_type == "LIVE" else analysis_id
        cache_key = self._get_cache_key(source_type, source_id, track_id)
        self._track_last_seen[cache_key] = time.monotonic()

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            now_utc = datetime.now(timezone.utc)
            if vehicle_id:
                self._track_to_vehicle[cache_key] = vehicle_id
            else:
                vehicle_id = self._track_to_vehicle.get(cache_key)

            vehicle: Optional[Vehicle] = None

            if vehicle_id:
                res = await session.execute(select(Vehicle).where(Vehicle.id == vehicle_id))
                vehicle = res.scalars().first()

            if vehicle is None:
                # Create a new provisional vehicle identity
                new_id = f"veh-{uuid.uuid4().hex[:8]}"
                vehicle = Vehicle(
                    id=new_id,
                    plate_number=None,
                    plate_confidence=None,
                    vehicle_type=vehicle_type.lower(),
                    camera_id=camera_id,
                    analysis_id=analysis_id,
                    status="ACTIVE",
                    first_seen=now_utc,
                    last_seen=now_utc,
                    last_bbox=bbox,
                    last_track_id=track_id,
                    crop_path=crop_path,
                    total_sightings=1,
                )
                session.add(vehicle)
                await session.flush()
                self._track_to_vehicle[cache_key] = vehicle.id
            else:
                # Update existing vehicle tracking state
                vehicle.last_seen = now_utc
                vehicle.last_bbox = bbox or vehicle.last_bbox
                vehicle.last_track_id = track_id
                if camera_id:
                    vehicle.camera_id = camera_id
                if analysis_id:
                    vehicle.analysis_id = analysis_id
                if crop_path:
                    vehicle.crop_path = crop_path
                vehicle.total_sightings = (vehicle.total_sightings or 0) + 1
                session.add(vehicle)

            # Record Sighting
            sighting = VehicleSighting(
                id=f"vs-{uuid.uuid4().hex[:8]}",
                vehicle_id=vehicle.id,
                source_type=source_type,
                camera_id=camera_id,
                analysis_id=analysis_id,
                track_id=track_id,
                plate_number=vehicle.plate_number,
                plate_confidence=vehicle.plate_confidence,
                vehicle_type=vehicle_type.lower(),
                bbox=bbox,
                crop_path=crop_path,
                timestamp=now_utc,
                video_timestamp_sec=video_timestamp_sec,
            )
            session.add(sighting)

            await session.commit()
            await session.refresh(vehicle)
            return vehicle
        except Exception as e:
            await session.rollback()
            logger.error("Error recording vehicle track: %s", e, exc_info=True)
            raise
        finally:
            if should_close:
                await session.close()

    async def associate_anpr_plate(
        self,
        plate_text: str,
        confidence: float,
        track_id: Optional[int] = None,
        vehicle_type: str = "car",
        bbox: Optional[List[int]] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: str = "LIVE",
        video_timestamp_sec: Optional[float] = None,
        crop_path: Optional[str] = None,
        anpr_record_id: Optional[str] = None,
        session: Optional[AsyncSession] = None,
    ) -> Vehicle:
        """Associate a confirmed ANPR license plate with a vehicle identity.
        
        - If an existing vehicle with this plate already exists in DB, binds active track to it.
        - Merges or updates provisional records if the vehicle was previously tracked.
        - Keeps the best/highest-quality plate confidence and crop.
        - Prevents unnecessary duplicate vehicle records.
        """
        norm_plate = plate_text.strip().upper()
        source_id = camera_id if source_type == "LIVE" else analysis_id
        cache_key = self._get_cache_key(source_type, source_id, track_id)
        self._track_last_seen[cache_key] = time.monotonic()

        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            now_utc = datetime.now(timezone.utc)

            # 1. Search for existing vehicle with this exact license plate
            query_plate = select(Vehicle).where(Vehicle.plate_number == norm_plate)
            res_plate = await session.execute(query_plate)
            existing_vehicle = res_plate.scalars().first()

            # 2. Check if current track was already linked to a provisional vehicle
            provisional_vehicle_id = self._track_to_vehicle.get(cache_key)

            target_vehicle: Vehicle

            if existing_vehicle:
                target_vehicle = existing_vehicle
                # If provisional vehicle was created for this track and is different, reassign its sightings/events
                if provisional_vehicle_id and provisional_vehicle_id != target_vehicle.id:
                    prov_res = await session.execute(select(Vehicle).where(Vehicle.id == provisional_vehicle_id))
                    prov_v = prov_res.scalars().first()
                    if prov_v and prov_v.plate_number is None:
                        # Migrate sightings to target vehicle and delete empty provisional vehicle
                        await session.execute(
                            update(VehicleSighting)
                            .where(VehicleSighting.vehicle_id == prov_v.id)
                            .values(vehicle_id=target_vehicle.id)
                        )
                        await session.execute(
                            update(Event)
                            .where(Event.vehicle_id == prov_v.id)
                            .values(vehicle_id=target_vehicle.id)
                        )
                        await session.delete(prov_v)

                # Update target vehicle with new sighting info
                target_vehicle.last_seen = now_utc
                target_vehicle.last_track_id = track_id
                target_vehicle.last_bbox = bbox or target_vehicle.last_bbox
                if camera_id:
                    target_vehicle.camera_id = camera_id
                if analysis_id:
                    target_vehicle.analysis_id = analysis_id
                target_vehicle.total_sightings = (target_vehicle.total_sightings or 0) + 1

                # Keep higher plate confidence and better crop
                if target_vehicle.plate_confidence is None or confidence > target_vehicle.plate_confidence:
                    target_vehicle.plate_confidence = round(confidence, 3)
                    if crop_path:
                        target_vehicle.crop_path = crop_path
                session.add(target_vehicle)

            elif provisional_vehicle_id:
                # Promote the provisional vehicle to a recognized plated vehicle
                prov_res = await session.execute(select(Vehicle).where(Vehicle.id == provisional_vehicle_id))
                target_vehicle = prov_res.scalars().first()
                if target_vehicle:
                    target_vehicle.plate_number = norm_plate
                    target_vehicle.plate_confidence = round(confidence, 3)
                    target_vehicle.last_seen = now_utc
                    target_vehicle.last_track_id = track_id
                    target_vehicle.last_bbox = bbox or target_vehicle.last_bbox
                    if crop_path:
                        target_vehicle.crop_path = crop_path
                    if camera_id:
                        target_vehicle.camera_id = camera_id
                    if analysis_id:
                        target_vehicle.analysis_id = analysis_id
                    target_vehicle.total_sightings = (target_vehicle.total_sightings or 0) + 1
                    session.add(target_vehicle)
                else:
                    # Fallback create new vehicle
                    target_vehicle = Vehicle(
                        id=f"veh-{uuid.uuid4().hex[:8]}",
                        plate_number=norm_plate,
                        plate_confidence=round(confidence, 3),
                        vehicle_type=vehicle_type.lower(),
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        status="ACTIVE",
                        first_seen=now_utc,
                        last_seen=now_utc,
                        last_bbox=bbox,
                        last_track_id=track_id,
                        crop_path=crop_path,
                        total_sightings=1,
                    )
                    session.add(target_vehicle)
            else:
                # Create brand new vehicle identity
                target_vehicle = Vehicle(
                    id=f"veh-{uuid.uuid4().hex[:8]}",
                    plate_number=norm_plate,
                    plate_confidence=round(confidence, 3),
                    vehicle_type=vehicle_type.lower(),
                    camera_id=camera_id,
                    analysis_id=analysis_id,
                    status="ACTIVE",
                    first_seen=now_utc,
                    last_seen=now_utc,
                    last_bbox=bbox,
                    last_track_id=track_id,
                    crop_path=crop_path,
                    total_sightings=1,
                )
                session.add(target_vehicle)

            await session.flush()
            self._track_to_vehicle[cache_key] = target_vehicle.id

            # 3. Record confirmed Sighting
            sighting = VehicleSighting(
                id=f"vs-{uuid.uuid4().hex[:8]}",
                vehicle_id=target_vehicle.id,
                source_type=source_type,
                camera_id=camera_id,
                analysis_id=analysis_id,
                track_id=track_id,
                plate_number=norm_plate,
                plate_confidence=round(confidence, 3),
                vehicle_type=vehicle_type.lower(),
                bbox=bbox,
                crop_path=crop_path,
                timestamp=now_utc,
                video_timestamp_sec=video_timestamp_sec,
            )
            session.add(sighting)

            # 4. Link ANPRRecord if provided
            if anpr_record_id:
                await session.execute(
                    update(ANPRRecord)
                    .where(ANPRRecord.id == anpr_record_id)
                    .values(vehicle_id=target_vehicle.id)
                )

            # 5. Link any existing events for this track and camera to this vehicle
            if track_id is not None:
                event_filters = [Event.track_id == track_id]
                if camera_id:
                    event_filters.append(Event.camera_id == camera_id)
                if analysis_id:
                    event_filters.append(Event.analysis_id == analysis_id)

                await session.execute(
                    update(Event)
                    .where(and_(*event_filters, Event.vehicle_id.is_(None)))
                    .values(vehicle_id=target_vehicle.id)
                )

            # Trigger operational security alert if vehicle is FLAGGED or SUSPICIOUS
            if target_vehicle.status in ("FLAGGED", "SUSPICIOUS", "BLACKLISTED"):
                try:
                    from app.services.event_service import event_service
                    await event_service.record_flagged_vehicle_event(
                        vehicle_id=target_vehicle.id,
                        plate_number=norm_plate,
                        vehicle_type=target_vehicle.vehicle_type or vehicle_type,
                        status=target_vehicle.status,
                        confidence=confidence,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        source_type=source_type,
                        crop_path=crop_path,
                        session=session,
                    )
                except Exception as alert_err:
                    logger.debug("Failed to record flagged vehicle event: %s", alert_err)

            await session.commit()
            await session.refresh(target_vehicle)
            return target_vehicle
        except Exception as e:
            await session.rollback()
            logger.error("Error associating ANPR plate with vehicle: %s", e, exc_info=True)
            raise
        finally:
            if should_close:
                await session.close()

    async def list_vehicles(
        self,
        session: AsyncSession,
        plate_number: Optional[str] = None,
        vehicle_type: Optional[str] = None,
        camera_id: Optional[str] = None,
        status: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> VehicleListResponse:
        """Query and paginate vehicle identities with filters."""
        stmt = select(Vehicle)
        count_stmt = select(func.count(Vehicle.id))

        filters = []
        if plate_number:
            norm_q = f"%{plate_number.strip().upper()}%"
            filters.append(Vehicle.plate_number.ilike(norm_q))
        if vehicle_type and vehicle_type.upper() != "ALL":
            filters.append(Vehicle.vehicle_type == vehicle_type.lower())
        if camera_id:
            filters.append(Vehicle.camera_id == camera_id)
        if status and status.upper() != "ALL":
            filters.append(Vehicle.status == status.upper())
        if start_time:
            filters.append(Vehicle.last_seen >= start_time)
        if end_time:
            filters.append(Vehicle.first_seen <= end_time)

        if filters:
            stmt = stmt.where(and_(*filters))
            count_stmt = count_stmt.where(and_(*filters))

        total = (await session.execute(count_stmt)).scalar_one()

        offset = max(0, (page - 1) * page_size)
        stmt = stmt.order_by(desc(Vehicle.last_seen)).offset(offset).limit(page_size)

        result = await session.execute(stmt)
        vehicles = result.scalars().all()

        return VehicleListResponse(
            items=[VehicleResponse.model_validate(v) for v in vehicles],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_vehicle(self, session: AsyncSession, vehicle_id: str) -> Optional[Vehicle]:
        """Fetch a vehicle by ID."""
        stmt = select(Vehicle).where(Vehicle.id == vehicle_id)
        res = await session.execute(stmt)
        return res.scalars().first()

    async def get_vehicle_detail(self, session: AsyncSession, vehicle_id: str) -> Optional[VehicleDetailResponse]:
        """Fetch comprehensive vehicle details including sightings, events, and ANPR records."""
        stmt = (
            select(Vehicle)
            .where(Vehicle.id == vehicle_id)
            .options(
                selectinload(Vehicle.sightings),
                selectinload(Vehicle.anpr_records),
                selectinload(Vehicle.events),
            )
        )
        res = await session.execute(stmt)
        vehicle = res.scalars().first()
        if not vehicle:
            return None

        # Sort sightings by timestamp descending
        sorted_sightings = sorted(vehicle.sightings, key=lambda s: s.timestamp, reverse=True)
        sightings_resp = [VehicleSightingResponse.model_validate(s) for s in sorted_sightings[:50]]

        # Recent events
        events_resp = []
        for ev in sorted(vehicle.events, key=lambda e: e.timestamp, reverse=True)[:20]:
            events_resp.append({
                "id": ev.id,
                "event_type": ev.event_type,
                "severity": ev.severity,
                "status": ev.status,
                "description": ev.description,
                "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
                "camera_id": ev.camera_id,
                "zone_name": ev.zone_name,
            })

        # Recent ANPR records
        anpr_resp = []
        for a in sorted(vehicle.anpr_records, key=lambda r: r.timestamp, reverse=True)[:10]:
            anpr_resp.append({
                "id": a.id,
                "plate_text": a.plate_text,
                "confidence": a.confidence,
                "timestamp": a.timestamp.isoformat() if a.timestamp else None,
                "camera_id": a.camera_id,
                "crop_path": a.crop_path,
            })

        return VehicleDetailResponse(
            id=vehicle.id,
            plate_number=vehicle.plate_number,
            plate_confidence=vehicle.plate_confidence,
            vehicle_type=vehicle.vehicle_type,
            camera_id=vehicle.camera_id,
            analysis_id=vehicle.analysis_id,
            status=vehicle.status,
            first_seen=vehicle.first_seen,
            last_seen=vehicle.last_seen,
            last_bbox=vehicle.last_bbox,
            last_track_id=vehicle.last_track_id,
            crop_path=vehicle.crop_path,
            total_sightings=vehicle.total_sightings,
            notes=vehicle.notes,
            created_at=vehicle.created_at,
            updated_at=vehicle.updated_at,
            sightings=sightings_resp,
            recent_events=events_resp,
            recent_anpr=anpr_resp,
        )

    async def get_vehicle_history(
        self,
        session: AsyncSession,
        vehicle_id: str,
        limit: int = 100,
    ) -> List[VehicleSightingResponse]:
        """Fetch chronological sightings timeline for a vehicle."""
        stmt = (
            select(VehicleSighting)
            .where(VehicleSighting.vehicle_id == vehicle_id)
            .order_by(desc(VehicleSighting.timestamp))
            .limit(limit)
        )
        res = await session.execute(stmt)
        sightings = res.scalars().all()
        return [VehicleSightingResponse.model_validate(s) for s in sightings]

    async def get_vehicle_events(
        self,
        session: AsyncSession,
        vehicle_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Fetch all security events associated with this vehicle."""
        # Query by foreign key vehicle_id directly
        stmt = (
            select(Event)
            .where(Event.vehicle_id == vehicle_id)
            .order_by(desc(Event.timestamp))
            .limit(limit)
        )
        res = await session.execute(stmt)
        events = res.scalars().all()

        output = []
        for ev in events:
            output.append({
                "id": ev.id,
                "event_type": ev.event_type,
                "source_type": ev.source_type,
                "severity": ev.severity,
                "status": ev.status,
                "description": ev.description,
                "camera_id": ev.camera_id,
                "zone_name": ev.zone_name,
                "track_id": ev.track_id,
                "object_type": ev.object_type,
                "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
            })
        return output

    async def search_vehicles(
        self,
        session: AsyncSession,
        query: str,
        limit: int = 10,
    ) -> List[VehicleResponse]:
        """Search vehicles by plate number substring or vehicle type."""
        norm_q = f"%{query.strip().upper()}%"
        stmt = (
            select(Vehicle)
            .where(
                or_(
                    Vehicle.plate_number.ilike(norm_q),
                    Vehicle.vehicle_type.ilike(f"%{query.strip().lower()}%"),
                )
            )
            .order_by(desc(Vehicle.last_seen))
            .limit(limit)
        )
        res = await session.execute(stmt)
        vehicles = res.scalars().all()
        return [VehicleResponse.model_validate(v) for v in vehicles]

    async def update_vehicle_status(
        self,
        session: AsyncSession,
        vehicle_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        vehicle_type: Optional[str] = None,
    ) -> Optional[Vehicle]:
        """Update operational status, notes, or vehicle type."""
        vehicle = await self.get_vehicle(session, vehicle_id)
        if not vehicle:
            return None

        if status:
            vehicle.status = status.upper()
        if notes is not None:
            vehicle.notes = notes
        if vehicle_type:
            vehicle.vehicle_type = vehicle_type.lower()

        vehicle.updated_at = datetime.now(timezone.utc)
        session.add(vehicle)
        await session.commit()
        await session.refresh(vehicle)
        return vehicle

    async def delete_vehicle(self, session: AsyncSession, vehicle_id: str) -> bool:
        """Delete a vehicle and its sightings."""
        vehicle = await self.get_vehicle(session, vehicle_id)
        if not vehicle:
            return False

        await session.delete(vehicle)
        await session.commit()
        return True

    async def get_stats(self, session: AsyncSession) -> VehicleStatsResponse:
        """Calculate vehicle metrics for dashboard and overview."""
        total_stmt = select(func.count(Vehicle.id))
        total_vehicles = (await session.execute(total_stmt)).scalar_one()

        active_stmt = select(func.count(Vehicle.id)).where(Vehicle.status == "ACTIVE")
        active_vehicles = (await session.execute(active_stmt)).scalar_one()

        plated_stmt = select(func.count(Vehicle.id)).where(Vehicle.plate_number.is_not(None))
        identified_with_plate = (await session.execute(plated_stmt)).scalar_one()

        sightings_stmt = select(func.count(VehicleSighting.id))
        total_sightings = (await session.execute(sightings_stmt)).scalar_one()

        # By type breakdown
        type_stmt = select(Vehicle.vehicle_type, func.count(Vehicle.id)).group_by(Vehicle.vehicle_type)
        type_res = await session.execute(type_stmt)
        by_type = {row[0]: row[1] for row in type_res.all()}

        return VehicleStatsResponse(
            total_vehicles=total_vehicles,
            active_vehicles=active_vehicles,
            identified_with_plate=identified_with_plate,
            total_sightings=total_sightings,
            by_type=by_type,
        )


# Global singleton
vehicle_service = VehicleService()
