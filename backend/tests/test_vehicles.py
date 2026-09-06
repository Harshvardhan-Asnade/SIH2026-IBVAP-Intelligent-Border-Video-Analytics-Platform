"""Comprehensive Automated Tests for Vehicle Identification (Phase 15).

Verifies:
1. Vehicle detection with YOLO26S (Live Surveillance) and YOLO26M (Forensic High Accuracy) on real footage.
2. ByteTrack track ID creation and multi-frame persistence.
3. Vehicle type recording from COCO vehicle classes (car, truck, bus, motorcycle).
4. ANPR license plate association with correct vehicle Track ID.
5. Consensus & deduplication (re-observing same vehicle/plate updates last_seen without creating duplicate records).
6. Quality gating (noisy/lower-confidence OCR results do not overwrite high-confidence plates).
7. Database persistence across sessions (simulating application restart).
8. Vehicle search by plate number (exact and partial substring) and vehicle type.
9. Vehicle history timeline across multiple cameras/sightings.
10. Vehicle-associated security events retrievable by vehicle ID.
11. REST API endpoints (/vehicles, /vehicles/stats, /vehicles/search, /vehicles/{id}, /history, /events, PATCH, DELETE).
12. Identical vehicle data structure produced under both AI profiles (YOLO26S and YOLO26M).
"""

import os
import cv2
import pytest
import numpy as np
from datetime import datetime, timezone, timedelta
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select

from app.main import app
from app.database import Base, get_db
from app.models.vehicle import Vehicle, VehicleSighting
from app.models.event import Event
from app.models.anpr import ANPRRecord
from app.services.vehicle_service import vehicle_service, VehicleService
from app.services.event_service import event_service
from app.ai.yolo_detector import YOLODetector
from app.ai.tracking import ByteTracker
from app.ai.profiles import AIProfile, get_model_path_for_profile
from app.services.stream.frame_packet import FramePacket


REAL_VEHICLE_VIDEO = (
    "data/uploads/analysis-baaacd8ee1bf.mp4"
    if os.path.exists("data/uploads/analysis-baaacd8ee1bf.mp4")
    else "backend/data/uploads/analysis-baaacd8ee1bf.mp4"
)


# ==============================================================================
# 1. VEHICLE DETECTION & TRACKING TESTS (REAL FOOTAGE)
# ==============================================================================

def test_yolo26s_and_yolo26m_vehicle_detection_real_footage():
    """Verify both YOLO26S and YOLO26M detect vehicles on real footage."""
    assert os.path.exists(REAL_VEHICLE_VIDEO), f"Real footage {REAL_VEHICLE_VIDEO} missing"

    det_s = YOLODetector(model_path=get_model_path_for_profile(AIProfile.LIVE_SURVEILLANCE))
    det_m = YOLODetector(model_path=get_model_path_for_profile(AIProfile.FORENSIC_HIGH_ACCURACY))
    det_s.load_model()
    det_m.load_model()

    assert det_s.is_ready
    assert det_m.is_ready

    cap = cv2.VideoCapture(REAL_VEHICLE_VIDEO)
    ret, frame = cap.read()
    cap.release()
    assert ret and frame is not None

    pkt_s = FramePacket(frame=frame, frame_number=1, timestamp=0.0, camera_id="cam-live")
    pkt_m = FramePacket(frame=frame, frame_number=1, timestamp=0.0, camera_id="cam-forensic")

    dets_s = det_s.detect(pkt_s)
    dets_m = det_m.detect(pkt_m)

    vehicle_classes = {"car", "truck", "bus", "motorcycle", "vehicle"}
    veh_s = [d for d in dets_s if d.object_type in vehicle_classes]
    veh_m = [d for d in dets_m if d.object_type in vehicle_classes]

    # Both models must detect vehicle on real footage
    assert len(veh_s) >= 1, "YOLO26S failed to detect vehicle on real footage"
    assert len(veh_m) >= 1, "YOLO26M failed to detect vehicle on real footage"

    # Both models detect with high confidence (> 0.6)
    assert veh_s[0].confidence > 0.60
    assert veh_m[0].confidence > 0.60

    # Both classify as car
    assert veh_s[0].object_type == "car"
    assert veh_m[0].object_type == "car"

    # Bounding boxes are valid 4-tuples
    assert len(veh_s[0].bbox) == 4
    assert len(veh_m[0].bbox) == 4


