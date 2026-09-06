"""License Plate Localization / Candidate Detection Module (Phase 9 ANPR).

Extracts candidate license plate regions from detected vehicles using edge analysis,
morphological closure, and aspect-ratio geometric filtering.
"""

import logging
from typing import List, Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class CandidatePlate:
    """Represents a localized license plate candidate within a vehicle."""

    def __init__(
        self,
        crop: np.ndarray,
        bbox: List[int],  # [x1, y1, x2, y2] in original frame coordinates
        confidence: float = 0.5,
    ):
        self.crop = crop
        self.bbox = bbox
        self.confidence = confidence


class PlateDetector:
    """Detects and crops license plates from vehicle regions."""

    # License plates typically have aspect ratios (width / height) between 2.0 and 6.0
    MIN_ASPECT_RATIO = 1.8
    MAX_ASPECT_RATIO = 6.5
    MIN_PLATE_AREA = 500  # pixels
    MAX_PLATE_AREA_RATIO = 0.35  # max 35% of vehicle crop area

    def __init__(
        self,
        min_aspect_ratio: float = MIN_ASPECT_RATIO,
        max_aspect_ratio: float = MAX_ASPECT_RATIO,
    ):
        self.min_aspect_ratio = min_aspect_ratio
        self.max_aspect_ratio = max_aspect_ratio

    @staticmethod
    def check_crop_quality(
        crop: np.ndarray,
        min_width: int = 60,
        min_height: int = 18,
        min_area: int = 1200,
        min_sharpness: float = 25.0,
        min_contrast: float = 14.0,
    ) -> Tuple[bool, str]:
        """Validate candidate crop quality before passing to expensive OCR.

        Rejects crops that are too small, blurry, low-contrast, or empty.
        """
        if crop is None or not isinstance(crop, np.ndarray) or crop.size == 0:
            return False, "EMPTY_CROP"

        h, w = crop.shape[:2]
        if w < min_width or h < min_height or (w * h) < min_area:
            return False, f"INSUFFICIENT_DIMENSIONS_{w}x{h}"

        aspect_ratio = float(w) / max(1, h)
        if aspect_ratio < 1.8 or aspect_ratio > 6.5:
            return False, f"INVALID_ASPECT_RATIO_{aspect_ratio:.2f}"

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if len(crop.shape) == 3 else crop

        # Sharpness check via Laplacian variance
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if laplacian_var < min_sharpness:
            return False, f"LOW_SHARPNESS_{laplacian_var:.1f}"

        # Contrast check via pixel standard deviation
        contrast_std = float(gray.std())
        if contrast_std < min_contrast:
            return False, f"LOW_CONTRAST_{contrast_std:.1f}"

        return True, "OK"

    def detect_plates_in_vehicle(
        self,
        frame: np.ndarray,
        vehicle_bbox: List[int],  # [vx1, vy1, vx2, vy2]
    ) -> List[CandidatePlate]:
        """Detect candidate license plates inside a vehicle bounding box."""
        h, w = frame.shape[:2]
        vx1, vy1, vx2, vy2 = vehicle_bbox
        vx1 = max(0, min(w - 1, vx1))
        vy1 = max(0, min(h - 1, vy1))
        vx2 = max(vx1 + 1, min(w, vx2))
        vy2 = max(vy1 + 1, min(h, vy2))

        vw = vx2 - vx1
        vh = vy2 - vy1
        if vw < 60 or vh < 40:
            return []

        vehicle_crop = frame[vy1:vy2, vx1:vx2]

        # In typical surveillance perspectives, plates are mounted in the lower 60% of the vehicle
        bumper_y_start = int(vh * 0.40)
        bumper_crop = vehicle_crop[bumper_y_start:vh, 0:vw]
        bw, bh = bumper_crop.shape[1], bumper_crop.shape[0]
        if bw < 40 or bh < 25:
            bumper_crop = vehicle_crop
            bumper_y_start = 0
            bw, bh = vw, vh

        candidates = self._find_plate_contours(bumper_crop, vx1, vy1 + bumper_y_start, vw * vh)
        # Quality filter: only return candidates that pass the quality gate
        qualified = []
        for cand in candidates:
            ok, reason = self.check_crop_quality(cand.crop)
            if ok:
                qualified.append(cand)
            else:
                logger.debug("Candidate plate rejected by quality gate: %s", reason)

        return qualified

    def _find_plate_contours(
        self,
        img: np.ndarray,
        offset_x: int,
        offset_y: int,
        vehicle_area: int,
    ) -> List[CandidatePlate]:
        """Apply morphological gradient and contour filtering to locate rectangular plate candidate."""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img

        # Bilateral filter removes noise while keeping edges sharp
        blurred = cv2.bilateralFilter(gray, 9, 75, 75)

        # Sobel edge detection along horizontal gradient (vertical edges of letters)
        sobel = cv2.Sobel(blurred, cv2.CV_8U, 1, 0, ksize=3)

        # Otsu thresholding
        _, thresh = cv2.threshold(sobel, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Morphological closing with rectangular kernel to connect characters into a plate block
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 3))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        # Find contours
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        candidates: List[CandidatePlate] = []
        for cnt in contours:
            x, y, w_cnt, h_cnt = cv2.boundingRect(cnt)
            area = w_cnt * h_cnt
            if area < self.MIN_PLATE_AREA or area > (vehicle_area * self.MAX_PLATE_AREA_RATIO):
                continue

            aspect_ratio = float(w_cnt) / max(1, h_cnt)
            if 1.5 <= aspect_ratio <= 8.0:
                # Add margin around plate to capture complete letter strokes and plate boundary
                pad_x = max(6, int(w_cnt * 0.08))
                pad_y = max(4, int(h_cnt * 0.25))
                crop_y1 = max(0, y - pad_y)
                crop_y2 = min(img.shape[0], y + h_cnt + pad_y)
                crop_x1 = max(0, x - pad_x)
                crop_x2 = min(img.shape[1], x + w_cnt + pad_x)

                plate_crop = img[crop_y1:crop_y2, crop_x1:crop_x2]
                if plate_crop.size > 0:
                    abs_bbox = [
                        offset_x + crop_x1,
                        offset_y + crop_y1,
                        offset_x + crop_x2,
                        offset_y + crop_y2,
                    ]
                    # Score based on how close aspect ratio is to common standard 3.8
                    score = max(0.4, 1.0 - abs(aspect_ratio - 3.8) / 4.0)
                    candidates.append(CandidatePlate(crop=plate_crop, bbox=abs_bbox, confidence=round(score, 2)))

        # Sort candidate plates by score descending
        candidates.sort(key=lambda c: c.confidence, reverse=True)
        return candidates[:3]
