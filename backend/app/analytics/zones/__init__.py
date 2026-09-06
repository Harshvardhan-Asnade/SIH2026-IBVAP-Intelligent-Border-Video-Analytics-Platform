"""Virtual Fence & Spatial Analytics Package for IBVAP.

Exports:
    zone_engine: Singleton ZoneEngine orchestrator
    ZoneEngine: Zone evaluation engine class
    ZoneType: Polygon or Line zone type enum
    ZoneDirection: Directional constraint enum
    IntrusionEventType: Event types (ZONE_ENTRY, ZONE_EXIT, ZONE_DWELL, LINE_CROSSING)
    IntrusionEvent: Intrusion event dataclass
    ZoneDefinition: Active zone definition dataclass
"""

from app.analytics.zones.types import (
    ZoneType,
    ZoneDirection,
    IntrusionEventType,
    IntrusionEvent,
    ZoneDefinition,
    TrackZoneState,
)
from app.analytics.zones.geometry import (
    is_point_in_polygon,
    check_line_crossing,
    point_side_of_line,
    line_segments_intersect,
)
from app.analytics.zones.zone_engine import ZoneEngine, zone_engine

__all__ = [
    "zone_engine",
    "ZoneEngine",
    "ZoneType",
    "ZoneDirection",
    "IntrusionEventType",
    "IntrusionEvent",
    "ZoneDefinition",
    "TrackZoneState",
    "is_point_in_polygon",
    "check_line_crossing",
    "point_side_of_line",
    "line_segments_intersect",
]
