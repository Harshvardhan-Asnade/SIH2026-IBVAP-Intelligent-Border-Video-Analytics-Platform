"""HUD Detection, Tracking & Virtual Fence Overlay utility for video frame preview.

Renders high-visibility bounding boxes, persistent Track IDs, motion trajectory trails,
virtual fence polygons/lines, and intrusion alert highlights onto video frames using OpenCV.
"""

from typing import List, Tuple, Dict, Optional, Set
import cv2
import numpy as np
from app.ai.types import DetectionResult
from app.ai.tracking.types import TrackResult
from app.analytics.zones.types import ZoneDefinition, ZoneType

# Distinct BGR color palette per object category
CLASS_COLORS: Dict[str, Tuple[int, int, int]] = {
    "person": (34, 200, 94),        # Vibrant Emerald Green
    "car": (255, 140, 40),          # Bright Sky Blue
    "vehicle": (255, 140, 40),      # Bright Sky Blue
    "truck": (240, 210, 0),         # Cyan
    "bus": (240, 210, 0),           # Cyan
    "motorcycle": (0, 180, 255),    # Warm Amber
    "bicycle": (0, 180, 255),       # Warm Amber
    "intrusion": (30, 30, 230),     # Bright Crimson Red
    "default": (180, 180, 180),     # Neutral Grey
}

# Zone rendering colors (BGR)
ZONE_COLORS = [
    (0, 165, 255),   # Orange
    (238, 130, 238), # Violet
    (0, 215, 255),   # Gold
    (255, 191, 0),   # Deep Sky Blue
]


def draw_detections_on_frame(
    frame: np.ndarray,
    detections: List[DetectionResult],
) -> np.ndarray:
    """Draw bounding boxes and class/confidence labels for raw detections."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return frame

    annotated = frame.copy()
    h, w = annotated.shape[:2]

    for det in detections:
        x1, y1, x2, y2 = det.bbox
        x1, y1 = max(0, min(w - 1, x1)), max(0, min(h - 1, y1))
        x2, y2 = max(0, min(w - 1, x2)), max(0, min(h - 1, y2))

        if x2 <= x1 or y2 <= y1:
            continue

        color = CLASS_COLORS.get(det.object_type.lower(), CLASS_COLORS["default"])
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness=2, lineType=cv2.LINE_AA)

        conf_pct = int(round(det.confidence * 100))
        track_str = f"#{det.track_id} " if det.track_id is not None else ""
        label = f"{det.object_type.upper()} {track_str}{conf_pct}%"

        _draw_label_tag(annotated, label, (x1, y1), color, w, h)

    return annotated


def draw_zones_on_frame(
    frame: np.ndarray,
    zones: List[ZoneDefinition],
) -> np.ndarray:
    """Render virtual fence zones (polygons with alpha fill & lines with direction arrows)."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0 or not zones:
        return frame

    annotated = frame.copy()
    h, w = annotated.shape[:2]
    overlay = annotated.copy()

    for idx, zone in enumerate(zones):
        if not zone.enabled or not zone.points:
            continue

        color = ZONE_COLORS[idx % len(ZONE_COLORS)]

        if zone.zone_type == ZoneType.POLYGON.value and len(zone.points) >= 3:
            pts = np.array(zone.points, np.int32).reshape((-1, 1, 2))
            # Semi-transparent fill
            cv2.fillPoly(overlay, [pts], color)
            # Solid perimeter border
            cv2.polylines(annotated, [pts], isClosed=True, color=color, thickness=2, lineType=cv2.LINE_AA)

            # Zone label badge at first point
            lx, ly = int(zone.points[0][0]), int(zone.points[0][1])
            _draw_label_tag(annotated, f"ZONE: {zone.name.upper()}", (lx, ly), color, w, h)

        elif zone.zone_type == ZoneType.LINE.value and len(zone.points) >= 2:
            p1 = (int(zone.points[0][0]), int(zone.points[0][1]))
            p2 = (int(zone.points[1][0]), int(zone.points[1][1]))

            # Draw thick fence line
            cv2.line(annotated, p1, p2, color, thickness=3, lineType=cv2.LINE_AA)

            # Draw directional arrow indicator if direction is set
            mid_x = int((p1[0] + p2[0]) / 2)
            mid_y = int((p1[1] + p2[1]) / 2)

            # Line endpoints anchor circles
            cv2.circle(annotated, p1, 5, (255, 255, 255), -1, lineType=cv2.LINE_AA)
            cv2.circle(annotated, p1, 3, color, -1, lineType=cv2.LINE_AA)
            cv2.circle(annotated, p2, 5, (255, 255, 255), -1, lineType=cv2.LINE_AA)
            cv2.circle(annotated, p2, 3, color, -1, lineType=cv2.LINE_AA)

            dir_str = f" [{zone.direction}]" if zone.direction != "ANY" else ""
            _draw_label_tag(annotated, f"LINE: {zone.name.upper()}{dir_str}", (mid_x, mid_y), color, w, h)

    # Blend alpha polygon overlay
    cv2.addWeighted(overlay, 0.20, annotated, 0.80, 0, annotated)
    return annotated