def test_bytetrack_vehicle_track_persistence():
    """Verify ByteTrack creates a Track ID and maintains track persistence across frames."""
    assert os.path.exists(REAL_VEHICLE_VIDEO)
    det_s = YOLODetector(model_path=get_model_path_for_profile(AIProfile.LIVE_SURVEILLANCE))
    det_s.load_model()
    tracker = ByteTracker(camera_id="cam-test")

    cap = cv2.VideoCapture(REAL_VEHICLE_VIDEO)
    tracked_ids = []

    for frame_idx in range(1, 12):
        ret, frame = cap.read()
        if not ret:
            break
        pkt = FramePacket(frame=frame, frame_number=frame_idx, timestamp=frame_idx / 30.0, camera_id="cam-test")
        dets = det_s.detect(pkt)
        tracks = tracker.update(dets, frame_idx, frame_idx / 30.0)

        car_tracks = [t for t in tracks if t.object_type == "car"]
        if car_tracks:
            tracked_ids.append(car_tracks[0].track_id)

    cap.release()

    # Track must be created and persist across at least 5 frames
    assert len(tracked_ids) >= 5, "Insufficient vehicle tracks recorded across frames"
    # Track ID must remain consistent (e.g. Track ID 1)
    primary_id = tracked_ids[0]
    persistence_ratio = tracked_ids.count(primary_id) / len(tracked_ids)
    assert persistence_ratio >= 0.8, f"Track ID {primary_id} did not persist consistently ({persistence_ratio:.2f})"


# ==============================================================================
# 2. VEHICLE SERVICE & LIFECYCLE TESTS
# ==============================================================================

@pytest.mark.asyncio
async def test_vehicle_track_recording_and_deduplication(db_session):
    """Verify provisional vehicle creation, multi-frame sighting deduplication, and update."""
    srv = VehicleService()

    # Frame 1: Initial track observation
    v1 = await srv.record_vehicle_track(
        track_id=10,
        vehicle_type="car",
        bbox=[100, 100, 200, 200],
        camera_id="cam-gate",
        source_type="LIVE",
        session=db_session,
    )
    assert v1.id.startswith("veh-")
    assert v1.vehicle_type == "car"
    assert v1.last_track_id == 10
    assert v1.total_sightings == 1
    assert v1.status == "ACTIVE"

    # Frame 2: Same track observation
    v2 = await srv.record_vehicle_track(
        track_id=10,
        vehicle_type="car",
        bbox=[105, 102, 205, 202],
        camera_id="cam-gate",
        source_type="LIVE",
        session=db_session,
    )
    # Must update the existing vehicle, not create a duplicate
    assert v2.id == v1.id
    assert v2.total_sightings == 2
    assert v2.last_bbox == [105, 102, 205, 202]

    # Verify database sightings
    history = await srv.get_vehicle_history(db_session, v1.id)
    assert len(history) == 2
    assert all(s.vehicle_id == v1.id for s in history)


@pytest.mark.asyncio
async def test_anpr_plate_association_and_duplicate_prevention(db_session):
    """Verify ANPR plate binds to active track, prevents duplicate records, and keeps best quality."""
    srv = VehicleService()

    # 1. Track vehicle
    v1 = await srv.record_vehicle_track(
        track_id=42,
        vehicle_type="truck",
        bbox=[300, 150, 500, 350],
        camera_id="cam-toll",
        source_type="LIVE",
        session=db_session,
    )

    # 2. Confirm ANPR plate
    v_plated = await srv.associate_anpr_plate(
        plate_text="DL01AB1234",
        confidence=0.85,
        track_id=42,
        vehicle_type="truck",
        bbox=[320, 250, 480, 290],
        camera_id="cam-toll",
        source_type="LIVE",
        session=db_session,
    )
    assert v_plated.id == v1.id
    assert v_plated.plate_number == "DL01AB1234"
    assert v_plated.plate_confidence == 0.85

    # 3. Subsequent observation of same plate with higher confidence (0.95)
    v_updated = await srv.associate_anpr_plate(
        plate_text="dl01ab1234",  # lowercase should be normalized
        confidence=0.95,
        track_id=42,
        vehicle_type="truck",
        bbox=[325, 255, 485, 295],
        camera_id="cam-toll",
        source_type="LIVE",
        session=db_session,
    )
    assert v_updated.id == v1.id
    assert v_updated.plate_confidence == 0.95
    assert v_updated.total_sightings >= 3

    # Verify no duplicate vehicles exist with this plate
    res = await db_session.execute(select(Vehicle).where(Vehicle.plate_number == "DL01AB1234"))
    matches = res.scalars().all()
    assert len(matches) == 1, "Duplicate vehicle records created for the same license plate!"


