"""License Plate Text Recognition (OCR) & Normalization Module (Phase 9 ANPR).

Performs image enhancement, OCR extraction, text sanitization, and confidence scoring.
"""

import re
import logging
from typing import Optional, Dict, Any, List, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Try importing pytesseract
try:
    import pytesseract
    from pytesseract import Output
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
    Output = None
    logger.warning("pytesseract is not available; ANPR OCR will operate in fallback mode.")


class PlateRecognitionResult:
    """Encapsulates the result of license plate OCR recognition."""

    def __init__(
        self,
        plate_text: str,
        raw_text: str,
        confidence: float,
        is_valid: bool,
        crop: Optional[np.ndarray] = None,
    ):
        self.plate_text = plate_text
        self.raw_text = raw_text
        self.confidence = confidence
        self.is_valid = is_valid
        self.crop = crop

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plate_text": self.plate_text,
            "raw_text": self.raw_text,
            "confidence": round(self.confidence, 3),
            "is_valid": self.is_valid,
        }


class PlateRecognizer:
    """Extracts and normalizes license plate numbers from candidate plate crops."""

    # Strict standard formats:
    # India: DL01AB1234, MH12DE1433, JK02AC9988, KA051234
    INDIA_PLATE_REGEX = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")
    # Standard general international format: 2-3 letters, 1-4 numbers, or letter-number mix
    STANDARD_PLATE_REGEX = re.compile(r"^[A-Z]{1,3}[0-9]{1,2}[A-Z]{1,3}[0-9]{1,4}$")

    INDIAN_STATE_CODES = {
        "AN", "AP", "AR", "AS", "BR", "CG", "CH", "DD", "DL", "DN",
        "GA", "GJ", "HP", "HR", "JH", "JK", "KA", "KL", "LA", "LD",
        "MH", "ML", "MN", "MP", "MZ", "NL", "OD", "OR", "PB", "PY",
        "RJ", "SK", "TN", "TR", "TS", "UK", "UP", "WB",
    }

    def __init__(self, tesseract_cmd: Optional[str] = None, format_mode: Optional[str] = None):
        if tesseract_cmd and PYTESSERACT_AVAILABLE:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        from app.config import settings
        self.format_mode = (format_mode or getattr(settings, "anpr_format_mode", "GENERIC")).upper()

    def validate_plate_structure(self, text: str) -> Tuple[bool, float]:
        """Validate plate string against configured format mode.

        Returns (is_valid, pattern_bonus). Rejects text without proper alphanumeric balance.
        """
        if not text or len(text) < 4 or len(text) > 12:
            return False, 0.0

        # Discard pure alphabetic words (e.g. FFNS, WEET, CALL, PONY, CAGER)
        letters = re.findall(r"[A-Z]", text)
        digits = re.findall(r"[0-9]", text)

        if not letters or not digits:
            return False, 0.0

        # Must have at least 1 letter and at least 2 digits, or vice versa
        if len(letters) < 1 or len(digits) < 2:
            return False, 0.0

        if self.format_mode == "INDIA":
            if self.INDIA_PLATE_REGEX.match(text) and text[:2] in self.INDIAN_STATE_CODES:
                return True, 0.20
            if self.STANDARD_PLATE_REGEX.match(text) and text[:2] in self.INDIAN_STATE_CODES:
                return True, 0.10
            return False, 0.0

        # GENERIC mode
        if self.STANDARD_PLATE_REGEX.match(text) or self.INDIA_PLATE_REGEX.match(text):
            return True, 0.15

        if len(letters) >= 2 and len(digits) >= 2:
            return True, 0.05

        return False, 0.0

    def preprocess_plate_image(self, img: np.ndarray) -> List[np.ndarray]:
        """Preprocess plate crop to optimize text contrast for OCR. Returns 2 complementary variants."""
        if img is None or img.size == 0:
            return []

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img.copy()

        # Resize to normalized height (80px) preserving aspect ratio
        h, w = gray.shape[:2]
        if h > 0 and w > 0:
            target_h = 80
            target_w = int(w * (target_h / float(h)))
            gray = cv2.resize(gray, (max(target_w, 160), target_h), interpolation=cv2.INTER_CUBIC)

        # CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        denoised = cv2.bilateralFilter(enhanced, 9, 75, 75)

        # Variant 1: Otsu binarization
        _, otsu_bin = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Variant 2: Adaptive Gaussian thresholding
        adapt_bin = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 15, 4
        )

        return [otsu_bin, adapt_bin]

    def recognize(self, plate_crop: np.ndarray) -> Optional[PlateRecognitionResult]:
        """Run OCR on candidate plate crop and return normalized result."""
        if plate_crop is None or plate_crop.size == 0:
            return None

        if not PYTESSERACT_AVAILABLE:
            logger.debug("pytesseract not installed; skipping recognition.")
            return None

        variants = self.preprocess_plate_image(plate_crop)
        if not variants:
            return None

        # Focused OCR configs: single text line or single alphanumeric word (no noisy sparse psm 11)
        configs = [
            "--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
            "--oem 3 --psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
        ]

        best_result: Optional[PlateRecognitionResult] = None
        best_score = -1.0

        for img_variant in variants:
            for config in configs:
                try:
                    data = pytesseract.image_to_data(img_variant, config=config, output_type=Output.DICT)
                    raw_words = []
                    confidences = []

                    n_boxes = len(data["text"])
                    for i in range(n_boxes):
                        txt = data["text"][i].strip()
                        conf = float(data["conf"][i])
                        if txt and conf > 0:
                            raw_words.append(txt)
                            confidences.append(conf)

                    if not raw_words:
                        continue

                    raw_text = " ".join(raw_words)
                    normalized_text = self._normalize_plate_text(raw_text)

                    is_valid, bonus = self.validate_plate_structure(normalized_text)
                    if not is_valid:
                        # Reject structurally invalid words (e.g. pure letters or pure digits)
                        continue

                    avg_conf = (sum(confidences) / len(confidences)) / 100.0 if confidences else 0.4
                    final_conf = min(0.99, max(0.1, avg_conf + bonus))

                    if final_conf > best_score:
                        best_score = final_conf
                        best_result = PlateRecognitionResult(
                            plate_text=normalized_text,
                            raw_text=raw_text,
                            confidence=final_conf,
                            is_valid=is_valid,
                            crop=plate_crop,
                        )
                except Exception as e:
                    logger.debug("Tesseract execution attempt error with config '%s': %s", config, e)

        return best_result

    def _normalize_plate_text(self, text: str) -> str:
        """Sanitize text: uppercase, strip formatting/hyphens, and apply standard plate disambiguation."""
        # Strip all whitespace, hyphens, and non-alphanumeric characters
        cleaned = re.sub(r"[^A-Z0-9]", "", text.upper())

        # Disambiguation heuristic for standard 9-10 char license formats (e.g. DL01AB1234)
        if len(cleaned) in (9, 10):
            chars = list(cleaned)
            # Position 0-1 are State Code (Letters)
            for i in [0, 1]:
                if chars[i] == "0":
                    chars[i] = "O"
                elif chars[i] == "1":
                    chars[i] = "I"
                elif chars[i] == "8":
                    chars[i] = "B"

            # Position 2-3 are District Code (Digits)
            for i in [2, 3]:
                if chars[i] in {"O", "D", "Q"}:
                    chars[i] = "0"
                elif chars[i] in {"I", "L"}:
                    chars[i] = "1"
                elif chars[i] == "Z":
                    chars[i] = "2"
                elif chars[i] == "S":
                    chars[i] = "5"
                elif chars[i] == "B":
                    chars[i] = "8"

            # Position -4 to end are Registration Digits
            for i in range(len(chars) - 4, len(chars)):
                if chars[i] in {"O", "D", "Q"}:
                    chars[i] = "0"
                elif chars[i] in {"I", "L"}:
                    chars[i] = "1"
                elif chars[i] == "Z":
                    chars[i] = "2"
                elif chars[i] == "S":
                    chars[i] = "5"
                elif chars[i] == "B":
                    chars[i] = "8"

            cleaned = "".join(chars)

        return cleaned
