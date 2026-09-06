"""Face Detection and Localization Module (Phase 10).

Isolates head and facial features from person bounding boxes or portrait images.
"""

import logging
from typing import Optional, List, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class DetectedFace:
    """Represents a localized face candidate."""

    def __init__(
        self,
        crop: np.ndarray,
        bbox: List[int],  # [x1, y1, x2, y2] in original image coordinates
        confidence: float = 0.8,
    ):
        self.crop = crop
        self.bbox = bbox
        self.confidence = confidence


class FaceDetector:
    """Extracts head and face crops from full frames or person bounding boxes."""

    MIN_FACE_SIZE = 24  # pixels

    def extract_face_from_person(
        self,
        frame: np.ndarray,
        person_bbox: List[int],  # [px1, py1, px2, py2]
    ) -> Optional[DetectedFace]:
        """Extract head/face region from a detected person bounding box."""
        h, w = frame.shape[:2]
        px1, py1, px2, py2 = person_bbox
        px1 = max(0, min(w - 1, px1))
        py1 = max(0, min(h - 1, py1))
        px2 = max(px1 + 1, min(w, px2))
        py2 = max(py1 + 1, min(h, py2))

        pw = px2 - px1
        ph = py2 - py1

        if pw < self.MIN_FACE_SIZE or ph < self.MIN_FACE_SIZE:
            return None

        # The head/face region in upright human pose occupies the top 20% - 35% height and central 65% width
        head_h = max(self.MIN_FACE_SIZE, int(ph * 0.28))
        head_w = max(self.MIN_FACE_SIZE, int(pw * 0.70))

        offset_x = px1 + (pw - head_w) // 2
        fx1 = max(0, offset_x)
        fy1 = py1
        fx2 = min(w, fx1 + head_w)
        fy2 = min(h, fy1 + head_h)

        face_crop = frame[fy1:fy2, fx1:fx2]
        if face_crop.size == 0 or face_crop.shape[0] < 16 or face_crop.shape[1] < 16:
            return None

        return DetectedFace(
            crop=face_crop,
            bbox=[fx1, fy1, fx2, fy2],
            confidence=0.85,
        )

    def validate_enrollment_image(
        self,
        img_bytes: bytes,
    ) -> Tuple[bool, str, Optional[np.ndarray]]:
        """Validate and crop facial region for enrollment from an uploaded image file."""
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None or img.size == 0:
            return False, "Uploaded file is not a valid image format.", None

        h, w = img.shape[:2]
        if h < 80 or w < 80:
            return False, f"Image resolution too small ({w}x{h}). Must be at least 80x80 pixels.", None

        # For an enrollment portrait, use the central region or full square crop
        side = min(h, w)
        start_y = (h - side) // 2
        start_x = (w - side) // 2
        cropped = img[start_y : start_y + side, start_x : start_x + side]

        # Verify image contrast and variance
        gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
        std_dev = np.std(gray)
        if std_dev < 12.0:
            return False, "Image lacks sufficient contrast or facial feature texture.", None

        return True, "Valid face image", cropped
