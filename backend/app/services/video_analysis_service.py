"""Video Investigation & Analysis Service.

Handles secure video upload, validation, sequential frame extraction,
reusing the existing YOLO26 detector, ByteTracker, and ZoneEngine to produce
aggregate intelligence, timestamped investigation timelines, and annotated MP4 video.
"""

import os
import cv2
import numpy as np
import time
import uuid
import shutil
import logging
import asyncio
import threading
import subprocess
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple, Set

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.video_analysis import VideoAnalysisJob
from app.schemas.video_analysis import (
    VideoAnalysisConfig,
    VideoZoneCreate,
    VideoAnalysisStartRequest,
    TimelineEvent,
)
from app.services.stream.frame_packet import FramePacket
from app.ai.service import ai_service
from app.ai.yolo_detector import YOLODetector
from app.ai.tracking.bytetrack import ByteTracker
from app.ai.tracking.types import TrackResult
from app.ai.overlay import draw_tracking_on_frame
from app.analytics.zones.types import ZoneDefinition, ZoneType, IntrusionEvent
import queue
from app.analytics.zones.zone_engine import ZoneEngine

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}
CHUNK_SIZE = 1024 * 1024  # 1MB chunks


class BackgroundVideoWriter:
    """Asynchronous video writer that writes annotated frames in a dedicated background worker thread.

    Decouples OpenCV disk I/O and frame compression from the AI inference pipeline,
    allowing inference and disk writes to execute concurrently.
    """

    def __init__(self, path: str, fourcc: int, fps: float, size: Tuple[int, int], maxsize: int = 64):
        self._writer = cv2.VideoWriter(path, fourcc, fps, size)
        self._queue: queue.Queue = queue.Queue(maxsize=maxsize)
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _worker(self) -> None:
        while not self._stop_event.is_set() or not self._queue.empty():
            try:
                frame = self._queue.get(timeout=0.05)
                self._writer.write(frame)
                self._queue.task_done()
            except queue.Empty:
                pass

    def write(self, frame: np.ndarray) -> None:
        self._queue.put(frame)

    def release(self) -> None:
        self._stop_event.set()
        self._thread.join()
        self._writer.release()


