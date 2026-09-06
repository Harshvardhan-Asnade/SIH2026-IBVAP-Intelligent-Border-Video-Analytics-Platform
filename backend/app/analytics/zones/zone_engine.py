"""Zone Evaluation Engine for Virtual Fence and Spatial Rule Analysis.

Consumes TrackResult streams, evaluates spatial geometries against configured zones,
deduplicates entry/exit/dwell/crossing events, and maintains active spatial states.
"""

from __future__ import annotations

import time
import uuid
import logging
from collections import deque
from datetime import datetime, timezone
from typing import List, Dict, Tuple, Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.ai.tracking.types import TrackResult
from app.analytics.zones.types import (
    ZoneDefinition,
    IntrusionEvent,
    IntrusionEventType,
    TrackZoneState,
    ZoneType,
)
from app.analytics.zones.geometry import (
    is_point_in_polygon,
    check_line_crossing,
    point_side_of_line,
)

logger = logging.getLogger(__name__)


class ZoneEngine:
    """Evaluates spatial security rules (polygons & lines) for multi-camera streams."""

    MAX_RECENT_EVENTS = 100

    def __init__(self):
        # camera_id -> {zone_id: ZoneDefinition}
        self._zones: Dict[str, Dict[str, ZoneDefinition]] = {}

        # camera_id -> {(zone_id, track_id): TrackZoneState}
        self._track_states: Dict[str, Dict[Tuple[str, int], TrackZoneState]] = {}

        # In-memory recent events buffer
        self._recent_events: deque = deque(maxlen=self.MAX_RECENT_EVENTS)

        # Performance metrics
        self._eval_timestamps: deque = deque(maxlen=30)
        self._total_events_generated: int = 0
        self._avg_latency_ms: float = 0.0

        logger.info("ZoneEngine initialized")

    def load_camera_zones(self, camera_id: str, zones: List[ZoneDefinition]) -> None:
        """Update active zone configurations for a specific camera."""
        zone_map = {z.id: z for z in zones if z.enabled}
        self._zones[camera_id] = zone_map
        logger.info("Loaded %d active zones for camera %s", len(zone_map), camera_id)

    def get_camera_zones(self, camera_id: str) -> List[ZoneDefinition]:
        """Return active zone configurations for a camera."""
        return list(self._zones.get(camera_id, {}).values())

    def clear_camera_zones(self, camera_id: str) -> None:
        """Remove all zones and states for a camera."""
        self._zones.pop(camera_id, None)
        self._track_states.pop(camera_id, None)

    def evaluate_tracks(
        self,
        camera_id: str,
        tracks: List[TrackResult],
        timestamp: datetime,
    ) -> List[IntrusionEvent]:
        """Evaluate a batch of tracks against all active zones for a camera.

        Args:
            camera_id: Camera identifier.
            tracks: List of active TrackResult objects in the current frame.
            timestamp: UTC frame capture timestamp.

        Returns:
            List of generated IntrusionEvent objects (if any rules triggered).
        """
        start_time = time.monotonic()
        self._eval_timestamps.append(start_time)

        active_zones = self._zones.get(camera_id, {})
        if not active_zones or not tracks:
            # Still perform state cleanup if tracks exist
            self._cleanup_expired_tracks(camera_id, [t.track_id for t in tracks])
            return []

        if camera_id not in self._track_states:
            self._track_states[camera_id] = {}

        camera_states = self._track_states[camera_id]
        events: List[IntrusionEvent] = []
        active_track_ids = [t.track_id for t in tracks]

        for zone in active_zones.values():
            if not zone.enabled:
                continue

            for track in tracks:
                # 1. Target object filter
                if not zone.is_target_object(track.object_type):
                    continue

                state_key = (zone.id, track.track_id)
                state = camera_states.get(state_key)
                if state is None:
                    state = TrackZoneState()
                    camera_states[state_key] = state

                state.last_seen_frame = track.frame_number
                pos = track.center

                # -----------------------------------------------------
                # Polygon Zone Evaluation (Entry, Exit, Dwell)
                # -----------------------------------------------------
                if zone.zone_type == ZoneType.POLYGON.value:
                    is_inside = is_point_in_polygon(pos, zone.points)

                    if not state.is_inside and is_inside:
                        # OUTSIDE -> INSIDE: Generate single ZONE_ENTRY
                        state.is_inside = True
                        state.entered_at = timestamp
                        state.dwell_triggered = False

                        ev = IntrusionEvent(
                            id=f"ev-{uuid.uuid4().hex[:12]}",
                            camera_id=camera_id,
                            zone_id=zone.id,
                            zone_name=zone.name,
                            track_id=track.track_id,
                            object_type=track.object_type,
                            event_type=IntrusionEventType.ZONE_ENTRY.value,
                            timestamp=timestamp,
                            position=pos,
                            dwell_duration_seconds=0.0,
                            metadata={"bbox": list(track.bbox), "confidence": track.confidence},
                        )
                        events.append(ev)
                        self._record_event(ev)

                    elif state.is_inside and is_inside:
                        # INSIDE -> INSIDE: Dwell duration check
                        if state.entered_at is not None:
                            duration = (timestamp - state.entered_at).total_seconds()
                            if duration >= zone.dwell_threshold_seconds and not state.dwell_triggered:
                                state.dwell_triggered = True
                                ev = IntrusionEvent(
                                    id=f"ev-{uuid.uuid4().hex[:12]}",
                                    camera_id=camera_id,
                                    zone_id=zone.id,
                                    zone_name=zone.name,
                                    track_id=track.track_id,
                                    object_type=track.object_type,
                                    event_type=IntrusionEventType.ZONE_DWELL.value,
                                    timestamp=timestamp,
                                    position=pos,
                                    dwell_duration_seconds=duration,
                                    metadata={"bbox": list(track.bbox), "threshold": zone.dwell_threshold_seconds},
                                )
                                events.append(ev)
                                self._record_event(ev)

                    elif state.is_inside and not is_inside:
                        # INSIDE -> OUTSIDE: Generate single ZONE_EXIT
                        dwell_time = (
                            (timestamp - state.entered_at).total_seconds()
                            if state.entered_at is not None
                            else 0.0
                        )
                        state.is_inside = False
                        state.entered_at = None
                        state.dwell_triggered = False

                        ev = IntrusionEvent(
                            id=f"ev-{uuid.uuid4().hex[:12]}",
                            camera_id=camera_id,
                            zone_id=zone.id,
                            zone_name=zone.name,
                            track_id=track.track_id,
                            object_type=track.object_type,
                            event_type=IntrusionEventType.ZONE_EXIT.value,
                            timestamp=timestamp,
                            position=pos,
                            dwell_duration_seconds=dwell_time,
                            metadata={"bbox": list(track.bbox)},
                        )
                        events.append(ev)
                        self._record_event(ev)

                # -----------------------------------------------------
                # Line Zone Evaluation (Line Crossing & Direction)
                # -----------------------------------------------------
                elif zone.zone_type == ZoneType.LINE.value:
                    if len(zone.points) >= 2 and len(track.trajectory) >= 2:
                        prev_pt = track.trajectory[-2]
                        curr_pt = track.trajectory[-1]

                        crossed, direction = check_line_crossing(
                            prev_point=prev_pt,
                            curr_point=curr_pt,
                            line_start=zone.points[0],
                            line_end=zone.points[1],
                            direction_rule=zone.direction,
                        )

                        if crossed:
                            ev = IntrusionEvent(
                                id=f"ev-{uuid.uuid4().hex[:12]}",
                                camera_id=camera_id,
                                zone_id=zone.id,
                                zone_name=zone.name,
                                track_id=track.track_id,
                                object_type=track.object_type,
                                event_type=IntrusionEventType.LINE_CROSSING.value,
                                timestamp=timestamp,
                                position=curr_pt,
                                dwell_duration_seconds=0.0,
                                metadata={
                                    "direction": direction,
                                    "direction_rule": zone.direction,
                                    "bbox": list(track.bbox),
                                },
                            )
                            events.append(ev)
                            self._record_event(ev)

        # Cleanup tracks no longer present
        self._cleanup_expired_tracks(camera_id, active_track_ids)

        # Performance latency
        elapsed_ms = (time.monotonic() - start_time) * 1000.0
        self._avg_latency_ms = 0.9 * self._avg_latency_ms + 0.1 * elapsed_ms

        return events

    def _record_event(self, event: IntrusionEvent) -> None:
        """Store generated event in in-memory ring buffer."""
        self._total_events_generated += 1
        self._recent_events.append(event)
        logger.info(
            "Spatial Event [%s] camera=%s zone='%s' track=#%d obj=%s",
            event.event_type,
            event.camera_id,
            event.zone_name,
            event.track_id,
            event.object_type,
        )

    def _cleanup_expired_tracks(self, camera_id: str, active_track_ids: List[int]) -> None:
        """Purge state entries for tracks no longer active."""
        if camera_id not in self._track_states:
            return

        active_set = set(active_track_ids)
        states = self._track_states[camera_id]
        keys_to_delete = [k for k in states.keys() if k[1] not in active_set]

        for k in keys_to_delete:
            del states[k]

    def get_recent_events(
        self,
        camera_id: Optional[str] = None,
        zone_id: Optional[str] = None,
        event_type: Optional[str] = None,
        track_id: Optional[int] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Query recent in-memory spatial events with optional filters."""
        all_events = list(self._recent_events)

        if camera_id:
            all_events = [e for e in all_events if e.camera_id == camera_id]
        if zone_id:
            all_events = [e for e in all_events if e.zone_id == zone_id]
        if event_type:
            target_et = event_type.upper().strip()
            all_events = [e for e in all_events if e.event_type.upper() == target_et]
        if track_id is not None:
            all_events = [e for e in all_events if e.track_id == track_id]

        all_events.sort(key=lambda e: e.timestamp, reverse=True)
        return [e.to_dict() for e in all_events[:limit]]

    def get_metrics(self) -> Dict[str, Any]:
        """Compute ZoneEngine runtime performance metrics."""
        fps = 0.0
        if len(self._eval_timestamps) > 1:
            dur = self._eval_timestamps[-1] - self._eval_timestamps[0]
            if dur > 0:
                fps = (len(self._eval_timestamps) - 1) / dur

        total_active_zones = sum(len(z) for z in self._zones.values())

        return {
            "total_active_zones": total_active_zones,
            "total_events_generated": self._total_events_generated,
            "evaluation_fps": round(fps, 1),
            "avg_latency_ms": round(self._avg_latency_ms, 2),
        }


# Module-level singleton
zone_engine = ZoneEngine()
