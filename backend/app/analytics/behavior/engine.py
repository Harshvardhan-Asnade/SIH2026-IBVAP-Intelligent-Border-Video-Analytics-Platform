"""Deterministic Explainable Behavior Rule Engine (Phase 11).

Evaluates active tracked object trajectories and spatial events against configurable rules:
- LOITERING: Dwell duration exceeds threshold in a zone.
- REPEATED_ZONE_ENTRY: Same object enters and exits a zone multiple times within a time window.
- DIRECTION_VIOLATION: Movement vector opposes designated corridor direction.
- RAPID_MOVEMENT: Trajectory velocity exceeds movement speed threshold.
"""

import logging
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any, Set

from app.analytics.behavior.types import (
    BehaviorType,
    BehaviorRuleConfig,
    BehaviorObservation,
)
from app.analytics.zones.types import IntrusionEvent

logger = logging.getLogger(__name__)


class BehaviorRuleEngine:
    """Engine executing deterministic, explainable behavioral surveillance rules."""

    def __init__(self) -> None:
        # Configurable rules dictionary
        self.rules: Dict[str, BehaviorRuleConfig] = {
            "loitering_default": BehaviorRuleConfig(
                rule_id="loitering_default",
                name="Restricted Zone Loitering",
                rule_type=BehaviorType.LOITERING.value,
                description="Triggers when an object remains inside a restricted zone longer than the configured dwell threshold.",
                enabled=True,
                severity="HIGH",
                parameters={"loitering_threshold_seconds": 15.0},
            ),
            "repeated_entry_default": BehaviorRuleConfig(
                rule_id="repeated_entry_default",
                name="Repeated Zone Entry",
                rule_type=BehaviorType.REPEATED_ZONE_ENTRY.value,
                description="Triggers when the same object enters a protected zone repeatedly within a time window.",
                enabled=True,
                severity="CRITICAL",
                parameters={"max_entries": 3, "window_seconds": 60.0},
            ),
            "direction_violation_default": BehaviorRuleConfig(
                rule_id="direction_violation_default",
                name="Corridor Direction Violation",
                rule_type=BehaviorType.DIRECTION_VIOLATION.value,
                description="Triggers when an object moves counter to the expected directional flow.",
                enabled=True,
                severity="HIGH",
                parameters={
                    "expected_angle_deg": 90.0,  # 90 degrees (e.g. downward/inward)
                    "tolerance_deg": 60.0,
                    "min_distance_px": 30.0,
                },
            ),
            "rapid_movement_default": BehaviorRuleConfig(
                rule_id="rapid_movement_default",
                name="Anomalous Rapid Movement",
                rule_type=BehaviorType.RAPID_MOVEMENT.value,
                description="Triggers when an object's trajectory speed exceeds the normal corridor traversal threshold.",
                enabled=True,
                severity="MEDIUM",
                parameters={
                    "speed_threshold_px_per_sec": 250.0,
                    "min_points": 4,
                },
            ),
            "restricted_zone_default": BehaviorRuleConfig(
                rule_id="restricted_zone_default",
                name="Restricted Zone Suspicious Activity",
                rule_type=BehaviorType.RESTRICTED_ZONE_ACTIVITY.value,
                description="Triggers when a person or vehicle is detected moving inside a designated high-security or restricted perimeter zone.",
                enabled=True,
                severity="CRITICAL",
                parameters={
                    "min_confidence": 0.5,
                },
            ),
        }

        # Internal state tracking:
        # 1. Loitering trigger cache: (source_id, zone_id, track_id) -> bool
        self._loitering_triggered: Set[Tuple[str, str, int]] = set()

        # 2. Zone entry history for repeated entry: (source_id, zone_id, track_id) -> list of timestamp floats
        self._zone_entry_history: Dict[Tuple[str, str, int], List[float]] = {}
        self._repeated_entry_triggered: Set[Tuple[str, str, int]] = set()

        # 3. Direction violation trigger cache: (source_id, zone_id, track_id) -> bool
        self._direction_triggered: Set[Tuple[str, str, int]] = set()

        # 4. Rapid movement trigger cache: (source_id, track_id) -> last_triggered_time
        self._rapid_movement_last_triggered: Dict[Tuple[str, int], float] = {}

        # 5. Track timestamp trajectory cache: (source_id, track_id) -> list of (cx, cy, timestamp_sec)
        self._track_trajectory_times: Dict[Tuple[str, int], List[Tuple[int, int, float]]] = {}

        # 6. Restricted zone activity trigger cache: (source_id, zone_id, track_id) -> bool
        self._restricted_zone_triggered: Set[Tuple[str, str, int]] = set()

    def get_rules(self) -> List[BehaviorRuleConfig]:
        """Return list of all configured behavioral rules."""
        return list(self.rules.values())

    def get_rule(self, rule_id: str) -> Optional[BehaviorRuleConfig]:
        """Get single rule by ID."""
        return self.rules.get(rule_id)

    def update_rule(
        self,
        rule_id: str,
        enabled: Optional[bool] = None,
        severity: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Optional[BehaviorRuleConfig]:
        """Update configurable parameters of a behavioral rule."""
        rule = self.rules.get(rule_id)
        if not rule:
            return None

        if enabled is not None:
            rule.enabled = enabled
        if severity is not None:
            rule.severity = severity
        if parameters is not None:
            rule.parameters.update(parameters)

        return rule

    def reset_state(self) -> None:
        """Clear all active tracking state (useful for tests or stream restarts)."""
        self._loitering_triggered.clear()
        self._zone_entry_history.clear()
        self._repeated_entry_triggered.clear()
        self._direction_triggered.clear()
        self._rapid_movement_last_triggered.clear()
        self._track_trajectory_times.clear()
        self._restricted_zone_triggered.clear()

    def evaluate(
        self,
        tracks: List[Any],
        zone_events: List[IntrusionEvent],
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
        current_time_epoch: Optional[float] = None,
    ) -> List[BehaviorObservation]:
        """Evaluate tracks and spatial events against all active behavioral rules.
        
        Returns a list of explainable BehaviorObservation instances.
        """
        observations: List[BehaviorObservation] = []
        source_id = camera_id or analysis_id or "default"
        now_epoch = current_time_epoch if current_time_epoch is not None else time.time()
        now_ts = datetime.now(timezone.utc)

        # Track-to-zone spatial index for enriching corridor/movement observations
        track_zone_map: Dict[int, Tuple[str, str]] = {}

        # 1. Process Zone Events for Loitering, Repeated Entry, Restricted Zone Activity, and Zone Exits
        for event in zone_events:
            zone_id = event.zone_id or "unknown_zone"
            track_id = int(event.track_id)
            obj_type = event.object_type or "person"
            zone_name = event.zone_name or "Restricted Zone"
            key = (source_id, zone_id, track_id)

            if event.event_type != "ZONE_EXIT":
                track_zone_map[track_id] = (zone_id, zone_name)

            # Zone Exit: Clear session triggers so subsequent interactions can trigger
            if event.event_type == "ZONE_EXIT":
                self._loitering_triggered.discard(key)
                self._direction_triggered.discard(key)
                self._restricted_zone_triggered.discard(key)
                continue

            # Zone Entry: Evaluate Repeated Zone Entry and Restricted Zone Suspicious Activity
            if event.event_type == "ZONE_ENTRY":
                # 1a. Restricted Zone Suspicious Activity (Behavior 5)
                rz_rule = self.rules.get("restricted_zone_default")
                if rz_rule and rz_rule.enabled and key not in self._restricted_zone_triggered:
                    self._restricted_zone_triggered.add(key)
                    conf = float(event.metadata.get("confidence", 0.95)) if event.metadata else 0.95
                    explanation = (
                        f"{obj_type.upper()} #{track_id} detected moving inside high-security "
                        f"restricted zone '{zone_name}'."
                    )
                    reason = f"Unauthorized entry into high-security restricted zone '{zone_name}'"
                    obs = BehaviorObservation(
                        id=f"beh-{uuid.uuid4().hex[:8]}",
                        rule_id=rz_rule.rule_id,
                        rule_type=BehaviorType.RESTRICTED_ZONE_ACTIVITY.value,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        track_id=track_id,
                        object_type=obj_type,
                        zone_id=zone_id,
                        zone_name=zone_name,
                        severity=rz_rule.severity,
                        confidence=conf,
                        reason=reason,
                        explanation=explanation,
                        timestamp=now_ts,
                        position=event.position,
                        video_timestamp_sec=video_timestamp_sec,
                        metadata={
                            "zone_id": zone_id,
                            "zone_name": zone_name,
                            "confidence": conf,
                            "bbox": event.metadata.get("bbox", []) if event.metadata else [],
                        },
                    )
                    observations.append(obs)

                # 1b. Repeated Zone Entry (Behavior 2)
                rule = self.rules.get("repeated_entry_default")
                if rule and rule.enabled:
                    max_entries = int(rule.parameters.get("max_entries", 3))
                    window_sec = float(rule.parameters.get("window_seconds", 60.0))

                    # Append entry timestamp
                    if key not in self._zone_entry_history:
                        self._zone_entry_history[key] = []
                    self._zone_entry_history[key].append(now_epoch)

                    # Prune entries outside window
                    cutoff = now_epoch - window_sec
                    self._zone_entry_history[key] = [t for t in self._zone_entry_history[key] if t >= cutoff]

                    entries_count = len(self._zone_entry_history[key])
                    if entries_count >= max_entries and key not in self._repeated_entry_triggered:
                        self._repeated_entry_triggered.add(key)
                        explanation = (
                            f"{obj_type.upper()} #{track_id} entered zone '{zone_name}' "
                            f"{entries_count} times within {window_sec:.0f}s, exceeding "
                            f"the repeated entry threshold of {max_entries} entries."
                        )
                        reason = f"{entries_count} entries within {window_sec:.0f}s exceeded threshold of {max_entries}"
                        obs = BehaviorObservation(
                            id=f"beh-{uuid.uuid4().hex[:8]}",
                            rule_id=rule.rule_id,
                            rule_type=BehaviorType.REPEATED_ZONE_ENTRY.value,
                            camera_id=camera_id,
                            analysis_id=analysis_id,
                            track_id=track_id,
                            object_type=obj_type,
                            zone_id=zone_id,
                            zone_name=zone_name,
                            severity=rule.severity,
                            confidence=0.98,
                            reason=reason,
                            explanation=explanation,
                            timestamp=now_ts,
                            position=event.position,
                            video_timestamp_sec=video_timestamp_sec,
                            metadata={
                                "entry_count": entries_count,
                                "window_seconds": window_sec,
                                "max_entries": max_entries,
                            },
                        )
                        observations.append(obs)

            # Zone Dwell: Evaluate Loitering rule (Behavior 1)
            if event.event_type == "ZONE_DWELL":
                rule = self.rules.get("loitering_default")
                if rule and rule.enabled:
                    threshold = float(rule.parameters.get("loitering_threshold_seconds", 15.0))
                    dwell = float(event.dwell_duration_seconds)

                    if dwell >= threshold and key not in self._loitering_triggered:
                        self._loitering_triggered.add(key)
                        explanation = (
                            f"{obj_type.upper()} #{track_id} remained inside '{zone_name}' "
                            f"for {dwell:.1f}s, exceeding the configured {threshold:.1f}s "
                            f"loitering threshold."
                        )
                        reason = f"Dwell duration {dwell:.1f}s exceeded loitering threshold {threshold:.1f}s"
                        obs = BehaviorObservation(
                            id=f"beh-{uuid.uuid4().hex[:8]}",
                            rule_id=rule.rule_id,
                            rule_type=BehaviorType.LOITERING.value,
                            camera_id=camera_id,
                            analysis_id=analysis_id,
                            track_id=track_id,
                            object_type=obj_type,
                            zone_id=zone_id,
                            zone_name=zone_name,
                            severity=rule.severity,
                            confidence=0.95,
                            reason=reason,
                            explanation=explanation,
                            timestamp=now_ts,
                            position=event.position,
                            video_timestamp_sec=video_timestamp_sec,
                            metadata={
                                "dwell_duration_seconds": dwell,
                                "loitering_threshold_seconds": threshold,
                            },
                        )
                        observations.append(obs)

        # 2. Process Tracks for Direction Violation and Rapid Movement Speed
        for track in tracks:
            track_id = int(track.track_id)
            obj_type = getattr(track, "object_type", getattr(track, "class_name", "object"))
            center = track.center if hasattr(track, "center") else (
                int((track.bbox[0] + track.bbox[2]) / 2),
                int((track.bbox[1] + track.bbox[3]) / 2),
            )
            trajectory = getattr(track, "trajectory", [])
            track_key = (source_id, track_id)

            # Record trajectory with timestamps
            if track_key not in self._track_trajectory_times:
                self._track_trajectory_times[track_key] = []
            self._track_trajectory_times[track_key].append((center[0], center[1], now_epoch))

            # Keep last 30 trajectory points with timestamps
            if len(self._track_trajectory_times[track_key]) > 30:
                self._track_trajectory_times[track_key] = self._track_trajectory_times[track_key][-30:]

            # Resolve associated zone if track is inside one
            assoc_zone_id, assoc_zone_name = track_zone_map.get(track_id, (None, None))

            # 2a. Evaluate Direction Violation (Behavior 3)
            dir_rule = self.rules.get("direction_violation_default")
            if dir_rule and dir_rule.enabled and len(trajectory) >= 3:
                start_pt = trajectory[0]
                end_pt = trajectory[-1]
                dx = end_pt[0] - start_pt[0]
                dy = end_pt[1] - start_pt[1]
                dist = math.sqrt(dx * dx + dy * dy)

                min_dist = float(dir_rule.parameters.get("min_distance_px", 30.0))
                if dist >= min_dist:
                    # Heading angle in degrees [0, 360) where 0 = right (+x), 90 = down (+y)
                    observed_angle = (math.degrees(math.atan2(dy, dx)) + 360) % 360
                    expected_angle = float(dir_rule.parameters.get("expected_angle_deg", 90.0))
                    tolerance = float(dir_rule.parameters.get("tolerance_deg", 60.0))

                    # Compute angular difference
                    diff = abs(observed_angle - expected_angle)
                    diff = min(diff, 360 - diff)

                    # Direction violation triggers when moving in counter-flow (difference > 180 - tolerance)
                    violation_threshold = 180.0 - tolerance
                    dir_zone_label = assoc_zone_id or "corridor_zone"
                    dir_key = (source_id, dir_zone_label, track_id)

                    if diff >= violation_threshold and dir_key not in self._direction_triggered:
                        self._direction_triggered.add(dir_key)
                        z_display = assoc_zone_name or "Corridor Sector"
                        explanation = (
                            f"{obj_type.upper()} #{track_id} moved counter to designated corridor flow "
                            f"(observed heading {observed_angle:.0f}°, opposing expected direction {expected_angle:.0f}° "
                            f"with {tolerance:.0f}° corridor tolerance)."
                        )
                        reason = (
                            f"Observed heading {observed_angle:.0f}° opposed corridor flow "
                            f"{expected_angle:.0f}° by {diff:.0f}°"
                        )
                        obs = BehaviorObservation(
                            id=f"beh-{uuid.uuid4().hex[:8]}",
                            rule_id=dir_rule.rule_id,
                            rule_type=BehaviorType.DIRECTION_VIOLATION.value,
                            camera_id=camera_id,
                            analysis_id=analysis_id,
                            track_id=track_id,
                            object_type=obj_type,
                            zone_id=assoc_zone_id,
                            zone_name=z_display,
                            severity=dir_rule.severity,
                            confidence=0.92,
                            reason=reason,
                            explanation=explanation,
                            timestamp=now_ts,
                            position=center,
                            video_timestamp_sec=video_timestamp_sec,
                            metadata={
                                "observed_angle_deg": round(observed_angle, 1),
                                "expected_angle_deg": expected_angle,
                                "displacement_px": round(dist, 1),
                                "zone_name": z_display,
                            },
                        )
                        observations.append(obs)

            # 2b. Evaluate Rapid Movement Speed (Behavior 4)
            spd_rule = self.rules.get("rapid_movement_default")
            if spd_rule and spd_rule.enabled:
                hist = self._track_trajectory_times.get(track_key, [])
                min_pts = int(spd_rule.parameters.get("min_points", 4))
                threshold_spd = float(spd_rule.parameters.get("speed_threshold_px_per_sec", 250.0))

                if len(hist) >= min_pts:
                    pt_old = hist[0]
                    pt_new = hist[-1]
                    dt = pt_new[2] - pt_old[2]

                    if dt >= 0.2:  # Measure across at least 200ms
                        disp = math.sqrt((pt_new[0] - pt_old[0])**2 + (pt_new[1] - pt_old[1])**2)
                        speed_px_sec = disp / dt

                        last_trig = self._rapid_movement_last_triggered.get(track_key, 0.0)
                        if speed_px_sec >= threshold_spd and (now_epoch - last_trig) > 10.0:
                            self._rapid_movement_last_triggered[track_key] = now_epoch
                            z_display = assoc_zone_name or "Restricted Corridor"
                            explanation = (
                                f"{obj_type.upper()} #{track_id} recorded anomalous movement speed "
                                f"of {speed_px_sec:.1f} px/s, exceeding configured corridor speed threshold "
                                f"({threshold_spd:.1f} px/s)."
                            )
                            reason = f"Speed {speed_px_sec:.1f} px/s exceeded velocity threshold {threshold_spd:.1f} px/s"
                            obs = BehaviorObservation(
                                id=f"beh-{uuid.uuid4().hex[:8]}",
                                rule_id=spd_rule.rule_id,
                                rule_type=BehaviorType.RAPID_MOVEMENT.value,
                                camera_id=camera_id,
                                analysis_id=analysis_id,
                                track_id=track_id,
                                object_type=obj_type,
                                zone_id=assoc_zone_id,
                                zone_name=z_display,
                                severity=spd_rule.severity,
                                confidence=0.90,
                                reason=reason,
                                explanation=explanation,
                                timestamp=now_ts,
                                position=center,
                                video_timestamp_sec=video_timestamp_sec,
                                metadata={
                                    "speed_px_per_sec": round(speed_px_sec, 1),
                                    "threshold_speed": threshold_spd,
                                    "measurement_interval_sec": round(dt, 2),
                                    "zone_name": z_display,
                                },
                            )
                            observations.append(obs)

        return observations