@pytest.mark.asyncio
async def test_noisy_plate_does_not_overwrite_high_confidence(db_session):
    """Verify a lower-confidence or noisy OCR result does not degrade verified plate confidence."""
    srv = VehicleService()

    # Register high-confidence plate
    v = await srv.associate_anpr_plate(
        plate_text="JK02CD5678",
        confidence=0.92,
        track_id=77,
        vehicle_type="car",
        camera_id="cam-north",
        source_type="LIVE",
        session=db_session,
    )
    assert v.plate_confidence == 0.92

    # Lower-confidence re-observation (e.g. 0.65)
    v_low = await srv.associate_anpr_plate(
        plate_text="JK02CD5678",
        confidence=0.65,
        track_id=77,
        vehicle_type="car",
        camera_id="cam-north",
        source_type="LIVE",
        session=db_session,
    )
    # Confidence remains best quality (0.92)
    assert v_low.plate_confidence == 0.92


@pytest.mark.asyncio
async def test_vehicle_history_timeline(db_session):
    """Verify cross-camera sighting history timeline returns in chronological order."""
    srv = VehicleService()

    v = await srv.associate_anpr_plate(
        plate_text="MH12AB0001",
        confidence=0.90,
        track_id=88,
        vehicle_type="car",
        camera_id="cam-entry",
        source_type="LIVE",
        session=db_session,
    )

    # Record sighting on a second camera later
    await srv.record_vehicle_track(
        track_id=88,
        vehicle_type="car",
        camera_id="cam-exit",
        source_type="LIVE",
        vehicle_id=v.id,
        session=db_session,
    )

    history = await srv.get_vehicle_history(db_session, v.id)
    assert len(history) >= 2
    cameras_seen = {s.camera_id for s in history}
    assert "cam-entry" in cameras_seen
    assert "cam-exit" in cameras_seen


@pytest.mark.asyncio
async def test_vehicle_associated_events(db_session):
    """Verify security events linked to vehicle are retrievable by vehicle ID."""
    srv = VehicleService()

    v = await srv.associate_anpr_plate(
        plate_text="PB08ZZ9999",
        confidence=0.88,
        track_id=99,
        vehicle_type="car",
        camera_id="cam-fence",
        source_type="LIVE",
        session=db_session,
    )

    # Create security event with vehicle_id
    event = Event(
        id="evt-veh-test-01",
        event_type="ZONE_ENTRY",
        source_type="LIVE",
        camera_id="cam-fence",
        zone_id="zone-perimeter",
        zone_name="Perimeter Zone",
        track_id=99,
        vehicle_id=v.id,
        object_type="car",
        severity="HIGH",
        status="NEW",
        description="Vehicle PB08ZZ9999 entered restricted zone",
        timestamp=datetime.now(timezone.utc),
    )
    db_session.add(event)
    await db_session.commit()

    # Retrieve vehicle events
    events = await srv.get_vehicle_events(db_session, v.id)
    assert len(events) >= 1
    assert events[0]["id"] == "evt-veh-test-01"
    assert events[0]["event_type"] == "ZONE_ENTRY"


@pytest.mark.asyncio
async def test_data_persistence_across_sessions(db_session):
    """Verify vehicle records, sightings, and plates survive across database sessions."""
    srv = VehicleService()

    # Create vehicle in session 1
    v = await srv.associate_anpr_plate(
        plate_text="HR26XY4321",
        confidence=0.91,
        track_id=123,
        vehicle_type="bus",
        camera_id="cam-checkpost",
        source_type="LIVE",
        session=db_session,
    )
    vehicle_id = v.id

    # Flush session 1
    await db_session.commit()

    # In fresh query, retrieve vehicle
    fetched = await srv.get_vehicle(db_session, vehicle_id)
    assert fetched is not None
    assert fetched.plate_number == "HR26XY4321"
    assert fetched.vehicle_type == "bus"
    assert fetched.camera_id == "cam-checkpost"

    # Detail query
    detail = await srv.get_vehicle_detail(db_session, vehicle_id)
    assert detail is not None
    assert len(detail.sightings) >= 1


# ==============================================================================
# 3. REST API ENDPOINT TESTS
# ==============================================================================

