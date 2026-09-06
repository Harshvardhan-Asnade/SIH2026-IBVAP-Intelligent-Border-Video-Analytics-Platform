"""Decoupled AI Worker thread per camera stream.

Runs object detection and multi-object tracking asynchronously on incoming FramePackets
using a bounded queue to guarantee that slow inference never blocks the RTSP reader.
"""

import time
import queue
import logging
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from app.services.stream.frame_packet import FramePacket
from app.ai.base import BaseDetector
from app.ai.types import DetectionResult
from app.ai.tracking.base import BaseTracker
from app.ai.tracking.bytetrack import ByteTracker
from app.ai.tracking.types import TrackResult
from app.ai.overlay import draw_detections_on_frame, draw_tracking_on_frame
from app.analytics.zones.zone_engine import zone_engine

logger = logging.getLogger(__name__)


class AIMetrics:
    """In-memory metrics tracker for camera AI inference and tracking performance."""

    def __init__(self, camera_id: str):
        self.camera_id = camera_id
        self.status = "IDLE"  # IDLE, ACTIVE, ERROR, STOPPED
        self.frames_received = 0
        self.frames_inferred = 0
        self.detections_count = 0
        self.inference_fps = 0.0
        self.average_latency_ms = 0.0
        self.last_inference_timestamp: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self.started_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        uptime = 0.0
        if self.started_at and self.status == "ACTIVE":
            uptime = (datetime.now(timezone.utc) - self.started_at).total_seconds()

        return {
            "camera_id": self.camera_id,
            "ai_status": self.status,
            "frames_received": self.frames_received,
            "frames_inferred": self.frames_inferred,
            "detections_count": self.detections_count,
            "inference_fps": round(self.inference_fps, 1),
            "avg_latency_ms": round(self.average_latency_ms, 1),
            "last_inference_timestamp": (
                self.last_inference_timestamp.isoformat()
                if self.last_inference_timestamp
                else None
            ),
            "error_message": self.error_message,
            "uptime_seconds": round(uptime, 1),
        }