def draw_tracking_on_frame(
    frame: np.ndarray,
    tracks: List[TrackResult],
    zones: Optional[List[ZoneDefinition]] = None,
    intrusion_track_ids: Optional[Set[int]] = None,
    show_trajectory: bool = True,
) -> np.ndarray:
    """Draw bounding boxes, persistent Track IDs, trajectory trails, zones, and intrusion alerts.

    Args:
        frame: BGR numpy image array.
        tracks: List of active TrackResult objects.
        zones: Optional list of active ZoneDefinitions to draw.
        intrusion_track_ids: Optional set of track IDs currently triggering an intrusion alert.
        show_trajectory: Whether to render historical center trajectory lines.

    Returns:
        Annotated BGR numpy image.
    """
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return frame

    # 1. First render zones in background
    annotated = frame.copy()
    if zones:
        annotated = draw_zones_on_frame(annotated, zones)

    h, w = annotated.shape[:2]
    intrusions = intrusion_track_ids or set()

    # 2. Render tracks and trajectories
    for track in tracks:
        x1, y1, x2, y2 = track.bbox
        x1, y1 = max(0, min(w - 1, int(round(x1)))), max(0, min(h - 1, int(round(y1))))
        x2, y2 = max(0, min(w - 1, int(round(x2)))), max(0, min(h - 1, int(round(y2))))

        if x2 <= x1 or y2 <= y1:
            continue

        is_intruder = track.track_id in intrusions
        color = CLASS_COLORS["intrusion"] if is_intruder else CLASS_COLORS.get(track.object_type.lower(), CLASS_COLORS["default"])

        # Trajectory trail
        if show_trajectory and len(track.trajectory) > 1:
            pts = track.trajectory
            for i in range(1, len(pts)):
                pt1 = (int(round(pts[i - 1][0])), int(round(pts[i - 1][1])))
                pt2 = (int(round(pts[i][0])), int(round(pts[i][1])))
                thickness = max(1, int(round(1 + 3 * (i / len(pts)))))
                cv2.line(annotated, pt1, pt2, color, thickness=thickness, lineType=cv2.LINE_AA)

            latest_pt = (int(round(pts[-1][0])), int(round(pts[-1][1])))
            cv2.circle(annotated, latest_pt, 4, (255, 255, 255), -1, lineType=cv2.LINE_AA)
            cv2.circle(annotated, latest_pt, 2, color, -1, lineType=cv2.LINE_AA)

        # Bounding box
        box_thickness = 3 if is_intruder else 2
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness=box_thickness, lineType=cv2.LINE_AA)

        # Label tag
        conf_pct = int(round(track.confidence * 100))
        alert_tag = " [INTRUSION]" if is_intruder else ""
        label = f"{track.object_type.upper()} #{track.track_id} {conf_pct}%{alert_tag}"

        _draw_label_tag(annotated, label, (x1, y1), color, w, h)

    return annotated


def _draw_label_tag(
    img: np.ndarray,
    label: str,
    top_left: Tuple[int, int],
    color: Tuple[int, int, int],
    max_w: int,
    max_h: int,
) -> None:
    """Helper to draw a styled HUD label banner with high contrast text."""
    x1, y1 = int(round(top_left[0])), int(round(top_left[1]))
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.45
    font_thickness = 1
    (text_w, text_h), baseline = cv2.getTextSize(label, font, font_scale, font_thickness)

    label_y1 = max(0, int(y1 - text_h - 8))
    label_y2 = int(y1 if y1 - text_h - 8 >= 0 else y1 + text_h + 8)
    label_x2 = min(int(max_w), int(x1 + text_w + 10))

    cv2.rectangle(img, (int(x1), int(label_y1)), (int(label_x2), int(label_y2)), color, -1)
    cv2.putText(
        img,
        label,
        (int(x1 + 5), int(label_y2 - 5)),
        font,
        font_scale,
        (0, 0, 0),
        font_thickness,
        lineType=cv2.LINE_AA,
    )
