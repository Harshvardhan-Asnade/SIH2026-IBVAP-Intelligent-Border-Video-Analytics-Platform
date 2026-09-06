"""Face Recognition and Identity Gallery Service (Phase 10).

Manages identity enrollment, facial feature extraction, gallery comparison,
track association, crop persistence, and WebSocket broadcasting.
"""

import os
import uuid
import time
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple
import cv2
import numpy as np
from sqlalchemy import select, func, desc, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.identity import PersonIdentity, FaceRecognitionRecord
from app.ai.face.detector import FaceDetector, DetectedFace
from app.ai.face.embedder import FaceEmbedder
from app.schemas.identity import (
    PersonIdentityResponse,
    PersonIdentityListResponse,
    FaceRecognitionRecordResponse,
    FaceRecognitionListResponse,
    FaceRecognitionStatsResponse,
)

logger = logging.getLogger(__name__)


class FaceRecognitionService:
    """Core service for Face Recognition gallery management and video surveillance matching."""

    def __init__(self):
        self.detector = FaceDetector()
        self.embedder = FaceEmbedder()
        self._gallery_cache: List[Dict[str, Any]] = []
        self._cache_last_loaded: float = 0.0
        # In-memory track deduplication cache: key -> (identity_name, confidence, timestamp)
        self._track_cache: Dict[str, Tuple[str, float, float]] = {}
        self._ensure_storage_dirs()

    def _ensure_storage_dirs(self) -> None:
        """Ensure storage folders exist for enrolled identities and observed face crops."""
        os.makedirs(os.path.join(settings.faces_dir, "gallery"), exist_ok=True)
        os.makedirs(os.path.join(settings.faces_dir, "detections"), exist_ok=True)

    async def _refresh_gallery_cache_if_needed(self, session: AsyncSession) -> None:
        """Refresh in-memory list of active face identities for fast inference matching."""
        now = time.monotonic()
        if self._gallery_cache and (now - self._cache_last_loaded) < 30.0:
            return

        query = select(PersonIdentity).where(PersonIdentity.active == True)
        result = await session.execute(query)
        identities = result.scalars().all()

        self._gallery_cache = [
            {
                "id": i.id,
                "name": i.display_name,
                "category": i.category,
                "embedding": np.array(i.embedding, dtype=np.float32),
            }
            for i in identities
            if i.embedding
        ]
        self._cache_last_loaded = now

    async def enroll_identity(
        self,
        session: AsyncSession,
        display_name: str,
        category: str,
        image_bytes: bytes,
        external_reference: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Tuple[bool, str, Optional[PersonIdentityResponse]]:
        """Validate and enroll an approved face portrait image into the Identity Gallery."""
        valid, msg, face_crop = self.detector.validate_enrollment_image(image_bytes)
        if not valid or face_crop is None:
            return False, msg, None

        # Extract 128-dimensional embedding
        embedding = self.embedder.extract_embedding(face_crop)
        if not any(embedding):
            return False, "Failed to compute facial feature embedding from image.", None

        identity_id = f"id-{uuid.uuid4().hex[:8]}"
        filename = f"{identity_id}.jpg"
        full_path = os.path.join(settings.faces_dir, "gallery", filename)

        try:
            cv2.imwrite(full_path, face_crop)
        except Exception as e:
            return False, f"Failed to save gallery face image: {e}", None

        identity = PersonIdentity(
            id=identity_id,
            display_name=display_name.strip(),
            category=category,
            external_reference=external_reference.strip() if external_reference else None,
            face_image_path=filename,
            embedding=embedding,
            active=True,
            notes=notes,
        )
        session.add(identity)
        await session.commit()
        await session.refresh(identity)

        # Immediately update in-memory gallery cache for live matching
        self._gallery_cache.append({
            "id": identity.id,
            "name": identity.display_name,
            "category": identity.category,
            "embedding": np.array(embedding, dtype=np.float32),
        })
        self._cache_last_loaded = time.monotonic()

        resp = PersonIdentityResponse(
            id=identity.id,
            display_name=identity.display_name,
            category=identity.category,
            external_reference=identity.external_reference,
            face_image_path=identity.face_image_path,
            face_image_url=f"/static/faces/gallery/{identity.face_image_path}" if identity.face_image_path else None,
            active=identity.active,
            notes=identity.notes,
            created_at=identity.created_at,
            updated_at=identity.updated_at,
        )
        return True, "Enrolled successfully", resp

    def match_face(
        self,
        face_crop: np.ndarray,
    ) -> Tuple[Optional[str], str, str, float]:
        """Compare face crop against in-memory identity gallery using cosine similarity.

        Returns: (identity_id, identity_name, match_status, confidence)
        """
        if face_crop is None or face_crop.size == 0 or not self._gallery_cache:
            return None, "UNKNOWN", "UNKNOWN", 0.0

        face_emb = self.embedder.extract_embedding(face_crop)
        if not any(face_emb):
            return None, "UNKNOWN", "UNKNOWN", 0.0

        best_id: Optional[str] = None
        best_name = "UNKNOWN"
        best_sim = 0.0

        for item in self._gallery_cache:
            sim = self.embedder.compute_similarity(face_emb, item["embedding"])
            if sim > best_sim:
                best_sim = sim
                best_id = item["id"]
                best_name = item["name"]

        threshold = settings.face_match_threshold  # Default 0.70
        if best_sim >= threshold:
            return best_id, best_name, "KNOWN", best_sim
        elif best_sim >= 0.50:
            return best_id, best_name, "LOW_CONFIDENCE", best_sim
        else:
            return None, "UNKNOWN", "UNKNOWN", best_sim

    def process_person(
        self,
        frame: np.ndarray,
        person_bbox: List[int],  # [x1, y1, x2, y2]
        person_track_id: Optional[int] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: str = "LIVE",
        video_timestamp_sec: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Detect face from person, match with gallery, and persist observation."""
        if frame is None or frame.size == 0 or not person_bbox:
            return None

        # 1. Localize face from upper person bounding box
        detected = self.detector.extract_face_from_person(frame, person_bbox)
        if not detected:
            return None

        # 2. Match against identity gallery
        matched_id, matched_name, status_str, confidence = self.match_face(detected.crop)

        # 3. Deduplicate track logs within 15 seconds
        cache_key = f"{source_type}:{camera_id or analysis_id or 'none'}:{person_track_id or 'none'}"
        now_mono = time.monotonic()
        if cache_key in self._track_cache:
            prev_name, prev_conf, prev_time = self._track_cache[cache_key]
            if (now_mono - prev_time) < 15.0 and confidence <= prev_conf:
                return {
                    "identity_id": matched_id,
                    "identity_name": matched_name,
                    "match_status": status_str,
                    "confidence": confidence,
                }

        self._track_cache[cache_key] = (matched_name, confidence, now_mono)

        # 4. Save crop and dispatch background persistence
        record_id = f"fr-{uuid.uuid4().hex[:8]}"
        crop_filename = f"{record_id}.jpg"
        full_crop_path = os.path.join(settings.faces_dir, "detections", crop_filename)

        try:
            cv2.imwrite(full_crop_path, detected.crop)
        except Exception as e:
            logger.debug("Failed to save detected face crop: %s", e)
            crop_filename = None

        self._dispatch_persistence(
            record_id=record_id,
            source_type=source_type,
            camera_id=camera_id,
            analysis_id=analysis_id,
            person_track_id=person_track_id,
            identity_id=matched_id,
            identity_name=matched_name,
            match_status=status_str,
            confidence=confidence,
            bbox=detected.bbox,
            crop_path=crop_filename,
            video_timestamp_sec=video_timestamp_sec,
        )

        return {
            "record_id": record_id,
            "identity_id": matched_id,
            "identity_name": matched_name,
            "match_status": status_str,
            "confidence": confidence,
            "bbox": detected.bbox,
        }

    def _dispatch_persistence(
        self,
        record_id: str,
        source_type: str,
        camera_id: Optional[str],
        analysis_id: Optional[str],
        person_track_id: Optional[int],
        identity_id: Optional[str],
        identity_name: str,
        match_status: str,
        confidence: float,
        bbox: List[int],
        crop_path: Optional[str],
        video_timestamp_sec: Optional[float],
    ) -> None:
        """Non-blocking background persistence of FaceRecognitionRecord."""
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
                        person_track_id=person_track_id,
                        identity_id=identity_id,
                        identity_name=identity_name,
                        match_status=match_status,
                        confidence=confidence,
                        bbox=bbox,
                        crop_path=crop_path,
                        video_timestamp_sec=video_timestamp_sec,
                    )
                )
            except Exception as e:
                logger.error("Error persisting face recognition record %s: %s", record_id, e, exc_info=True)
            finally:
                loop.close()

        threading.Thread(target=_worker, daemon=True).start()

    async def create_record(
        self,
        record_id: str,
        source_type: str,
        camera_id: Optional[str],
        analysis_id: Optional[str],
        person_track_id: Optional[int],
        identity_id: Optional[str],
        identity_name: str,
        match_status: str,
        confidence: float,
        bbox: List[int],
        crop_path: Optional[str],
        video_timestamp_sec: Optional[float],
    ) -> FaceRecognitionRecord:
        """Insert FaceRecognitionRecord into database and broadcast on WebSocket."""
        async with AsyncSessionLocal() as session:
            record = FaceRecognitionRecord(
                id=record_id,
                source_type=source_type,
                camera_id=camera_id,
                analysis_id=analysis_id,
                person_track_id=person_track_id,
                identity_id=identity_id,
                identity_name=identity_name,
                match_status=match_status,
                confidence=confidence,
                bbox=bbox,
                face_crop_path=crop_path,
                timestamp=datetime.now(timezone.utc),
                video_timestamp_sec=video_timestamp_sec,
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)

            try:
                from app.api.v1.websocket_manager import ws_manager
                await ws_manager.broadcast({
                    "type": "face_recognition",
                    "record": {
                        "id": record.id,
                        "identity_name": record.identity_name,
                        "match_status": record.match_status,
                        "confidence": record.confidence,
                        "camera_id": record.camera_id,
                        "source_type": record.source_type,
                        "created_at": record.created_at.isoformat(),
                    }
                })
            except Exception as ws_err:
                logger.debug("Failed to broadcast face recognition event: %s", ws_err)

            # If face matched an enrolled identity, trigger watchlist incident alert
            if record.identity_id and record.match_status != "UNKNOWN":
                try:
                    from app.services.event_service import event_service
                    cat_stmt = select(PersonIdentity.category).where(PersonIdentity.id == record.identity_id)
                    cat_res = await session.execute(cat_stmt)
                    cat_val = cat_res.scalar() or "SUSPECT"
                    if cat_val in ("SUSPECT", "POI", "WATCHLIST", "BLACKLISTED"):
                        await event_service.record_watchlist_match_event(
                            identity_id=record.identity_id,
                            identity_name=record.identity_name,
                            category=cat_val,
                            confidence=record.confidence,
                            camera_id=record.camera_id,
                            analysis_id=record.analysis_id,
                            source_type=record.source_type,
                            bbox=record.bbox,
                            crop_path=record.face_crop_path,
                            video_timestamp_sec=record.video_timestamp_sec,
                            session=session,
                        )
                except Exception as alert_err:
                    logger.debug("Failed to create watchlist match alert: %s", alert_err)

            return record

    async def list_identities(
        self,
        session: AsyncSession,
        category: Optional[str] = None,
        active_only: bool = True,
        search: Optional[str] = None,
    ) -> PersonIdentityListResponse:
        """List registered identities in the border gallery."""
        await self._refresh_gallery_cache_if_needed(session)
        query = select(PersonIdentity)
        if active_only:
            query = query.where(PersonIdentity.active == True)
        if category:
            query = query.where(PersonIdentity.category == category)
        if search:
            query = query.where(PersonIdentity.display_name.ilike(f"%{search.strip()}%"))

        query = query.order_by(desc(PersonIdentity.created_at))
        res = await session.execute(query)
        items = res.scalars().all()

        return PersonIdentityListResponse(
            items=[
                PersonIdentityResponse(
                    id=i.id,
                    display_name=i.display_name,
                    category=i.category,
                    external_reference=i.external_reference,
                    face_image_path=i.face_image_path,
                    face_image_url=f"/static/faces/gallery/{i.face_image_path}" if i.face_image_path else None,
                    active=i.active,
                    notes=i.notes,
                    created_at=i.created_at,
                    updated_at=i.updated_at,
                )
                for i in items
            ],
            total=len(items),
        )

    async def get_identity(self, session: AsyncSession, identity_id: str) -> Optional[PersonIdentityResponse]:
        """Fetch single identity by ID."""
        query = select(PersonIdentity).where(PersonIdentity.id == identity_id)
        res = await session.execute(query)
        i = res.scalar_one_or_none()
        if not i:
            return None

        return PersonIdentityResponse(
            id=i.id,
            display_name=i.display_name,
            category=i.category,
            external_reference=i.external_reference,
            face_image_path=i.face_image_path,
            face_image_url=f"/static/faces/gallery/{i.face_image_path}" if i.face_image_path else None,
            active=i.active,
            notes=i.notes,
            created_at=i.created_at,
            updated_at=i.updated_at,
        )

    async def update_identity(
        self,
        session: AsyncSession,
        identity_id: str,
        display_name: Optional[str] = None,
        category: Optional[str] = None,
        external_reference: Optional[str] = None,
        active: Optional[bool] = None,
        notes: Optional[str] = None,
    ) -> Optional[PersonIdentityResponse]:
        """Update identity details or deactivate."""
        query = select(PersonIdentity).where(PersonIdentity.id == identity_id)
        res = await session.execute(query)
        i = res.scalar_one_or_none()
        if not i:
            return None

        if display_name is not None:
            i.display_name = display_name.strip()
        if category is not None:
            i.category = category
        if external_reference is not None:
            i.external_reference = external_reference.strip() if external_reference else None
        if active is not None:
            i.active = active
        if notes is not None:
            i.notes = notes

        i.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(i)

        if active is False:
            self._gallery_cache = [x for x in self._gallery_cache if x["id"] != identity_id]
        else:
            for item in self._gallery_cache:
                if item["id"] == identity_id:
                    if display_name:
                        item["name"] = display_name
                    if category:
                        item["category"] = category
        self._cache_last_loaded = time.monotonic()
        return await self.get_identity(session, identity_id)

    async def delete_identity(self, session: AsyncSession, identity_id: str) -> bool:
        """Delete an identity and its enrolled portrait image."""
        query = select(PersonIdentity).where(PersonIdentity.id == identity_id)
        res = await session.execute(query)
        i = res.scalar_one_or_none()
        if not i:
            return False

        if i.face_image_path:
            full_path = os.path.join(settings.faces_dir, "gallery", i.face_image_path)
            if os.path.exists(full_path):
                try:
                    os.remove(full_path)
                except Exception as e:
                    logger.warning("Could not delete gallery file %s: %s", full_path, e)

        await session.delete(i)
        await session.commit()
        self._gallery_cache = [x for x in self._gallery_cache if x["id"] != identity_id]
        return True

    async def list_recognition_records(
        self,
        session: AsyncSession,
        match_status: Optional[str] = None,
        identity_id: Optional[str] = None,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        source_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> FaceRecognitionListResponse:
        """List and paginate observed face recognition records."""
        query = select(FaceRecognitionRecord)
        if match_status:
            query = query.where(FaceRecognitionRecord.match_status == match_status)
        if identity_id:
            query = query.where(FaceRecognitionRecord.identity_id == identity_id)
        if camera_id:
            query = query.where(FaceRecognitionRecord.camera_id == camera_id)
        if analysis_id:
            query = query.where(FaceRecognitionRecord.analysis_id == analysis_id)
        if source_type:
            query = query.where(FaceRecognitionRecord.source_type == source_type)

        count_query = select(func.count()).select_from(query.subquery())
        total_res = await session.execute(count_query)
        total = total_res.scalar() or 0

        query = query.order_by(desc(FaceRecognitionRecord.timestamp))
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await session.execute(query)
        records = result.scalars().all()

        items = [
            FaceRecognitionRecordResponse(
                id=r.id,
                source_type=r.source_type,
                camera_id=r.camera_id,
                analysis_id=r.analysis_id,
                person_track_id=r.person_track_id,
                identity_id=r.identity_id,
                identity_name=r.identity_name,
                match_status=r.match_status,
                confidence=r.confidence,
                bbox=r.bbox,
                face_crop_path=r.face_crop_path,
                face_crop_url=f"/static/faces/detections/{r.face_crop_path}" if r.face_crop_path else None,
                timestamp=r.timestamp,
                video_timestamp_sec=r.video_timestamp_sec,
                created_at=r.created_at,
            )
            for r in records
        ]

        pages = (total + page_size - 1) // page_size if total > 0 else 1

        return FaceRecognitionListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def get_stats(self, session: AsyncSession) -> FaceRecognitionStatsResponse:
        """Aggregate operational statistics for face surveillance."""
        total_res = await session.execute(select(func.count(FaceRecognitionRecord.id)))
        total_scanned = total_res.scalar() or 0

        known_res = await session.execute(
            select(func.count(FaceRecognitionRecord.id)).where(FaceRecognitionRecord.match_status == "KNOWN")
        )
        known = known_res.scalar() or 0

        unknown_res = await session.execute(
            select(func.count(FaceRecognitionRecord.id)).where(FaceRecognitionRecord.match_status == "UNKNOWN")
        )
        unknown = unknown_res.scalar() or 0

        low_conf = total_scanned - (known + unknown)

        enrolled_res = await session.execute(
            select(func.count(PersonIdentity.id)).where(PersonIdentity.active == True)
        )
        enrolled = enrolled_res.scalar() or 0

        latest_res = await session.execute(
            select(FaceRecognitionRecord).order_by(desc(FaceRecognitionRecord.created_at)).limit(1)
        )
        latest_r = latest_res.scalar_one_or_none()
        latest_resp = None
        if latest_r:
            latest_resp = FaceRecognitionRecordResponse(
                id=latest_r.id,
                source_type=latest_r.source_type,
                camera_id=latest_r.camera_id,
                analysis_id=latest_r.analysis_id,
                person_track_id=latest_r.person_track_id,
                identity_id=latest_r.identity_id,
                identity_name=latest_r.identity_name,
                match_status=latest_r.match_status,
                confidence=latest_r.confidence,
                bbox=latest_r.bbox,
                face_crop_path=latest_r.face_crop_path,
                face_crop_url=f"/static/faces/detections/{latest_r.face_crop_path}" if latest_r.face_crop_path else None,
                timestamp=latest_r.timestamp,
                video_timestamp_sec=latest_r.video_timestamp_sec,
                created_at=latest_r.created_at,
            )

        return FaceRecognitionStatsResponse(
            total_scanned=total_scanned,
            known_matches=known,
            unknown_faces=unknown,
            low_confidence=max(0, low_conf),
            enrolled_identities=enrolled,
            latest_match=latest_resp,
        )


face_service = FaceRecognitionService()