class VideoAnalysisService:
    """Service managing video investigation jobs, background batch processing, and results."""

    def __init__(self):
        # In-memory transient progress tracking: {job_id: {...}}
        self._active_progress: Dict[str, Dict[str, Any]] = {}
        # Concurrency control
        self._semaphore = threading.Semaphore(settings.video_analysis_max_concurrent_jobs)
        # Cancel flags: {job_id: threading.Event}
        self._cancel_events: Dict[str, threading.Event] = {}

    @staticmethod
    def classify_event_category(event_type: str) -> str:
        """Classify an event into SECURITY, INTELLIGENCE, or TELEMETRY."""
        evt = (event_type or "").upper()
        if evt in (
            "ZONE_ENTRY",
            "ZONE_EXIT",
            "ZONE_DWELL",
            "LINE_CROSSING",
            "LOITERING",
            "DIRECTION_VIOLATION",
            "RAPID_MOVEMENT",
            "REPEATED_ZONE_ENTRY",
        ):
            return "SECURITY"
        if evt in ("ANPR", "ANPR_RECOGNITION", "FACE_RECOGNITION", "FACE_DETECTED"):
            return "INTELLIGENCE"
        return "TELEMETRY"

    _classify_event_category = classify_event_category

    def _ensure_directories(self) -> None:
        """Ensure upload and output storage directories exist."""
        os.makedirs(settings.video_upload_dir, exist_ok=True)
        os.makedirs(settings.video_output_dir, exist_ok=True)

    async def upload_video(self, file: UploadFile, db: AsyncSession) -> VideoAnalysisJob:
        """Validate uploaded video, store securely with UUID, extract metadata and thumbnail."""
        self._ensure_directories()

        original_filename = os.path.basename(file.filename or "uploaded_video.mp4")
        ext = os.path.splitext(original_filename)[1].lower()

        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(
                f"Unsupported video format: '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        analysis_id = f"analysis-{uuid.uuid4().hex[:12]}"
        safe_filename = f"{analysis_id}{ext}"
        storage_path = os.path.abspath(os.path.join(settings.video_upload_dir, safe_filename))
        thumbnail_path = os.path.abspath(os.path.join(settings.video_upload_dir, f"{analysis_id}_thumb.jpg"))

        # Stream file to disk in chunks with size limit enforcement
        max_bytes = settings.video_max_upload_mb * 1024 * 1024
        total_bytes = 0

        try:
            with open(storage_path, "wb") as f_out:
                while True:
                    chunk = await file.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise ValueError(
                            f"File exceeds maximum upload size of {settings.video_max_upload_mb} MB"
                        )
                    f_out.write(chunk)
        except Exception:
            if os.path.exists(storage_path):
                os.remove(storage_path)
            raise

        # Probe video using OpenCV
        cap = cv2.VideoCapture(storage_path)
        if not cap.isOpened():
            if os.path.exists(storage_path):
                os.remove(storage_path)
            raise ValueError("Uploaded file is corrupted or not a valid video stream.")

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if fps <= 0 or fps > 120:
            fps = 25.0
        if frame_count <= 0:
            # Fallback count
            frame_count = 0

        duration_seconds = round(frame_count / fps, 2) if frame_count > 0 and fps > 0 else 0.0

        # Extract first valid frame as thumbnail
        ret, first_frame = cap.read()
        if ret and first_frame is not None:
            cv2.imwrite(thumbnail_path, first_frame)
        else:
            thumbnail_path = None

        cap.release()

        # Create database record
        job = VideoAnalysisJob(
            id=analysis_id,
            filename=original_filename,
            storage_path=storage_path,
            thumbnail_path=thumbnail_path,
            status="QUEUED",
            file_size_bytes=total_bytes,
            mime_type=file.content_type or "video/mp4",
            width=width,
            height=height,
            source_fps=fps,
            frame_count=frame_count,
            duration_seconds=duration_seconds,
            processed_frames=0,
            progress_percent=0.0,
        )

        db.add(job)
        await db.commit()
        await db.refresh(job)

        logger.info(
            "Uploaded video id=%s filename='%s' (%dx%d, %.1f fps, %d frames, %.1fs)",
            job.id,
            job.filename,
            job.width,
            job.height,
            job.source_fps,
            job.frame_count,
            job.duration_seconds,
        )
        return job

    async def start_analysis(
        self,
        analysis_id: str,
        start_req: VideoAnalysisStartRequest,
        db: AsyncSession,
    ) -> VideoAnalysisJob:
        """Configure analysis rules and launch background batch processing."""
        job = await self.get_job(analysis_id, db)
        if not job:
            raise ValueError(f"Analysis job '{analysis_id}' not found")

        if job.status == "PROCESSING":
            raise ValueError(f"Analysis job '{analysis_id}' is already processing")

        # Update configuration and zones
        config_dict = start_req.configuration.model_dump() if start_req.configuration else {}
        zones_list = [z.model_dump() for z in (start_req.zones or [])]

        job.configuration = config_dict
        job.zones = zones_list
        job.status = "QUEUED"
        job.error_message = None
        job.progress_percent = 0.0
        job.processed_frames = 0

        await db.commit()
        await db.refresh(job)

        # Set up cancel token and progress tracker
        self._cancel_events[analysis_id] = threading.Event()
        self._active_progress[analysis_id] = {
            "id": analysis_id,
            "filename": job.filename,
            "status": "QUEUED",
            "progress_percent": 0.0,
            "frames_total": job.frame_count or 0,
            "frames_processed": 0,
            "detections_count": 0,
            "tracks_count": 0,
            "intrusion_events_count": 0,
            "current_fps": 0.0,
            "elapsed_seconds": 0.0,
        }

        # Spawn background processing thread
        thread = threading.Thread(
            target=self._run_analysis_worker,
            args=(analysis_id,),
            daemon=True,
            name=f"VideoAnalyzer-{analysis_id}",
        )
        thread.start()

        return job

    def _run_analysis_worker(self, analysis_id: str) -> None:
        """Background worker thread executing sequential batch analysis on the video."""
        with self._semaphore:
            logger.info("[video-analyzer] Starting batch analysis worker for %s", analysis_id)
            cancel_event = self._cancel_events.get(analysis_id) or threading.Event()

            # Create async DB session runner
            async def _update_db_status(
                status: str,
                started: bool = False,
                completed: bool = False,
                error_msg: Optional[str] = None,
                metrics: Optional[Dict[str, Any]] = None,
                results: Optional[Dict[str, Any]] = None,
                output_path: Optional[str] = None,
            ):
                async with AsyncSessionLocal() as session:
                    res = await session.execute(select(VideoAnalysisJob).where(VideoAnalysisJob.id == analysis_id))
                    j = res.scalar_one_or_none()
                    if j:
                        j.status = status
                        if started:
                            j.started_at = datetime.now(timezone.utc)
                        if completed:
                            j.completed_at = datetime.now(timezone.utc)
                        if error_msg is not None:
                            j.error_message = error_msg
                        if output_path is not None:
                            j.output_path = output_path
                        if metrics:
                            for k, v in metrics.items():
                                if hasattr(j, k):
                                    setattr(j, k, v)
                        if results:
                            j.results_summary = results
                        await session.commit()

            # Retrieve job from DB synchronously via asyncio
            async def _fetch_job() -> Optional[Dict[str, Any]]:
                async with AsyncSessionLocal() as session:
                    res = await session.execute(select(VideoAnalysisJob).where(VideoAnalysisJob.id == analysis_id))
                    j = res.scalar_one_or_none()
                    if not j:
                        return None
                    return {
                        "storage_path": j.storage_path,
                        "filename": j.filename,
                        "frame_count": j.frame_count,
                        "source_fps": j.source_fps,
                        "width": j.width,
                        "height": j.height,
                        "configuration": j.configuration or {},
                        "zones": j.zones or [],
                    }

            job_info = asyncio.run(_fetch_job())
            if not job_info:
                logger.error("[video-analyzer] Job %s not found in DB", analysis_id)
                return

            storage_path = job_info["storage_path"]
            config = job_info["configuration"]
            zones_data = job_info["zones"]

            if not os.path.exists(storage_path):
                asyncio.run(_update_db_status("FAILED", error_msg="Video source file missing from storage"))
                return

            # Mark PROCESSING
            asyncio.run(_update_db_status("PROCESSING", started=True))
            if analysis_id in self._active_progress:
                self._active_progress[analysis_id]["status"] = "PROCESSING"

            # Resolve target compute device (support "auto", "mps", "cuda", "gpu", "cpu")
            target_device = (config.get("device") or settings.ai_device or "cpu").lower()
            if target_device in ("auto", "gpu"):
                import torch
                if torch.cuda.is_available():
                    target_device = "cuda"
                elif torch.backends.mps.is_available():
                    target_device = "mps"
                else:
                    target_device = "cpu"

            # Resolve AI Profile (Default for Uploaded Video is FORENSIC_HIGH_ACCURACY -> YOLO26M)
            from app.ai.profiles import validate_ai_profile, get_model_path_for_profile, get_profile_info
            requested_profile = config.get("ai_profile") or config.get("model_variant") or "FORENSIC_HIGH_ACCURACY"
            try:
                active_profile_enum = validate_ai_profile(requested_profile)
            except ValueError as e:
                logger.error("Invalid AI Profile requested for job %s: %s", analysis_id, e)
                asyncio.run(_update_db_status("FAILED", error_msg=f"Invalid AI Profile: {e}"))
                return

            profile_info = get_profile_info(active_profile_enum)
            target_profile = profile_info["profile"]
            profile_display_name = profile_info["display_name"]
            model_name = profile_info["model_name"]
            target_model_path = get_model_path_for_profile(active_profile_enum)
            target_variant = "M" if model_name == "YOLO26M" else "S"

            logger.info(
                "Starting analysis session: Source=Uploaded Video, Job=%s, AI Profile=%s (%s), Model=%s (%s), Device=%s",
                analysis_id,
                target_profile,
                profile_display_name,
                model_name,
                target_model_path,
                target_device,
            )

            # Check if global detector matches target device, model path, and threshold
            if (
                ai_service.detector is not None
                and ai_service.detector.is_ready
                and getattr(ai_service.detector, "requested_device", "") == target_device
                and getattr(ai_service.detector, "confidence_threshold", None) == config.get("confidence_threshold", settings.ai_confidence_threshold)
                and getattr(ai_service.detector, "model_path", "") == target_model_path
            ):
                detector = ai_service.detector
            else:
                detector = YOLODetector(
                    model_path=target_model_path,
                    device=target_device,
                    confidence_threshold=config.get("confidence_threshold", settings.ai_confidence_threshold),
                )
                detector.load_model()

            # Build class filter based on configuration
            detect_person = config.get("detect_person", True)
            detect_vehicle = config.get("detect_vehicle", True)
            enable_tracking = config.get("enable_tracking", True)
            enable_zones = config.get("enable_zones", True)

            # Create isolated tracker session
            tracker = ByteTracker(
                camera_id=analysis_id,
                track_thresh=config.get("confidence_threshold", settings.ai_confidence_threshold),
                match_thresh=settings.track_match_threshold,
                max_missed_frames=settings.track_max_missed_frames,
            )

            # Create isolated ZoneEngine & load video zones
            zone_engine = ZoneEngine()
            zone_defs: List[ZoneDefinition] = []
            if enable_zones and zones_data:
                for zd in zones_data:
                    zone_defs.append(
                        ZoneDefinition(
                            id=zd.get("id") or f"zone-{uuid.uuid4().hex[:8]}",
                            camera_id=analysis_id,
                            name=zd.get("name", "Zone"),
                            zone_type=zd.get("zone_type", ZoneType.POLYGON.value),
                            points=[(float(p[0]), float(p[1])) for p in zd.get("points", [])],
                            enabled=zd.get("enabled", True),
                            target_object_types=zd.get("target_object_types", ["person", "car", "vehicle"]),
                            direction=zd.get("direction", "ANY"),
                            dwell_threshold_seconds=float(zd.get("dwell_threshold_seconds", 5.0)),
                        )
                    )
                zone_engine.load_camera_zones(analysis_id, zone_defs)

            # Setup video capture
            cap = cv2.VideoCapture(storage_path)
            if not cap.isOpened():
                asyncio.run(_update_db_status("FAILED", error_msg="Could not open video stream for decoding"))
                return

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or job_info["width"] or 1280
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or job_info["height"] or 720
            fps = float(cap.get(cv2.CAP_PROP_FPS)) or job_info["source_fps"] or 25.0
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or job_info["frame_count"] or 1

            # Output video writer
            self._ensure_directories()
            raw_output_path = os.path.abspath(os.path.join(settings.video_output_dir, f"{analysis_id}_raw.mp4"))
            final_output_path = os.path.abspath(os.path.join(settings.video_output_dir, f"{analysis_id}_annotated.mp4"))

            # Determine frame stride and batch size
            frame_stride = max(1, int(config.get("frame_stride") or getattr(settings, "video_frame_stride", 2)))
            batch_size = max(1, int(config.get("batch_size") or getattr(settings, "video_batch_size", 4)))

            output_fps = max(1.0, fps / frame_stride)
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = BackgroundVideoWriter(raw_output_path, fourcc, output_fps, (width, height))

            total_input_frames = 0
            processed_frames = 0
            total_detections = 0
            unique_tracks_seen: Set[int] = set()
            person_tracks_seen: Set[int] = set()
            vehicle_tracks_seen: Set[int] = set()
            intrusion_events_list: List[IntrusionEvent] = []
            timeline_events: List[Dict[str, Any]] = []

            start_time = time.time()
            last_db_sync = time.time()

            # Buffer for batch processing
            packet_buffer: List[FramePacket] = []

            def _process_batch(packets: List[FramePacket]) -> None:
                nonlocal total_detections, processed_frames
                if not packets:
                    return

                # Hardware-accelerated batch inference
                batch_detections = detector.detect_batch(packets)

                for p_idx, packet in enumerate(packets):
                    processed_frames += 1
                    detections = batch_detections[p_idx] if p_idx < len(batch_detections) else []

                    # Filter target classes
                    filtered_detections = []
                    for d in detections:
                        obj = d.object_type.lower()
                        if obj == "person" and not detect_person:
                            continue
                        if obj in ("car", "vehicle", "truck", "bus", "motorcycle", "bicycle") and not detect_vehicle:
                            continue
                        filtered_detections.append(d)

                    total_detections += len(filtered_detections)

                    # ByteTrack Tracking
                    if enable_tracking:
                        tracks: List[TrackResult] = tracker.update(filtered_detections, packet.frame_number, packet.timestamp)
                    else:
                        tracks = [
                            TrackResult(
                                track_id=idx + 1,
                                object_type=d.object_type,
                                confidence=d.confidence,
                                bbox=d.bbox,
                                age=1,
                                time_since_update=0,
                                trajectory=[(float((d.bbox[0] + d.bbox[2]) / 2), float((d.bbox[1] + d.bbox[3]) / 2))],
                            )
                            for idx, d in enumerate(filtered_detections)
                        ]

                    rel_sec = (packet.frame_number - 1) / fps
                    current_intrusion_ids: Set[int] = set()

                    # Record track unique occurrences as TELEMETRY
                    for t in tracks:
                        if t.track_id not in unique_tracks_seen:
                            unique_tracks_seen.add(t.track_id)
                            obj_type = t.object_type.lower()
                            if obj_type == "person":
                                person_tracks_seen.add(t.track_id)
                            else:
                                vehicle_tracks_seen.add(t.track_id)

                            timeline_events.append({
                                "timestamp_sec": round(rel_sec, 2),
                                "timestamp_formatted": self._format_timestamp(rel_sec),
                                "event_type": "DETECTION",
                                "category": "TELEMETRY",
                                "track_id": t.track_id,
                                "object_type": t.object_type,
                                "zone_name": None,
                                "description": f"{t.object_type.upper()} #{t.track_id} detected ({int(round(t.confidence * 100))}%)",
                            })

                    # Zone Rule Evaluation (SECURITY)
                    events = []
                    if enable_zones and zone_defs:
                        events = zone_engine.evaluate_tracks(analysis_id, tracks, packet.timestamp)
                        for ev in events:
                            intrusion_events_list.append(ev)
                            current_intrusion_ids.add(ev.track_id)

                            if ev.event_type == "ZONE_ENTRY":
                                desc = f"{ev.object_type.upper()} #{ev.track_id} entered '{ev.zone_name}'"
                            elif ev.event_type == "ZONE_DWELL":
                                desc = f"{ev.object_type.upper()} #{ev.track_id} dwelling in '{ev.zone_name}' ({ev.dwell_duration_seconds}s)"
                            elif ev.event_type == "ZONE_EXIT":
                                desc = f"{ev.object_type.upper()} #{ev.track_id} exited '{ev.zone_name}'"
                            elif ev.event_type == "LINE_CROSSING":
                                desc = f"{ev.object_type.upper()} #{ev.track_id} crossed line '{ev.zone_name}'"
                            else:
                                desc = f"{ev.object_type.upper()} #{ev.track_id} {ev.event_type} in '{ev.zone_name}'"

                            timeline_events.append({
                                "timestamp_sec": round(rel_sec, 2),
                                "timestamp_formatted": self._format_timestamp(rel_sec),
                                "event_type": ev.event_type,
                                "category": "SECURITY",
                                "track_id": ev.track_id,
                                "object_type": ev.object_type,
                                "zone_name": ev.zone_name,
                                "description": desc,
                            })

                            # Dispatch to central EventService for persistent operational tracking
                            try:
                                from app.services.event_service import event_service
                                if packet.frame is not None:
                                    try:
                                        evidence_dir = os.path.abspath(
                                            os.path.join(os.path.dirname(__file__), "..", "static", "evidence")
                                        )
                                        os.makedirs(evidence_dir, exist_ok=True)
                                        snap_name = f"evi_{ev.event_id}.jpg"
                                        snap_path = os.path.join(evidence_dir, snap_name)
                                        if not os.path.exists(snap_path):
                                            cv2.imwrite(snap_path, packet.frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                                        if ev.metadata is None:
                                            ev.metadata = {}
                                        ev.metadata["snapshot_path"] = snap_name
                                        ev.metadata["evidence_url"] = f"/api/v1/evidence/{ev.event_id}/snapshot"
                                    except Exception as snap_err:
                                        logger.debug("Failed saving frame snapshot: %s", snap_err)

                                event_service.record_intrusion_event_sync(
                                    intrusion_event=ev,
                                    source_type="VIDEO_ANALYSIS",
                                    analysis_id=analysis_id,
                                    video_timestamp_sec=round(rel_sec, 2),
                                )
                            except Exception as ev_dispatch_err:
                                logger.debug("Failed to dispatch offline video intrusion event: %s", ev_dispatch_err)

                    # ANPR Plate Recognition on vehicle tracks (INTELLIGENCE)
                    if detect_vehicle and processed_frames % 5 == 0:
                        try:
                            from app.services.vehicle_service import vehicle_service
                            from app.services.anpr_service import anpr_service
                            vehicle_classes = {"car", "truck", "bus", "motorcycle", "vehicle"}
                            for t in tracks:
                                if t.object_type.lower() in vehicle_classes:
                                    try:
                                        vehicle_service.record_vehicle_track_sync(
                                            track_id=t.track_id,
                                            vehicle_type=t.object_type.lower(),
                                            bbox=[int(x) for x in t.bbox],
                                            analysis_id=analysis_id,
                                            source_type="VIDEO_ANALYSIS",
                                            video_timestamp_sec=rel_sec,
                                        )
                                    except Exception as v_err:
                                        logger.debug("Vehicle track record error: %s", v_err)

                                    anpr_res = anpr_service.process_vehicle(
                                        frame=packet.frame,
                                        vehicle_bbox=[int(x) for x in t.bbox],
                                        vehicle_type=t.object_type.lower(),
                                        vehicle_track_id=t.track_id,
                                        analysis_id=analysis_id,
                                        source_type="VIDEO_ANALYSIS",
                                        video_timestamp_sec=rel_sec,
                                    )
                                    if anpr_res and anpr_res.is_valid:
                                        timeline_events.append({
                                            "timestamp_sec": round(rel_sec, 2),
                                            "timestamp_formatted": self._format_timestamp(rel_sec),
                                            "event_type": "ANPR",
                                            "category": "INTELLIGENCE",
                                            "track_id": t.track_id,
                                            "object_type": t.object_type,
                                            "zone_name": None,
                                            "description": f"Plate '{anpr_res.plate_text}' recognized on {t.object_type.upper()} #{t.track_id} ({int(round(anpr_res.confidence * 100))}%)",
                                        })
                        except Exception as anpr_err:
                            logger.debug("ANPR offline analysis error: %s", anpr_err)

                    # Face Recognition on person tracks (INTELLIGENCE)
                    if detect_person and processed_frames % 5 == 0:
                        try:
                            from app.services.face_service import face_service
                            if getattr(face_service, "_gallery_cache", None):
                                for t in tracks:
                                    if t.object_type.lower() == "person":
                                        fr_res = face_service.process_person(
                                            frame=packet.frame,
                                            person_bbox=[int(x) for x in t.bbox],
                                            person_track_id=t.track_id,
                                            analysis_id=analysis_id,
                                            source_type="VIDEO_ANALYSIS",
                                            video_timestamp_sec=rel_sec,
                                        )
                                    if fr_res and fr_res.get("match_status") == "KNOWN":
                                        timeline_events.append({
                                            "timestamp_sec": round(rel_sec, 2),
                                            "timestamp_formatted": self._format_timestamp(rel_sec),
                                            "event_type": "FACE_RECOGNITION",
                                            "category": "INTELLIGENCE",
                                            "track_id": t.track_id,
                                            "object_type": "person",
                                            "zone_name": None,
                                            "description": f"Identified '{fr_res['identity_name']}' on PERSON #{t.track_id} ({int(round(fr_res['confidence'] * 100))}%)",
                                        })
                        except Exception as face_err:
                            logger.debug("Face recognition offline error: %s", face_err)

                    # Behavioral Analytics (SECURITY)
                    try:
                        from app.services.behavior_service import behavior_service
                        beh_obs = behavior_service.evaluate(
                            tracks=tracks,
                            zone_events=events if (enable_zones and zone_defs) else [],
                            analysis_id=analysis_id,
                            video_timestamp_sec=round(rel_sec, 2),
                        )
                        for b_obs in beh_obs:
                            behavior_service.dispatch_observation(
                                observation=b_obs,
                                source_type="VIDEO_ANALYSIS",
                                analysis_id=analysis_id,
                                video_timestamp_sec=round(rel_sec, 2),
                            )
                            timeline_events.append({
                                "timestamp_sec": round(rel_sec, 2),
                                "timestamp_formatted": self._format_timestamp(rel_sec),
                                "event_type": b_obs.rule_type,
                                "category": "SECURITY",
                                "track_id": b_obs.track_id,
                                "object_type": b_obs.object_type,
                                "zone_name": b_obs.zone_name,
                                "description": b_obs.explanation,
                            })
                    except Exception as beh_err:
                        logger.debug("Behavioral offline analysis error: %s", beh_err)

                    # Render HUD Overlay and write to output video
                    annotated_frame = draw_tracking_on_frame(
                        frame=packet.frame,
                        tracks=tracks,
                        zones=zone_defs if enable_zones else None,
                        intrusion_track_ids=current_intrusion_ids,
                        show_trajectory=enable_tracking,
                    )
                    writer.write(annotated_frame)

            try:
                while True:
                    if cancel_event.is_set():
                        logger.info("[video-analyzer] Job %s was cancelled by user", analysis_id)
                        cap.release()
                        writer.release()
                        asyncio.run(_update_db_status("CANCELLED"))
                        if analysis_id in self._active_progress:
                            self._active_progress[analysis_id]["status"] = "CANCELLED"
                        return

                    ret, frame = cap.read()
                    if not ret or frame is None:
                        break

                    total_input_frames += 1

                    # Stride-based frame skipping
                    if total_input_frames % frame_stride != 0:
                        continue

                    # Exact original video timestamp mapping
                    rel_seconds = (total_input_frames - 1) / fps
                    frame_ts = datetime.fromtimestamp(rel_seconds, timezone.utc)

                    packet = FramePacket(
                        camera_id=analysis_id,
                        frame=frame,
                        frame_number=total_input_frames,
                        timestamp=frame_ts,
                        width=width,
                        height=height,
                    )
                    packet_buffer.append(packet)

                    if len(packet_buffer) >= batch_size:
                        _process_batch(packet_buffer)
                        packet_buffer.clear()

                    # Update live progress
                    now = time.time()
                    elapsed = now - start_time
                    cur_fps = round(total_input_frames / elapsed, 1) if elapsed > 0 else 0.0
                    progress_pct = min(100.0, round((total_input_frames / total_frames) * 100, 1)) if total_frames > 0 else 100.0

                    if analysis_id in self._active_progress:
                        self._active_progress[analysis_id].update({
                            "progress_percent": progress_pct,
                            "frames_processed": total_input_frames,
                            "detections_count": total_detections,
                            "tracks_count": len(unique_tracks_seen),
                            "intrusion_events_count": len(intrusion_events_list),
                            "current_fps": cur_fps,
                            "elapsed_seconds": round(elapsed, 1),
                        })

                    # Periodic DB sync every 2 seconds
                    if now - last_db_sync >= 2.0:
                        last_db_sync = now
                        metrics_update = {
                            "processed_frames": total_input_frames,
                            "progress_percent": progress_pct,
                            "detections_count": total_detections,
                            "tracks_count": len(unique_tracks_seen),
                            "intrusion_events_count": len(intrusion_events_list),
                            "persons_detected": len(person_tracks_seen),
                            "vehicles_detected": len(vehicle_tracks_seen),
                            "processing_time_seconds": round(elapsed, 2),
                            "avg_inference_fps": cur_fps,
                        }
                        asyncio.run(_update_db_status("PROCESSING", metrics=metrics_update))

                # Flush remaining buffered packets
                if packet_buffer:
                    _process_batch(packet_buffer)
                    packet_buffer.clear()

            except Exception as e:
                logger.exception("[video-analyzer] Error during batch video processing: %s", e)
                cap.release()
                writer.release()
                asyncio.run(_update_db_status("FAILED", error_msg=f"Video analysis processing error: {str(e)}"))
                if analysis_id in self._active_progress:
                    self._active_progress[analysis_id]["status"] = "FAILED"
                return

            cap.release()
            writer.release()

            # Finalize annotated MP4 with FFmpeg for browser H.264 compatibility if available
            total_duration = time.time() - start_time
            proc_fps = round(total_input_frames / total_duration, 1) if total_duration > 0 else 0.0
            inf_fps = round(processed_frames / total_duration, 1) if total_duration > 0 else 0.0
            video_dur_sec = total_input_frames / fps if fps > 0 else 0.0
            rt_factor = round(video_dur_sec / total_duration, 2) if total_duration > 0 else 1.0

            final_video_path = self._optimize_video_for_web(raw_output_path, final_output_path)

            # Sort timeline events chronologically
            timeline_events.sort(key=lambda x: x["timestamp_sec"])

            sec_events_count = sum(1 for e in timeline_events if e.get("category") == "SECURITY")
            intel_events_count = sum(1 for e in timeline_events if e.get("category") == "INTELLIGENCE")
            telem_events_count = sum(1 for e in timeline_events if e.get("category") == "TELEMETRY")

            # Final results summary payload
            results_payload = {
                "total_frames": total_input_frames,
                "processed_frames": processed_frames,
                "persons_detected": len(person_tracks_seen),
                "vehicles_detected": len(vehicle_tracks_seen),
                "total_detections": total_detections,
                "unique_tracks": len(unique_tracks_seen),
                "intrusion_events": len(intrusion_events_list),
                "security_events_count": sec_events_count,
                "intelligence_events_count": intel_events_count,
                "telemetry_count": telem_events_count,
                "source_fps": round(fps, 2),
                "processing_fps": proc_fps,
                "avg_inference_fps": inf_fps,
                "realtime_factor": rt_factor,
                "processing_time_seconds": round(total_duration, 2),
                "device": target_device,
                "model_variant": target_variant,
                "ai_profile": target_profile,
                "profile_display_name": profile_display_name,
                "model_name": model_name,
                "timeline": timeline_events,
            }

            final_metrics = {
                "processed_frames": total_input_frames,
                "progress_percent": 100.0,
                "detections_count": total_detections,
                "tracks_count": len(unique_tracks_seen),
                "intrusion_events_count": len(intrusion_events_list),
                "persons_detected": len(person_tracks_seen),
                "vehicles_detected": len(vehicle_tracks_seen),
                "processing_time_seconds": round(total_duration, 2),
                "avg_inference_fps": proc_fps,
            }

            asyncio.run(
                _update_db_status(
                    "COMPLETED",
                    completed=True,
                    metrics=final_metrics,
                    results=results_payload,
                    output_path=final_video_path,
                )
            )

            if analysis_id in self._active_progress:
                self._active_progress[analysis_id].update({
                    "status": "COMPLETED",
                    "progress_percent": 100.0,
                    "frames_processed": total_input_frames,
                })

            logger.info(
                "[video-analyzer] Completed analysis %s in %.2fs: Source=Uploaded Video, AI Profile=%s (%s), Model=%s, Proc FPS=%.1f, Inf FPS=%.1f, Realtime=%.2fx, Detections=%d, Tracks=%d",
                analysis_id,
                total_duration,
                target_profile,
                profile_display_name,
                model_name,
                proc_fps,
                inf_fps,
                rt_factor,
                total_detections,
                len(unique_tracks_seen),
            )

    def _optimize_video_for_web(self, raw_path: str, final_path: str) -> str:
        """Fast-remux/re-encode raw video using FFmpeg with H.264 + faststart for browser playback."""
        if not os.path.exists(raw_path):
            return raw_path

        ffmpeg_bin = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg" or "/usr/local/bin/ffmpeg"
        if ffmpeg_bin and os.path.exists(ffmpeg_bin):
            try:
                cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    raw_path,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    final_path,
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(final_path) and os.path.getsize(final_path) > 0:
                    try:
                        os.remove(raw_path)
                    except OSError:
                        pass
                    return final_path
            except Exception as e:
                logger.warning("[video-analyzer] FFmpeg web optimization failed: %s. Using raw output.", e)

        # Fallback to raw output
        if os.path.exists(raw_path):
            shutil.copy2(raw_path, final_path)
            return final_path
        return raw_path

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """Format seconds into MM:SS format."""
        m = int(seconds // 60)
        s = int(seconds % 60)
        return f"{m:02d}:{s:02d}"

    def get_live_progress(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """Return real-time in-memory progress for an active or completed job."""
        return self._active_progress.get(analysis_id)

    async def get_job(self, analysis_id: str, db: AsyncSession) -> Optional[VideoAnalysisJob]:
        """Fetch a video analysis job by ID."""
        res = await db.execute(select(VideoAnalysisJob).where(VideoAnalysisJob.id == analysis_id))
        return res.scalar_one_or_none()

    async def list_jobs(
        self,
        db: AsyncSession,
        status_filter: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[VideoAnalysisJob], int]:
        """List video analysis jobs with optional status filter and pagination."""
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        query = select(VideoAnalysisJob)
        count_query = select(func.count()).select_from(VideoAnalysisJob)

        if status_filter:
            query = query.where(VideoAnalysisJob.status == status_filter.upper())
            count_query = count_query.where(VideoAnalysisJob.status == status_filter.upper())

        total_res = await db.execute(count_query)
        total = total_res.scalar() or 0

        query = query.order_by(VideoAnalysisJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        res = await db.execute(query)
        jobs = list(res.scalars().all())

        return jobs, total

    async def cancel_job(self, analysis_id: str, db: AsyncSession) -> Optional[VideoAnalysisJob]:
        """Cancel an in-progress or queued job."""
        job = await self.get_job(analysis_id, db)
        if not job:
            return None

        if job.status in ("QUEUED", "PROCESSING"):
            if analysis_id in self._cancel_events:
                self._cancel_events[analysis_id].set()
            job.status = "CANCELLED"
            await db.commit()
            await db.refresh(job)
            if analysis_id in self._active_progress:
                self._active_progress[analysis_id]["status"] = "CANCELLED"

        return job

    async def delete_job(self, analysis_id: str, db: AsyncSession) -> bool:
        """Delete a job record and remove associated files from disk."""
        job = await self.get_job(analysis_id, db)
        if not job:
            return False

        # Cancel if running
        if analysis_id in self._cancel_events:
            self._cancel_events[analysis_id].set()

        # Delete files
        for p in (job.storage_path, job.output_path, job.thumbnail_path):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass

        # Cleanup memory
        self._active_progress.pop(analysis_id, None)
        self._cancel_events.pop(analysis_id, None)

        await db.delete(job)
        await db.commit()
        logger.info("Deleted video analysis job %s and cleaned artifacts", analysis_id)
        return True


video_analysis_service = VideoAnalysisService()
