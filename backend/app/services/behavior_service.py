"""Behavioral Analytics Service (Phase 11).

Orchestrates the BehaviorRuleEngine across live and offline video streams,
handles rule configurations, async persistence through EventService, and statistics.
"""

import asyncio
import logging
import threading
from typing import Dict, List, Optional, Any

from app.analytics.behavior.types import (
    BehaviorRuleConfig,
    BehaviorObservation,
)
from app.analytics.behavior.engine import BehaviorRuleEngine
from app.analytics.zones.types import IntrusionEvent

logger = logging.getLogger(__name__)


class BehaviorService:
    """Service coordinating explainable behavioral analytics."""

    def __init__(self) -> None:
        self.engine = BehaviorRuleEngine()
        self._stats_lock = threading.Lock()
        self._stats: Dict[str, int] = {
            "total_observations": 0,
            "loitering_count": 0,
            "repeated_entry_count": 0,
            "direction_violation_count": 0,
            "rapid_movement_count": 0,
            "restricted_zone_count": 0,
        }
        self._recent_observations: List[Dict[str, Any]] = []

    def get_rules(self) -> List[Dict[str, Any]]:
        """Return all configured rules as dictionaries."""
        return [r.to_dict() for r in self.engine.get_rules()]

    def get_rule(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """Get single rule configuration by ID."""
        rule = self.engine.get_rule(rule_id)
        return rule.to_dict() if rule else None

    def update_rule(
        self,
        rule_id: str,
        enabled: Optional[bool] = None,
        severity: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update configurable parameters of a rule."""
        updated = self.engine.update_rule(
            rule_id=rule_id,
            enabled=enabled,
            severity=severity,
            parameters=parameters,
        )
        return updated.to_dict() if updated else None

    def evaluate(
        self,
        tracks: List[Any],
        zone_events: List[IntrusionEvent],
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
    ) -> List[BehaviorObservation]:
        """Evaluate tracks and zone events against active behavioral rules."""
        observations = self.engine.evaluate(
            tracks=tracks,
            zone_events=zone_events,
            camera_id=camera_id,
            analysis_id=analysis_id,
            video_timestamp_sec=video_timestamp_sec,
        )

        # Update stats
        if observations:
            with self._stats_lock:
                for obs in observations:
                    self._stats["total_observations"] += 1
                    rtype = obs.rule_type.lower()
                    if "loitering" in rtype:
                        self._stats["loitering_count"] += 1
                    elif "repeated" in rtype:
                        self._stats["repeated_entry_count"] += 1
                    elif "direction" in rtype:
                        self._stats["direction_violation_count"] += 1
                    elif "rapid" in rtype:
                        self._stats["rapid_movement_count"] += 1
                    elif "restricted" in rtype:
                        self._stats["restricted_zone_count"] += 1

                    self._recent_observations.append(obs.to_dict())
                    if len(self._recent_observations) > 100:
                        self._recent_observations = self._recent_observations[-100:]

        return observations

    def dispatch_observation(
        self,
        observation: BehaviorObservation,
        source_type: str,
        camera_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        video_timestamp_sec: Optional[float] = None,
    ) -> None:
        """Asynchronously dispatch behavioral observation to EventService in a non-blocking background thread."""
        def _persist():
            from app.services.event_service import event_service
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(
                    event_service.record_behavior_event(
                        observation=observation,
                        source_type=source_type,
                        camera_id=camera_id,
                        analysis_id=analysis_id,
                        video_timestamp_sec=video_timestamp_sec or observation.video_timestamp_sec,
                    )
                )
                loop.close()
            except Exception as e:
                logger.debug("Failed to asynchronously persist behavior event: %s", e)

        threading.Thread(target=_persist, daemon=True).start()

    def get_stats(self) -> Dict[str, Any]:
        """Return behavioral analytics metrics and recent observations."""
        with self._stats_lock:
            return {
                "metrics": dict(self._stats),
                "recent_observations": list(self._recent_observations[-20:]),
            }


# Singleton service instance
behavior_service = BehaviorService()