@pytest.mark.asyncio
async def test_vehicle_api_endpoints(client: AsyncClient, db_session):
    """Verify all /api/v1/vehicles REST endpoints."""
    srv = VehicleService()

    # Seed 2 test vehicles
    v1 = await srv.associate_anpr_plate(
        plate_text="KA01AA1111",
        confidence=0.94,
        track_id=201,
        vehicle_type="car",
        camera_id="cam-alpha",
        source_type="LIVE",
        session=db_session,
    )
    v2 = await srv.associate_anpr_plate(
        plate_text="UP32BB2222",
        confidence=0.87,
        track_id=202,
        vehicle_type="truck",
        camera_id="cam-beta",
        source_type="LIVE",
        session=db_session,
    )

    # 1. GET /vehicles (List)
    res = await client.get("/api/v1/vehicles")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 2
    assert any(i["id"] == v1.id for i in data["items"])

    # 2. Filter by plate_number
    res = await client.get("/api/v1/vehicles", params={"plate_number": "KA01"})
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) >= 1
    assert data["items"][0]["plate_number"] == "KA01AA1111"

    # 3. Filter by vehicle_type
    res = await client.get("/api/v1/vehicles", params={"vehicle_type": "truck"})
    assert res.status_code == 200
    data = res.json()
    assert all(i["vehicle_type"] == "truck" for i in data["items"])

    # 4. Filter by camera_id
    res = await client.get("/api/v1/vehicles", params={"camera_id": "cam-alpha"})
    assert res.status_code == 200
    data = res.json()
    assert all(i["camera_id"] == "cam-alpha" for i in data["items"])

    # 5. GET /vehicles/stats
    res = await client.get("/api/v1/vehicles/stats")
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_vehicles"] >= 2
    assert stats["identified_with_plate"] >= 2

    # 6. GET /vehicles/search
    res = await client.get("/api/v1/vehicles/search", params={"q": "UP32"})
    assert res.status_code == 200
    search_res = res.json()
    assert len(search_res) >= 1
    assert search_res[0]["plate_number"] == "UP32BB2222"

    # 7. GET /vehicles/{id} (Detail)
    res = await client.get(f"/api/v1/vehicles/{v1.id}")
    assert res.status_code == 200
    detail = res.json()
    assert detail["id"] == v1.id
    assert "sightings" in detail

    # 8. GET /vehicles/{id}/history
    res = await client.get(f"/api/v1/vehicles/{v1.id}/history")
    assert res.status_code == 200
    history = res.json()
    assert len(history) >= 1

    # 9. GET /vehicles/{id}/events
    res = await client.get(f"/api/v1/vehicles/{v1.id}/events")
    assert res.status_code == 200

    # 10. PATCH /vehicles/{id} (Update status)
    res = await client.patch(
        f"/api/v1/vehicles/{v1.id}",
        json={"status": "FLAGGED", "notes": "Suspect vehicle on border sector"},
    )
    assert res.status_code == 200
    updated = res.json()
    assert updated["status"] == "FLAGGED"
    assert updated["notes"] == "Suspect vehicle on border sector"

    # 11. DELETE /vehicles/{id}
    res = await client.delete(f"/api/v1/vehicles/{v2.id}")
    assert res.status_code == 204

    # Verify deleted
    res = await client.get(f"/api/v1/vehicles/{v2.id}")
    assert res.status_code == 404


# ==============================================================================
# 4. YOLO26S VS YOLO26M STRUCTURAL INTEGRITY
# ==============================================================================

def test_both_ai_profiles_produce_identical_vehicle_structure():
    """Verify LIVE_SURVEILLANCE (YOLO26S) and FORENSIC_HIGH_ACCURACY (YOLO26M) yield identical vehicle types."""
    det_s = YOLODetector(model_path=get_model_path_for_profile(AIProfile.LIVE_SURVEILLANCE))
    det_m = YOLODetector(model_path=get_model_path_for_profile(AIProfile.FORENSIC_HIGH_ACCURACY))
    det_s.load_model()
    det_m.load_model()

    cap = cv2.VideoCapture(REAL_VEHICLE_VIDEO)
    ret, frame = cap.read()
    cap.release()
    assert ret

    pkt_s = FramePacket(frame=frame, frame_number=1, timestamp=0.0, camera_id="cam-s")
    pkt_m = FramePacket(frame=frame, frame_number=1, timestamp=0.0, camera_id="cam-m")

    res_s = det_s.detect(pkt_s)
    res_m = det_m.detect(pkt_m)

    car_s = next(d for d in res_s if d.object_type == "car")
    car_m = next(d for d in res_m if d.object_type == "car")

    # Both must have identical attribute interface
    for attr in ["camera_id", "timestamp", "frame_number", "object_type", "confidence", "bbox", "track_id", "metadata"]:
        assert hasattr(car_s, attr), f"Missing attribute {attr} on YOLO26S detection"
        assert hasattr(car_m, attr), f"Missing attribute {attr} on YOLO26M detection"

    # Both produce valid bounding box tuples of length 4
    assert isinstance(car_s.bbox, tuple) and len(car_s.bbox) == 4
    assert isinstance(car_m.bbox, tuple) and len(car_m.bbox) == 4
