"""Data types and representations for Explainable Behavioral Analytics (Phase 11).

Defines BehaviorType, BehaviorRuleConfig, and BehaviorObservation.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Tuple, Dict, Any, Optional


class BehaviorType(str, Enum):
    """Supported deterministic behavioral rule types."""
    LOITERING = "LOITERING"
    REPEATED_ZONE_ENTRY = "REPEATED_ZONE_ENTRY"
    DIRECTION_VIOLATION = "DIRECTION_VIOLATION"
    RAPID_MOVEMENT = "RAPID_MOVEMENT"
    RESTRICTED_ZONE_ACTIVITY = "RESTRICTED_ZONE_ACTIVITY"


@dataclass
class BehaviorRuleConfig:
    """Configurable definition for a behavioral security rule."""
    rule_id: str
    name: str
    rule_type: str  # BehaviorType value
    description: str
    enabled: bool = True
    severity: str = "HIGH"  # LOW, MEDIUM, HIGH, CRITICAL
    parameters: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert rule configuration to JSON-serializable dictionary."""
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "rule_type": self.rule_type,
            "description": self.description,
            "enabled": self.enabled,
            "severity": self.severity,
            "parameters": self.parameters,
        }


@dataclass
class BehaviorObservation:
    """Explainable behavioral observation produced by the BehaviorRuleEngine."""
    id: str
    rule_id: str
    rule_type: str  # LOITERING, REPEATED_ZONE_ENTRY, DIRECTION_VIOLATION, RAPID_MOVEMENT, RESTRICTED_ZONE_ACTIVITY
    camera_id: Optional[str]
    analysis_id: Optional[str]
    track_id: int
    object_type: str
    zone_id: Optional[str]
    zone_name: Optional[str]
    severity: str
    explanation: str  # Human-readable justification why event was triggered
    timestamp: datetime
    position: Tuple[int, int]  # (cx, cy)
    video_timestamp_sec: Optional[float] = None
    confidence: float = 0.95  # Detection / behavior confidence score [0.0 - 1.0]
    reason: Optional[str] = None  # Machine rationale or rule context
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert observation to JSON-serializable dictionary."""
        return {
            "id": self.id,
            "rule_id": self.rule_id,
            "rule_type": self.rule_type,
            "camera_id": self.camera_id,
            "analysis_id": self.analysis_id,
            "track_id": int(self.track_id),
            "object_type": self.object_type,
            "zone_id": self.zone_id,
            "zone_name": self.zone_name,
            "severity": self.severity,
            "confidence": round(float(self.confidence), 2),
            "reason": self.reason or self.explanation,
            "explanation": self.explanation,
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp),
            "position": [int(self.position[0]), int(self.position[1])],
            "video_timestamp_sec": self.video_timestamp_sec,
            "metadata": self.metadata,
        }
