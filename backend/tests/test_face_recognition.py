"""Comprehensive Automated Tests for Phase 10 - Face Detection, Identity Gallery & Face Recognition."""

import io
import pytest
import numpy as np
import cv2
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.ai.face.detector import FaceDetector
from app.ai.face.embedder import FaceEmbedder
from app.services.face_service import face_service
from app.database import AsyncSessionLocal


def create_synthetic_face(seed: int = 1) -> np.ndarray:
    """Generates a synthetic distinct face portrait image."""
    img = np.ones((120, 120, 3), dtype=np.uint8) * 140
    # Facial features based on seed
    offset = seed * 5
    img[25:40, 20 + offset : 45 + offset] = 30  # Left eye
    img[25:40, 75 - offset : 100 - offset] = 30  # Right eye
    img[50:75, 55:65] = 210  # Nose
    img[85:95, 35:85] = 45  # Mouth
    return img


def image_to_jpeg_bytes(img: np.ndarray) -> bytes:
    """Encodes numpy image to JPEG bytes."""
    _, buf = cv2.imencode(".jpg", img)
    return buf.tobytes()


def test_face_detector_and_embedder():
    """Verify face extraction and 128-dimensional embedding generation."""
    detector = FaceDetector()
    embedder = FaceEmbedder()

    # Person frame (640x480) with person box
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    person_bbox = [100, 50, 300, 400]
    face_img = create_synthetic_face(1)
    frame[50:170, 140:260] = face_img

    detected = detector.extract_face_from_person(frame, person_bbox)
    assert detected is not None
    assert detected.crop.size > 0
    assert len(detected.bbox) == 4

    emb1 = embedder.extract_embedding(detected.crop)
    assert len(emb1) == 128

    # Same face with brightness shift
    face_bright = np.clip(detected.crop.astype(np.int32) + 40, 0, 255).astype(np.uint8)
    emb1_bright = embedder.extract_embedding(face_bright)
    sim_same = embedder.compute_similarity(emb1, emb1_bright)
    assert sim_same > 0.85

    # Different face
    face2 = create_synthetic_face(3)
    emb2 = embedder.extract_embedding(face2)
    sim_diff = embedder.compute_similarity(emb1, emb2)
    assert sim_same > sim_diff


def test_validate_enrollment_image():
    """Verify validation of enrollment portrait photos."""
    detector = FaceDetector()

    # Valid image
    valid_face = create_synthetic_face(2)
    valid_bytes = image_to_jpeg_bytes(valid_face)
    valid, msg, crop = detector.validate_enrollment_image(valid_bytes)
    assert valid is True
    assert crop is not None

    # Invalid image (too small)
    tiny = np.zeros((30, 30, 3), dtype=np.uint8)
    tiny_bytes = image_to_jpeg_bytes(tiny)
    valid_t, msg_t, _ = detector.validate_enrollment_image(tiny_bytes)
    assert valid_t is False

    # Corrupt bytes
    valid_c, msg_c, _ = detector.validate_enrollment_image(b"not_an_image")
    assert valid_c is False


@pytest.mark.asyncio
async def test_identity_service_enrollment_and_matching():
    """Verify enrolling identities and matching against gallery."""
    face_a = create_synthetic_face(1)
    face_bytes = image_to_jpeg_bytes(face_a)

    async with AsyncSessionLocal() as session:
        # 1. Enroll
        success, msg, identity = await face_service.enroll_identity(
            session=session,
            display_name="Capt. Vikram Batra",
            category="AUTHORIZED_STAFF",
            external_reference="ARMY-01",
            image_bytes=face_bytes,
            notes="Authorized border patrol officer",
        )
        assert success is True
        assert identity is not None
        identity_id = identity.id

        # 2. Match with same face
        matched_id, matched_name, status, conf = face_service.match_face(face_a)
        assert matched_id == identity_id
        assert matched_name == "Capt. Vikram Batra"
        assert status == "KNOWN"
        assert conf > 0.70

        # 3. Match with totally different face (should be UNKNOWN)
        face_unknown = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        _, u_name, u_status, u_conf = face_service.match_face(face_unknown)
        assert u_status == "UNKNOWN"

        # 4. List identities
        listed = await face_service.list_identities(session)
        assert listed.total >= 1
        assert any(i.id == identity_id for i in listed.items)

        # 5. Update
        updated = await face_service.update_identity(
            session=session,
            identity_id=identity_id,
            display_name="Major Vikram Batra",
            category="OFFICER",
        )
        assert updated is not None
        assert updated.display_name == "Major Vikram Batra"

        # 6. Delete
        deleted = await face_service.delete_identity(session, identity_id)
        assert deleted is True


@pytest.mark.asyncio
async def test_face_recognition_api():
    """Verify REST API for enrollment, identities CRUD, and recognition records."""
    transport = ASGITransport(app=app)
    face_img = create_synthetic_face(2)
    face_bytes = image_to_jpeg_bytes(face_img)

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # 1. POST /api/v1/identities/enroll (multipart)
        files = {"file": ("officer.jpg", face_bytes, "image/jpeg")}
        data = {
            "display_name": "Lieutenant Manoj Kumar",
            "category": "AUTHORIZED_STAFF",
            "external_reference": "BSF-8891",
            "notes": "Gate sentry",
        }
        res = await ac.post("/api/v1/identities/enroll", data=data, files=files)
        assert res.status_code == 201
        created = res.json()
        ident_id = created["id"]
        assert created["display_name"] == "Lieutenant Manoj Kumar"

        # 2. GET /api/v1/identities
        list_res = await ac.get("/api/v1/identities?search=Manoj")
        assert list_res.status_code == 200
        assert list_res.json()["total"] >= 1

        # 3. GET /api/v1/identities/{id}
        get_res = await ac.get(f"/api/v1/identities/{ident_id}")
        assert get_res.status_code == 200
        assert get_res.json()["category"] == "AUTHORIZED_STAFF"

        # 4. PATCH /api/v1/identities/{id}
        patch_res = await ac.patch(f"/api/v1/identities/{ident_id}", json={"active": False})
        assert patch_res.status_code == 200
        assert patch_res.json()["active"] is False

        # 5. GET /api/v1/face-recognition/records
        rec_res = await ac.get("/api/v1/face-recognition/records")
        assert rec_res.status_code == 200
        assert "items" in rec_res.json()

        # 6. GET /api/v1/face-recognition/stats
        stats_res = await ac.get("/api/v1/face-recognition/stats")
        assert stats_res.status_code == 200
        assert "total_scanned" in stats_res.json()

        # 7. DELETE /api/v1/identities/{id}
        del_res = await ac.delete(f"/api/v1/identities/{ident_id}")
        assert del_res.status_code == 204
