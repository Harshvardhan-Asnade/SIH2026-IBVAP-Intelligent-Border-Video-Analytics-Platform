"""ANPR Service (Phase 9 - Automatic Number Plate Recognition).

Manages plate detection, OCR recognition, in-memory track deduplication,
crop persistence, database queries, and WebSocket notification.
"""

import os
import uuid
import time
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple
import cv2
import numpy as np
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.anpr import ANPRRecord
from app.ai.anpr.detector import PlateDetector
from app.ai.anpr.recognizer import PlateRecognizer, PlateRecognitionResult
from app.schemas.anpr import ANPRRecordResponse, ANPRListResponse, ANPRStatsResponse

logger = logging.getLogger(__name__)


class TrackPlateState:
    """Maintains multi-frame observation history and consensus for a single vehicle track."""

    def __init__(self):
        self.observations: Dict[str, List[float]] = {}  # plate_text -> [conf1, conf2, ...]
        self.raw_texts: Dict[str, str] = {}            # plate_text -> raw_text
        self.best_crops: Dict[str, np.ndarray] = {}
        self.best_bboxes: Dict[str, List[int]] = {}
        self.best_confs: Dict[str, float] = {}
        self.confirmed_plate: Optional[str] = None
        self.record_id: Optional[str] = None
        self.last_seen: float = time.monotonic()
        self.consecutive_misses: int = 0


