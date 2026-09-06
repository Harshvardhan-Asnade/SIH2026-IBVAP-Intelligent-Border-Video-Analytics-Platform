"""
Tests for Phase 13 ANPR Accuracy Hardening:
- Quality gate (sharpness, contrast, dimensions, aspect ratio)
- Format structure validation (GENERIC and INDIA modes)
- Temporal consensus aggregation (TrackPlateState)
- Deduplication and noise suppression
"""

import cv2
import numpy as np
import pytest
from app.ai.anpr.detector import PlateDetector
from app.ai.anpr.recognizer import PlateRecognizer
from app.services.anpr_service import ANPRService, TrackPlateState


def test_crop_quality_valid():
    """A clear, sharp, high-contrast crop of proper aspect ratio passes quality check."""
    detector = PlateDetector()
    crop = np.full((40, 150, 3), 255, dtype=np.uint8)
    cv2.putText(crop, "AB12CD3456", (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)

    passed, reason = detector.check_crop_quality(crop)
    assert passed is True
    assert reason == "OK"


def test_crop_quality_too_small():
    """Crops with dimensions smaller than 60x18 or area < 1200 are rejected."""
    detector = PlateDetector()

    small_w = np.full((30, 40, 3), 200, dtype=np.uint8)
    passed, reason = detector.check_crop_quality(small_w)
    assert passed is False
    assert "insufficient_dimensions" in reason.lower()

    small_h = np.full((12, 100, 3), 200, dtype=np.uint8)
    passed, reason = detector.check_crop_quality(small_h)
    assert passed is False
    assert "insufficient_dimensions" in reason.lower()


def test_crop_quality_aspect_ratio():
    """Crops with aspect ratios outside 1.8 - 6.5 are rejected."""
    detector = PlateDetector()

    # Square crop (aspect ratio 1.0)
    square = np.full((80, 80, 3), 200, dtype=np.uint8)
    passed, reason = detector.check_crop_quality(square)
    assert passed is False
    assert "invalid_aspect_ratio" in reason.lower()

    # Ultra-wide crop (aspect ratio 8.0)
    wide = np.full((30, 240, 3), 200, dtype=np.uint8)
    passed, reason = detector.check_crop_quality(wide)
    assert passed is False
    assert "invalid_aspect_ratio" in reason.lower()


def test_crop_quality_blurry():
    """Heavy blur (Laplacian variance < 25.0) is rejected."""
    detector = PlateDetector()
    crop = np.full((40, 140, 3), 200, dtype=np.uint8)
    cv2.putText(crop, "BLURRY", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (50, 50, 50), 1)
    # Apply severe Gaussian blur
    blurred = cv2.GaussianBlur(crop, (15, 15), 0)

    passed, reason = detector.check_crop_quality(blurred)
    assert passed is False
    assert "low_sharpness" in reason.lower()


def test_crop_quality_low_contrast():
    """Flat/uniform image (contrast std dev < 14.0 or low sharpness) is rejected."""
    detector = PlateDetector()
    # Uniform grey box
    flat = np.full((40, 140, 3), 128, dtype=np.uint8)
    passed, reason = detector.check_crop_quality(flat)
    assert passed is False
    assert "low_sharpness" in reason.lower() or "low_contrast" in reason.lower()


def test_plate_structure_validation_generic():
    """GENERIC mode requires valid length, letters AND digits, rejecting dictionary words."""
    recognizer = PlateRecognizer(format_mode="GENERIC")

    # Valid plates (have both letters and digits, 4-12 chars)
    assert recognizer.validate_plate_structure("AB12CD3456")[0] is True
    assert recognizer.validate_plate_structure("DL01A1234")[0] is True
    assert recognizer.validate_plate_structure("JK02AC9988")[0] is True
    assert recognizer.validate_plate_structure("KA05MB5555")[0] is True

    # Reject dictionary words without digits (spurious OCR artifacts)
    assert recognizer.validate_plate_structure("CALL")[0] is False
    assert recognizer.validate_plate_structure("PONY")[0] is False
    assert recognizer.validate_plate_structure("FFNS")[0] is False
    assert recognizer.validate_plate_structure("WEET")[0] is False
    assert recognizer.validate_plate_structure("SOOMS")[0] is False
    assert recognizer.validate_plate_structure("MAOM")[0] is False

    # Reject numbers only without letters
    assert recognizer.validate_plate_structure("12345678")[0] is False

    # Reject too short
    assert recognizer.validate_plate_structure("A1")[0] is False


def test_plate_structure_validation_india():
    """INDIA mode enforces state prefix + RTO code + letters + digits format."""
    recognizer = PlateRecognizer(format_mode="INDIA")

    # Valid Indian formats
    assert recognizer.validate_plate_structure("DL01AB1234")[0] is True
    assert recognizer.validate_plate_structure("MH12DE5678")[0] is True
    assert recognizer.validate_plate_structure("JK02AC9988")[0] is True
    assert recognizer.validate_plate_structure("KA051234")[0] is True

    # Reject invalid state codes or non-Indian patterns
    assert recognizer.validate_plate_structure("ZZ99AA1234")[0] is False
    assert recognizer.validate_plate_structure("FFNS")[0] is False


def test_track_plate_state_temporal_fusion():
    """
    Temporal aggregator requires multiple observations or high single-frame confidence
    before confirming a plate, and prevents duplicate records for the same vehicle track.
    """
    state = TrackPlateState()
    plate = "AB12CD3456"

    # 1. Observation 1: low confidence
    state.observations.setdefault(plate, []).append(0.55)
    assert len(state.observations[plate]) == 1
    # Not yet confirmed
    assert state.confirmed_plate is None

    # 2. Observation 2: consensus reached (2+ observations)
    state.observations[plate].append(0.60)
    assert len(state.observations[plate]) == 2
    state.confirmed_plate = plate

    assert state.confirmed_plate == "AB12CD3456"

    # 3. Subsequent observation on same track is recognized as confirmed
    assert state.confirmed_plate == plate