class AIWorker:
    """Threaded AI worker that runs inference & tracking on a single camera's frames."""

    FPS_WINDOW_SIZE = 20
    MAX_RECENT_BUFFER = 50

    def __init__(
        self,
        camera_id: str,
        detector: BaseDetector,
        tracker: Optional[BaseTracker] = None,
        inference_interval: int = 1,
        max_queue_size: int = 2,
    ):
        self.camera_id = camera_id
        self.detector = detector
        self.tracker: BaseTracker = tracker or ByteTracker(camera_id=camera_id)
        self.inference_interval = max(1, inference_interval)

        self._queue: queue.Queue = queue.Queue(maxsize=max_queue_size)
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        self._metrics = AIMetrics(camera_id)
        self._timestamps: List[float] = []
        self._latencies: List[float] = []

        # Latest results and visual frame
        self._latest_detections: List[DetectionResult] = []
        self._latest_tracks: List[TrackResult] = []
        self._latest_annotated_frame: Optional[Any] = None
        self._recent_detections: deque = deque(maxlen=self.MAX_RECENT_BUFFER)
        self._recent_tracks: deque = deque(maxlen=self.MAX_RECENT_BUFFER)

    def start(self) -> None:
        """Start the worker background thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("AI worker for camera %s is already running", self.camera_id)
            return

        self._stop_event.clear()
        self._metrics = AIMetrics(self.camera_id)
        self._metrics.status = "ACTIVE"
        self._metrics.started_at = datetime.now(timezone.utc)
        self.tracker.reset()

        self._thread = threading.Thread(
            target=self._run,
            name=f"ai-worker-{self.camera_id}",
            daemon=True,
        )
        self._thread.start()
        model_name = "YOLO26S" if "yolo26s" in str(getattr(self.detector, "model_path", "")).lower() else "YOLO26M"
        logger.info(
            "AI worker started: Source=CCTV/RTSP/Live, Camera=%s, AI Profile=LIVE_SURVEILLANCE, Model=%s, Interval=%d",
            self.camera_id,
            model_name,
            self.inference_interval,
        )

    def stop(self) -> None:
        """Stop the worker thread gracefully."""
        if not self._thread:
            return

        logger.info("Stopping AI worker for camera %s...", self.camera_id)
        self._stop_event.set()

        # Unblock queue
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass

        if self._thread.is_alive():
            self._thread.join(timeout=3.0)

        self._metrics.status = "STOPPED"
        logger.info("AI worker for camera %s stopped", self.camera_id)

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def push_frame(self, packet: FramePacket) -> bool:
        """Submit a frame packet for AI inference (non-blocking).

        If queue is full, the oldest frame is discarded to ensure zero lag.
        """
        if self._stop_event.is_set():
            return False

        self._metrics.frames_received += 1

        # Frame interval skipping
        if self.inference_interval > 1 and (self._metrics.frames_received % self.inference_interval != 0):
            return False

        try:
            # If queue full, pop oldest frame first
            if self._queue.full():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass

            self._queue.put_nowait(packet)
            return True
        except queue.Full:
            return False

    def get_metrics(self) -> Dict[str, Any]:
        """Return thread-safe snapshot of AI metrics."""
        return self._metrics.to_dict()

    def get_tracking_metrics(self) -> Dict[str, Any]:
        """Return thread-safe snapshot of tracking metrics."""
        return self.tracker.metrics

    def get_latest_detections(self) -> List[DetectionResult]:
        """Return latest detection results for the most recent frame."""
        with self._lock:
            return list(self._latest_detections)

    def get_latest_tracks(self) -> List[TrackResult]:
        """Return latest active tracks for the most recent frame."""
        with self._lock:
            return list(self._latest_tracks)

    def get_recent_detections(self) -> List[DetectionResult]:
        """Return recent detection history from in-memory ring buffer."""
        with self._lock:
            return list(self._recent_detections)

    def get_recent_tracks(self) -> List[TrackResult]:
        """Return recent track history from in-memory ring buffer."""
        with self._lock:
            return list(self._recent_tracks)

    def get_annotated_frame(self) -> Optional[Any]:
        """Return latest frame with bounding boxes and trajectories rendered."""
        with self._lock:
            return self._latest_annotated_frame

    def _calculate_fps(self) -> float:
        if len(self._timestamps) < 2:
            return 0.0
        elapsed = self._timestamps[-1] - self._timestamps[0]
        if elapsed <= 0:
            return 0.0
        return (len(self._timestamps) - 1) / elapsed

    def _run(self) -> None:
        """Main inference and tracking worker loop."""
        while not self._stop_event.is_set():
            try:
                # Wait for next frame with timeout to allow checking stop_event
                packet = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if packet is None or self._stop_event.is_set():
                break

            try:
                start_time = time.monotonic()

                # 1. Run AI Detector (produces DetectionResult[])
                detections = self.detector.detect(packet)

                # 2. Run Multi-Object Tracker (produces TrackResult[])
                tracks: List[TrackResult] = []
                try:
                    tracks = self.tracker.update(
                        detections=detections,
                        frame_number=packet.frame_number,
                        timestamp=packet.timestamp,
                    )
                except Exception as track_err:
                    logger.error("Tracking update error for camera %s: %s", self.camera_id, track_err, exc_info=True)

                elapsed_ms = (time.monotonic() - start_time) * 1000.0
                now = datetime.now(timezone.utc)
                now_mono = time.monotonic()

                # Update metrics
                self._metrics.frames_inferred += 1
                self._metrics.detections_count += len(detections)
                self._metrics.last_inference_timestamp = now
                self._metrics.status = "ACTIVE"
                self._metrics.error_message = None

                # FPS sliding window
                self._timestamps.append(now_mono)
                if len(self._timestamps) > self.FPS_WINDOW_SIZE:
                    self._timestamps = self._timestamps[-self.FPS_WINDOW_SIZE:]
                self._metrics.inference_fps = self._calculate_fps()

                # Latency moving average
                self._latencies.append(elapsed_ms)
                if len(self._latencies) > self.FPS_WINDOW_SIZE:
                    self._latencies = self._latencies[-self.FPS_WINDOW_SIZE:]
                self._metrics.average_latency_ms = sum(self._latencies) / len(self._latencies)

                # 3. Evaluate Spatial Security Rules (Virtual Fence & Intrusion Detection)
                intrusion_track_ids = set()
                try:
                    events = zone_engine.evaluate_tracks(
                        camera_id=self.camera_id,
                        tracks=tracks,
                        timestamp=packet.timestamp,
                    )
                    if events:
                        intrusion_track_ids = {
                            e.track_id
                            for e in events
                            if e.event_type in {"ZONE_ENTRY", "ZONE_DWELL", "LINE_CROSSING"}
                        }
                        for ev in events:
                            self._dispatch_event_to_service(ev, frame=packet.frame)
                except Exception as zone_err:
                    logger.error("Zone evaluation error for camera %s: %s", self.camera_id, zone_err, exc_info=True)

                # 3b. Run Vehicle Tracking & ANPR on vehicle tracks periodically (every 5 frames)
                if packet.frame_number % 5 == 0:
                    try:
                        from app.services.anpr_service import anpr_service
                        vehicle_classes = {"car", "truck", "bus", "motorcycle", "vehicle"}
                        for trk in tracks:
                            if trk.class_name.lower() in vehicle_classes:
                                self._dispatch_vehicle_track_to_service(
                                    track_id=trk.track_id,
                                    vehicle_type=trk.class_name.lower(),
                                    bbox=[int(x) for x in trk.bbox],
                                )
                                anpr_service.process_vehicle(
                                    frame=packet.frame,
                                    vehicle_bbox=[int(x) for x in trk.bbox],
                                    vehicle_type=trk.class_name.lower(),
                                    vehicle_track_id=trk.track_id,
                                    camera_id=self.camera_id,
                                    source_type="LIVE",
                                )
                    except Exception as anpr_err:
                        logger.debug("Live ANPR processing error for camera %s: %s", self.camera_id, anpr_err)

                # 3c. Run Face Recognition on person tracks periodically (every 5 frames)
                if packet.frame_number % 5 == 0:
                    try:
                        from app.services.face_service import face_service
                        for trk in tracks:
                            if trk.class_name.lower() == "person":
                                face_service.process_person(
                                    frame=packet.frame,
                                    person_bbox=[int(x) for x in trk.bbox],
                                    person_track_id=trk.track_id,
                                    camera_id=self.camera_id,
                                    source_type="LIVE",
                                )
                    except Exception as face_err:
                        logger.debug("Live face recognition error for camera %s: %s", self.camera_id, face_err)

                # 3d. Run Behavioral Analytics on tracks and zone events (Phase 11)
                try:
                    from app.services.behavior_service import behavior_service
                    behavior_obs = behavior_service.evaluate(
                        tracks=tracks,
                        zone_events=events or [],
                        camera_id=self.camera_id,
                    )
                    for obs in behavior_obs:
                        behavior_service.dispatch_observation(
                            observation=obs,
                            source_type="LIVE",
                            camera_id=self.camera_id,
                        )
                except Exception as beh_err:
                    logger.debug("Live behavioral evaluation error for camera %s: %s", self.camera_id, beh_err)

                # 4. Render rich tracking overlay frame with Zones, Track IDs, and Trajectory trails
                camera_zones = zone_engine.get_camera_zones(self.camera_id)
                annotated = draw_tracking_on_frame(
                    frame=packet.frame,
                    tracks=tracks,
                    zones=camera_zones,
                    intrusion_track_ids=intrusion_track_ids,
                    show_trajectory=True,
                )

                # Update storage thread-safely
                with self._lock:
                    self._latest_detections = detections
                    self._latest_tracks = tracks
                    self._latest_annotated_frame = annotated

                    for d in detections:
                        self._recent_detections.append(d)
                    for t in tracks:
                        self._recent_tracks.append(t)

            except Exception as e:
                logger.error("AI worker error processing frame for camera %s: %s", self.camera_id, e, exc_info=True)
                self._metrics.status = "ERROR"
                self._metrics.error_message = str(e)
            finally:
                self._queue.task_done()

        logger.info("AI worker loop terminated for camera %s", self.camera_id)

    def _dispatch_event_to_service(self, event, frame: Optional[Any] = None) -> None:
        """Non-blocking asynchronous dispatch of intrusion event to EventService with visual snapshot capture."""
        def _persist():
            import asyncio
            from app.services.event_service import event_service
            try:
                # Capture visual evidence snapshot if frame is available
                if frame is not None and hasattr(frame, "shape"):
                    try:
                        import os
                        evidence_dir = os.path.abspath(
                            os.path.join(os.path.dirname(__file__), "..", "static", "evidence")
                        )
                        os.makedirs(evidence_dir, exist_ok=True)
                        snap_name = f"evi_{event.event_id}.jpg"
                        snap_full = os.path.join(evidence_dir, snap_name)
                        cv2.imwrite(snap_full, frame)
                        if not hasattr(event, "metadata") or event.metadata is None:
                            event.metadata = {}
                        event.metadata["snapshot_path"] = snap_name
                        event.metadata["evidence_url"] = f"/static/evidence/{snap_name}"
                    except Exception as snap_err:
                        logger.debug("Failed to write live intrusion snapshot: %s", snap_err)

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(
                    event_service.record_intrusion_event(
                        intrusion_event=event,
                        source_type="LIVE",
                        camera_id=self.camera_id,
                    )
                )
                loop.close()
            except Exception as e:
                logger.debug("Failed to asynchronously persist live event: %s", e)

        threading.Thread(target=_persist, daemon=True).start()

    def _dispatch_vehicle_track_to_service(
        self,
        track_id: int,
        vehicle_type: str,
        bbox: List[int],
    ) -> None:
        """Non-blocking asynchronous dispatch of vehicle track observation to VehicleService."""
        def _record():
            import asyncio
            from app.services.vehicle_service import vehicle_service
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(
                    vehicle_service.record_vehicle_track(
                        track_id=track_id,
                        vehicle_type=vehicle_type,
                        bbox=bbox,
                        camera_id=self.camera_id,
                        source_type="LIVE",
                    )
                )
                loop.close()
            except Exception as e:
                logger.debug("Failed to asynchronously record live vehicle track: %s", e)

        threading.Thread(target=_record, daemon=True).start()