class ANPRService:
    """Core service for License Plate Recognition pipeline and persistence."""

    def __init__(self):
        self.detector = PlateDetector()
        self.recognizer = PlateRecognizer()
        # Track observation aggregator: cache_key -> TrackPlateState
        self._track_states: Dict[str, TrackPlateState] = {}
        self._ensure_storage_dir()

    def _ensure_storage_dir(self) -> None:
        """Ensure the directory for storing plate crop images exists."""
        os.makedirs(settings.anpr_crop_dir, exist_ok=True)

    def _prune_expired_states(self) -> None:
        """Prune old track states beyond aggregation window."""
        now = time.monotonic()
        window = getattr(settings, "anpr_aggregation_window_seconds", 15.0)
        expired = [k for k, state in self._track_states.items() if (now - state.last_seen) > (window * 2.0)]
        for k in expired:
            del self._track_states[k]

    def process_vehicle(
        self,
        frame: np.ndarray,
        vehicle_bbox: List[int],  # [vx1, vy1, vx2, vy2]
        vehicle_type: str = "car",
        vehicle_track_id: Optional[int] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: str = "LIVE",
        video_timestamp_sec: Optional[float] = None,
    ) -> Optional[PlateRecognitionResult]:
        """Detect and recognize license plate from a vehicle within a video frame.

        Uses multi-frame temporal consensus and quality gating to ensure only high-confidence,
        consistently observed license plates become confirmed operational records.
        """
        if frame is None or frame.size == 0 or not vehicle_bbox:
            return None

        self._prune_expired_states()

        track_key = f"{source_type}:{camera_id or analysis_id or 'none'}:{vehicle_track_id or 'none'}"
        if track_key not in self._track_states:
            self._track_states[track_key] = TrackPlateState()

        state = self._track_states[track_key]
        state.last_seen = time.monotonic()

        # If already confirmed and we have a persistent record, return the confirmed plate
        if state.confirmed_plate and vehicle_track_id is not None:
            best_crop = state.best_crops.get(state.confirmed_plate)
            return PlateRecognitionResult(
                plate_text=state.confirmed_plate,
                raw_text=state.raw_texts.get(state.confirmed_plate, state.confirmed_plate),
                confidence=state.best_confs.get(state.confirmed_plate, 0.90),
                is_valid=True,
                crop=best_crop,
            )

        # Backoff: if 4+ consecutive contour localization misses on this vehicle, skip checking every frame
        if state.consecutive_misses >= 4 and (state.consecutive_misses % 3 != 0):
            state.consecutive_misses += 1
            return None

        # 1. Localize candidate plate contours
        candidates = self.detector.detect_plates_in_vehicle(frame, vehicle_bbox)
        if not candidates:
            state.consecutive_misses += 1
            return None

        state.consecutive_misses = 0

        # 2. Run OCR on candidate crops
        best_match: Optional[PlateRecognitionResult] = None
        best_cand = None

        min_conf = getattr(settings, "anpr_min_confidence", 0.50)

        for cand in candidates:
            result = self.recognizer.recognize(cand.crop)
            if result and result.confidence >= min_conf and result.is_valid:
                if best_match is None or result.confidence > best_match.confidence:
                    best_match = result
                    best_cand = cand

        if not best_match:
            return None

        plate_text = best_match.plate_text

        # 3. Accumulate observation in TrackPlateState
        if plate_text not in state.observations:
            state.observations[plate_text] = []
        state.observations[plate_text].append(best_match.confidence)
        state.raw_texts[plate_text] = best_match.raw_text
        if plate_text not in state.best_confs or best_match.confidence > state.best_confs[plate_text]:
            state.best_confs[plate_text] = best_match.confidence
            state.best_crops[plate_text] = best_cand.crop if best_cand else None
            state.best_bboxes[plate_text] = best_cand.bbox if best_cand else vehicle_bbox

        obs_count = len(state.observations[plate_text])
        mean_conf = round(sum(state.observations[plate_text]) / obs_count, 3)

        # 4. Consensus rule:
        # A plate is confirmed if:
        # - Seen across 2+ frames (temporal agreement)
        # - OR single frame high confidence (>= 0.70)
        # - OR live feed single frame (>= 0.60)
        should_confirm = (
            obs_count >= 2
            or best_match.confidence >= 0.70
            or (source_type == "LIVE" and best_match.confidence >= 0.60)
            or vehicle_track_id is None
        )

        if not should_confirm:
            # Candidate recorded in state, awaiting multi-frame confirmation
            return None

        # Confirmed! Mark state to prevent redundant duplicate records for this vehicle
        state.confirmed_plate = plate_text
        record_id = f"anpr-{uuid.uuid4().hex[:8]}"
        state.record_id = record_id

        crop_filename = f"{record_id}.jpg"
        crop_full_path = os.path.join(settings.anpr_crop_dir, crop_filename)
        saved_crop = state.best_crops.get(plate_text)
        if saved_crop is not None and saved_crop.size > 0:
            try:
                cv2.imwrite(crop_full_path, saved_crop)
            except Exception as e:
                logger.error("Failed to save plate crop image: %s", e)
                crop_filename = None
        else:
            crop_filename = None

        plate_bbox = state.best_bboxes.get(plate_text, vehicle_bbox)

        # Dispatch background task to persist to DB
        self._dispatch_persistence(
            record_id=record_id,
            source_type=source_type,
            camera_id=camera_id,
            analysis_id=analysis_id,
            vehicle_track_id=vehicle_track_id,
            vehicle_type=vehicle_type,
            plate_text=plate_text,
            raw_text=state.raw_texts.get(plate_text, best_match.raw_text),
            confidence=mean_conf,
            bbox=plate_bbox,
            crop_path=crop_filename,
            video_timestamp_sec=video_timestamp_sec,
        )

        return PlateRecognitionResult(
            plate_text=plate_text,
            raw_text=state.raw_texts.get(plate_text, best_match.raw_text),
            confidence=mean_conf,
            is_valid=True,
            crop=saved_crop,
        )

    def _dispatch_persistence(
        self,
        record_id: str,
        source_type: str,
        camera_id: Optional[str],
        analysis_id: Optional[str],
        vehicle_track_id: Optional[int],
        vehicle_type: str,
        plate_text: str,
        raw_text: str,
        confidence: float,
        bbox: List[int],
        crop_path: Optional[str],
        video_timestamp_sec: Optional[float],
    ) -> None:
        """Non-blocking persistence of ANPR record to PostgreSQL / SQLite."""
        import asyncio
        import threading

        def _worker():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(
                    self.create_record(
                        record_id=record_id,
                        source_type=source_type,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        vehicle_track_id=vehicle_track_id,
                        vehicle_type=vehicle_type,
                        plate_text=plate_text,
                        raw_text=raw_text,
                        confidence=confidence,
                        bbox=bbox,
                        crop_path=crop_path,
                        video_timestamp_sec=video_timestamp_sec,
                    )
                )
            except Exception as ex:
                logger.error("Error persisting ANPR record %s: %s", record_id, ex, exc_info=True)
            finally:
                loop.close()

        threading.Thread(target=_worker, daemon=True).start()

    async def create_record(
        self,
        record_id: str,
        source_type: str,
        camera_id: Optional[str],
        analysis_id: Optional[str],
        vehicle_track_id: Optional[int],
        vehicle_type: str,
        plate_text: str,
        raw_text: str,
        confidence: float,
        bbox: List[int],
        crop_path: Optional[str],
        video_timestamp_sec: Optional[float],
        session: Optional[AsyncSession] = None,
    ) -> ANPRRecord:
        """Insert ANPR record into the database and associate with Vehicle identity."""
        should_close = False
        if session is None:
            session = AsyncSessionLocal()
            should_close = True

        try:
            # 1. Associate with vehicle identity
            vehicle_id: Optional[str] = None
            try:
                from app.services.vehicle_service import vehicle_service
                vehicle = await vehicle_service.associate_anpr_plate(
                    plate_text=plate_text,
                    confidence=confidence,
                    track_id=vehicle_track_id,
                    vehicle_type=vehicle_type,
                    bbox=bbox,
                    camera_id=camera_id,
                    analysis_id=analysis_id,
                    source_type=source_type,
                    video_timestamp_sec=video_timestamp_sec,
                    crop_path=crop_path,
                    anpr_record_id=record_id,
                    session=session,
                )
                vehicle_id = vehicle.id
            except Exception as veh_err:
                logger.debug("Non-fatal vehicle association error: %s", veh_err)

            record = ANPRRecord(
                id=record_id,
                source_type=source_type,
                camera_id=camera_id,
                analysis_id=analysis_id,
                vehicle_id=vehicle_id,
                vehicle_track_id=vehicle_track_id,
                vehicle_type=vehicle_type,
                plate_text=plate_text,
                raw_text=raw_text,
                confidence=confidence,
                bbox=bbox,
                crop_path=crop_path,
                timestamp=datetime.now(timezone.utc),
                video_timestamp_sec=video_timestamp_sec,
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)

            # Broadcast real-time WebSocket notification
            try:
                from app.api.v1.websocket_manager import ws_manager
                await ws_manager.broadcast({
                    "type": "anpr_record",
                    "record": {
                        "id": record.id,
                        "plate_text": record.plate_text,
                        "confidence": record.confidence,
                        "vehicle_type": record.vehicle_type,
                        "camera_id": record.camera_id,
                        "source_type": record.source_type,
                        "created_at": record.created_at.isoformat(),
                    }
                })
            except Exception as ws_err:
                logger.debug("Failed to broadcast ANPR record on WebSocket: %s", ws_err)

            return record
        finally:
            if should_close:
                await session.close()

    async def list_records(
        self,
        session: AsyncSession,
        plate_text: Optional[str] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: Optional[str] = None,
        min_confidence: Optional[float] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ANPRListResponse:
        """Query and paginate ANPR records with comprehensive filtering."""
        query = select(ANPRRecord)

        if plate_text:
            query = query.where(ANPRRecord.plate_text.ilike(f"%{plate_text.strip()}%"))
        if camera_id:
            query = query.where(ANPRRecord.camera_id == camera_id)
        if analysis_id:
            query = query.where(ANPRRecord.analysis_id == analysis_id)
        if source_type:
            query = query.where(ANPRRecord.source_type == source_type)
        if min_confidence is not None:
            query = query.where(ANPRRecord.confidence >= min_confidence)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_res = await session.execute(count_query)
        total = total_res.scalar() or 0

        # Paginate
        query = query.order_by(desc(ANPRRecord.timestamp))
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await session.execute(query)
        records = result.scalars().all()

        items = [
            ANPRRecordResponse(
                id=r.id,
                source_type=r.source_type,
                camera_id=r.camera_id,
                analysis_id=r.analysis_id,
                vehicle_track_id=r.vehicle_track_id,
                vehicle_type=r.vehicle_type,
                plate_text=r.plate_text,
                raw_text=r.raw_text,
                confidence=r.confidence,
                bbox=r.bbox,
                crop_path=r.crop_path,
                crop_url=f"/static/anpr/{r.crop_path}" if r.crop_path else None,
                timestamp=r.timestamp,
                video_timestamp_sec=r.video_timestamp_sec,
                created_at=r.created_at,
            )
            for r in records
        ]

        pages = (total + page_size - 1) // page_size if total > 0 else 1

        return ANPRListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def get_record(self, session: AsyncSession, record_id: str) -> Optional[ANPRRecordResponse]:
        """Fetch a single ANPR record by ID."""
        query = select(ANPRRecord).where(ANPRRecord.id == record_id)
        res = await session.execute(query)
        r = res.scalar_one_or_none()
        if not r:
            return None

        return ANPRRecordResponse(
            id=r.id,
            source_type=r.source_type,
            camera_id=r.camera_id,
            analysis_id=r.analysis_id,
            vehicle_track_id=r.vehicle_track_id,
            vehicle_type=r.vehicle_type,
            plate_text=r.plate_text,
            raw_text=r.raw_text,
            confidence=r.confidence,
            bbox=r.bbox,
            crop_path=r.crop_path,
            crop_url=f"/static/anpr/{r.crop_path}" if r.crop_path else None,
            timestamp=r.timestamp,
            video_timestamp_sec=r.video_timestamp_sec,
            created_at=r.created_at,
        )

    async def delete_record(self, session: AsyncSession, record_id: str) -> bool:
        """Delete an ANPR record and its crop file."""
        query = select(ANPRRecord).where(ANPRRecord.id == record_id)
        res = await session.execute(query)
        r = res.scalar_one_or_none()
        if not r:
            return False

        if r.crop_path:
            full_crop_path = os.path.join(settings.anpr_crop_dir, r.crop_path)
            if os.path.exists(full_crop_path):
                try:
                    os.remove(full_crop_path)
                except Exception as e:
                    logger.warning("Could not delete crop file %s: %s", full_crop_path, e)

        await session.delete(r)
        await session.commit()
        return True

    async def get_stats(self, session: AsyncSession) -> ANPRStatsResponse:
        """Aggregate statistics for ANPR operational monitoring."""
        # Total
        total_res = await session.execute(select(func.count(ANPRRecord.id)))
        total = total_res.scalar() or 0

        # High confidence (>= 0.70)
        high_res = await session.execute(select(func.count(ANPRRecord.id)).where(ANPRRecord.confidence >= 0.70))
        high_conf = high_res.scalar() or 0

        # Medium / low confidence (< 0.70)
        med_low = total - high_conf

        # Unique plates
        uniq_res = await session.execute(select(func.count(func.distinct(ANPRRecord.plate_text))))
        unique_plates = uniq_res.scalar() or 0

        # Latest record
        latest_res = await session.execute(
            select(ANPRRecord).order_by(desc(ANPRRecord.created_at)).limit(1)
        )
        latest_r = latest_res.scalar_one_or_none()
        latest_resp = None
        if latest_r:
            latest_resp = ANPRRecordResponse(
                id=latest_r.id,
                source_type=latest_r.source_type,
                camera_id=latest_r.camera_id,
                analysis_id=latest_r.analysis_id,
                vehicle_track_id=latest_r.vehicle_track_id,
                vehicle_type=latest_r.vehicle_type,
                plate_text=latest_r.plate_text,
                raw_text=latest_r.raw_text,
                confidence=latest_r.confidence,
                bbox=latest_r.bbox,
                crop_path=latest_r.crop_path,
                crop_url=f"/static/anpr/{latest_r.crop_path}" if latest_r.crop_path else None,
                timestamp=latest_r.timestamp,
                video_timestamp_sec=latest_r.video_timestamp_sec,
                created_at=latest_r.created_at,
            )

        return ANPRStatsResponse(
            total_records=total,
            high_confidence_records=high_conf,
            medium_low_confidence_records=med_low,
            unique_plates=unique_plates,
            latest_record=latest_resp,
        )


anpr_service = ANPRService()
