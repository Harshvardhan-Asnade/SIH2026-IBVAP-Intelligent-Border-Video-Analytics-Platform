"""Comprehensive Automated Tests for Phase 9 - ANPR (License Plate Recognition)."""

import pytest
import numpy as np
import cv2
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.ai.anpr.detector import PlateDetector
from app.ai.anpr.recognizer import PlateRecognizer
from app.services.anpr_service import anpr_service
from app.database import AsyncSessionLocal
from app.models.anpr import ANPRRecord


@pytest.fixture
def synthetic_plate_frame():
    """Generates a synthetic frame containing a vehicle with a readable license plate."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[100:400, 150:500] = (80, 80, 90)  # Vehicle body

    plate_x1, plate_y1, plate_x2, plate_y2 = 250, 310, 410, 355
    cv2.rectangle(frame, (plate_x1, plate_y1), (plate_x2, plate_y2), (245, 245, 245), -1)
    cv2.rectangle(frame, (plate_x1, plate_y1), (plate_x2, plate_y2), (10, 10, 10), 2)
    cv2.putText(frame, "DL01AB1234", (plate_x1 + 10, plate_y1 + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 0), 2)
    return frame, [150, 100, 500, 400]


def test_plate_detector(synthetic_plate_frame):
    """Verify PlateDetector detects candidate plates with aspect ratio filtering."""
    frame, bbox = synthetic_plate_frame
    detector = PlateDetector()
    candidates = detector.detect_plates_in_vehicle(frame, bbox)

    assert len(candidates) > 0
    best_cand = candidates[0]
    assert best_cand.crop.size > 0
    assert len(best_cand.bbox) == 4
    # Bounding box should fall inside the vehicle region
    assert best_cand.bbox[0] >= bbox[0] and best_cand.bbox[2] <= bbox[2]


def test_plate_detector_empty():
    """Verify PlateDetector handles empty or degenerate boxes safely."""
    detector = PlateDetector()
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    assert detector.detect_plates_in_vehicle(frame, [0, 0, 5, 5]) == []


def test_plate_recognizer_normalization():
    """Verify PlateRecognizer normalizes noise and performs character disambiguation."""
    recognizer = PlateRecognizer()

    # Whitespace and noise removal
    assert recognizer._normalize_plate_text("  dl-01 ab 1234  ") == "DL01AB1234"

    # Disambiguation heuristic: O->0 in digits and 0->O in state code
    assert recognizer._normalize_plate_text("DLO1AB1234") == "DL01AB1234"
    assert recognizer._normalize_plate_text("0L01AB1234") == "OL01AB1234"


def test_plate_recognizer_ocr(synthetic_plate_frame):
    """Verify PlateRecognizer successfully reads the synthetic license plate."""
    frame, bbox = synthetic_plate_frame
    detector = PlateDetector()
    recognizer = PlateRecognizer()

    candidates = detector.detect_plates_in_vehicle(frame, bbox)
    assert len(candidates) > 0

    res = recognizer.recognize(candidates[0].crop)
    assert res is not None
    assert "DL01AB1234" in res.plate_text or "1234" in res.plate_text
    assert res.confidence > 0.4
    assert res.is_valid is True


@pytest.mark.asyncio
async def test_anpr_service_crud(db_session):
    """Verify ANPRService database creation, querying, stats, and deletion."""
    test_id = "anpr-test01"
    session = db_session
    # Create
    record = await anpr_service.create_record(
        record_id=test_id,
        source_type="LIVE",
        camera_id=None,
        analysis_id=None,
        vehicle_track_id=101,
        vehicle_type="car",
        plate_text="JK02AB9999",
        raw_text="JKO2AB9999",
        confidence=0.88,
        bbox=[100, 150, 250, 200],
        crop_path=None,
        video_timestamp_sec=None,
        session=session,
    )
    assert record.id == test_id
    assert record.plate_text == "JK02AB9999"

    # List
    listed = await anpr_service.list_records(session, plate_text="JK02")
    assert listed.total >= 1
    assert any(r.id == test_id for r in listed.items)

    # Get
    fetched = await anpr_service.get_record(session, test_id)
    assert fetched is not None
    assert fetched.plate_text == "JK02AB9999"

    # Stats
    stats = await anpr_service.get_stats(session)
    assert stats.total_records >= 1
    assert stats.high_confidence_records >= 1

    # Delete
    deleted = await anpr_service.delete_record(session, test_id)
    assert deleted is True

    # Verify gone
    gone = await anpr_service.get_record(session, test_id)
    assert gone is None


@pytest.mark.asyncio
async def test_anpr_api_endpoints(client: AsyncClient, db_session):
    """Verify REST API endpoints for ANPR records and stats."""
    # Seed a test record
    test_id = "anpr-apitest"
    await anpr_service.create_record(
        record_id=test_id,
        source_type="VIDEO_ANALYSIS",
        camera_id=None,
        analysis_id=None,
        vehicle_track_id=42,
        vehicle_type="truck",
        plate_text="MH12CD5555",
        raw_text="MH12CD5555",
        confidence=0.92,
        bbox=[50, 50, 200, 100],
        crop_path=None,
        video_timestamp_sec=12.5,
        session=db_session,
    )

    # 1. GET /api/v1/anpr/records
    res = await client.get("/api/v1/anpr/records?plate_text=MH12")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any(r["id"] == test_id for r in data["items"])

    # 2. GET /api/v1/anpr/stats
    stats_res = await client.get("/api/v1/anpr/stats")
    assert stats_res.status_code == 200
    sdata = stats_res.json()
    assert sdata["total_records"] >= 1

    # 3. GET /api/v1/anpr/records/{record_id}
    single_res = await client.get(f"/api/v1/anpr/records/{test_id}")
    assert single_res.status_code == 200
    assert single_res.json()["plate_text"] == "MH12CD5555"

    # 4. DELETE /api/v1/anpr/records/{record_id}
    del_res = await client.delete(f"/api/v1/anpr/records/{test_id}")
    assert del_res.status_code == 204

    # 5. Verify 404
    gone_res = await client.get(f"/api/v1/anpr/records/{test_id}")
    assert gone_res.status_code == 404

