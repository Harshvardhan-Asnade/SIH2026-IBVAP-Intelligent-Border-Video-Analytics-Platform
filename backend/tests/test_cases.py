"""Automated tests for Investigation Cases, Evidence Preservation, and SHA-256 Integrity (Phase 12).

Verifies:
1. Case creation, auto-generated case numbers, priority, and status lifecycle.
2. Associating and unlinking security events from cases.
3. Preserving evidence files and computing cryptographic SHA-256 checksums.
4. Tamper-evident integrity verification (verified vs tampered files).
5. Comprehensive JSON incident dossier and printable HTML report generation.
6. Case export to CSV format.
7. REST API endpoints (/cases, /cases/{id}, /evidence, /verify, /report, /export/csv, /analytics/historical).
"""

import hashlib
import os
import pytest
from datetime import datetime, timezone

from app.services.case_service import CaseService, case_service
from app.models.case import InvestigationCase, CaseEvidence
from app.models.event import Event


@pytest.mark.asyncio
async def test_create_investigation_case(db_session):
    """Test creating a new investigation case with auto-generated case number."""
    case = await case_service.create_case(
        db=db_session,
        title="Unauthorized Perimeter Infiltration Sector 4",
        description="Multiple suspect intrusions detected near northern fence corridor.",
        priority="CRITICAL",
        lead_investigator="Captain Sharma",
        notes="Initial review started.",
    )

    assert case.id.startswith("case-")
    assert case.case_number.startswith("CASE-2026-")
    assert case.title == "Unauthorized Perimeter Infiltration Sector 4"
    assert case.priority == "CRITICAL"
    assert case.status == "OPEN"
    assert case.lead_investigator == "Captain Sharma"
    assert case.closed_at is None


@pytest.mark.asyncio
async def test_case_link_and_unlink_events(db_session):
    """Test linking and unlinking events to an investigation case."""
    # 1. Create test event
    event = Event(
        id="evt-case-test-01",
        event_type="ZONE_ENTRY",
        source_type="LIVE",
        camera_id="cam-sector-4",
        zone_name="Perimeter Gate",
        track_id=101,
        object_type="person",
        severity="HIGH",
        status="NEW",
        description="PERSON #101 breached Perimeter Gate",
        timestamp=datetime.now(timezone.utc),
    )
    db_session.add(event)
    await db_session.commit()

    # 2. Create case and link event
    case = await case_service.create_case(
        db=db_session,
        title="Breach Investigation",
        priority="HIGH",
        initial_event_ids=[event.id],
    )

    assert len(case.events) == 1
    assert case.events[0].id == "evt-case-test-01"

    # 3. Unlink event
    await case_service.unlink_event_from_case(db_session, case.id, event.id)
    reloaded_case = await case_service.get_case(db_session, case.id)
    assert len(reloaded_case.events) == 0

    # 4. Re-link event
    await case_service.link_event_to_case(db_session, case.id, event.id)
    reloaded_case2 = await case_service.get_case(db_session, case.id)
    assert len(reloaded_case2.events) == 1


@pytest.mark.asyncio
async def test_case_evidence_preservation_and_sha256(db_session, tmp_path):
    """Test preserving evidence with SHA-256 hashing and tamper-detection."""
    # Create temporary evidence file
    sample_content = b"IBVAP EVIDENCE DUMP: Frame #1420 snapshot with HUD overlay"
    test_file = tmp_path / "snapshot_frame1420.jpg"
    test_file.write_bytes(sample_content)

    expected_sha256 = hashlib.sha256(sample_content).hexdigest()

    # Create case
    case = await case_service.create_case(db_session, title="Evidence Integrity Test")

    # Add evidence
    evidence = await case_service.add_evidence(
        db=db_session,
        case_id=case.id,
        evidence_type="SNAPSHOT",
        title="Intruder Snapshot Frame 1420",
        description="High-resolution crop of suspect crossing zone boundary",
        file_path=str(test_file),
        file_url="/static/evidence/snapshot_frame1420.jpg",
        mime_type="image/jpeg",
    )

    assert evidence.id.startswith("evi-")
    assert evidence.sha256_checksum == expected_sha256
    assert evidence.file_size_bytes == len(sample_content)

    # Verify integrity (untampered)
    verify_result = await case_service.verify_evidence_integrity(db_session, evidence.id)
    assert verify_result["is_valid"] is True
    assert verify_result["status"] == "VERIFIED"
    assert verify_result["computed_sha256"] == expected_sha256

    # Tamper with file
    test_file.write_bytes(b"TAMPERED FILE CONTENTS")
    tampered_result = await case_service.verify_evidence_integrity(db_session, evidence.id)
    assert tampered_result["is_valid"] is False
    assert tampered_result["status"] == "INTEGRITY_VIOLATION"


@pytest.mark.asyncio
async def test_case_report_and_html_generation(db_session, tmp_path):
    """Test generating structured report data and printable HTML dossier."""
    test_file = tmp_path / "evidence_doc.txt"
    test_file.write_bytes(b"Security report documentation payload")

    case = await case_service.create_case(
        db=db_session,
        title="Sector Delta Perimeter Report",
        description="Detailed review of repeated nighttime intrusion events.",
        priority="CRITICAL",
        lead_investigator="Inspector Verma",
        notes="Suspect vehicle plate identified as DL01AB1234.",
    )

    await case_service.add_evidence(
        db=db_session,
        case_id=case.id,
        evidence_type="ANNOTATED_VIDEO",
        title="Night Patrol Camera 02 Clip",
        file_path=str(test_file),
        file_url="/static/evidence/clip.mp4",
    )

    # 1. Structured JSON Report
    report = await case_service.generate_case_report(db_session, case.id)
    assert report["case_number"] == case.case_number
    assert report["priority"] == "CRITICAL"
    assert report["total_evidence_items"] == 1
    assert len(report["evidence"]) == 1
    assert report["evidence"][0]["sha256_checksum"] is not None

    # 2. Printable HTML Report
    html = case_service.generate_html_report(report)
    assert "<!DOCTYPE html>" in html
    assert case.case_number in html
    assert "Sector Delta Perimeter Report" in html
    assert "Inspector Verma" in html
    assert "SHA-256" in html
    assert report["evidence"][0]["sha256_checksum"] in html


@pytest.mark.asyncio
async def test_case_api_lifecycle(client):
    """Test complete case management REST API endpoints."""
    # 1. Create Case
    create_resp = await client.post(
        "/api/v1/cases",
        json={
            "title": "API Automated Intrusion Investigation",
            "description": "Triggered via security sensor alert.",
            "priority": "HIGH",
            "lead_investigator": "Officer Roy",
            "notes": "Evidence collection underway.",
        },
    )
    assert create_resp.status_code == 201
    case_data = create_resp.json()
    case_id = case_data["id"]
    case_number = case_data["case_number"]
    assert case_data["status"] == "OPEN"

    # 2. Get Case Detail
    get_resp = await client.get(f"/api/v1/cases/{case_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["case_number"] == case_number

    # 3. List Cases
    list_resp = await client.get("/api/v1/cases?status=OPEN")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1

    # 4. Patch Case Status to CLOSED
    patch_resp = await client.patch(
        f"/api/v1/cases/{case_id}",
        json={"status": "CLOSED", "notes": "Investigation closed by officer."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "CLOSED"
    assert patch_resp.json()["closed_at"] is not None

    # 5. Upload Evidence via multipart
    file_bytes = b"Sample CCTV Frame JPEG Bytes for Case Evidence"
    upload_resp = await client.post(
        f"/api/v1/cases/{case_id}/evidence",
        data={"evidence_type": "SNAPSHOT", "title": "CCTV Breached Gate Photo"},
        files={"file": ("breached_gate.jpg", file_bytes, "image/jpeg")},
    )
    assert upload_resp.status_code == 201
    evidence_data = upload_resp.json()
    assert evidence_data["sha256_checksum"] is not None
    evidence_id = evidence_data["id"]

    # 6. Verify Evidence Integrity
    verify_resp = await client.get(f"/api/v1/cases/{case_id}/evidence/{evidence_id}/verify")
    assert verify_resp.status_code == 200
    assert verify_resp.json()["is_valid"] is True
    assert verify_resp.json()["status"] == "VERIFIED"

    # 7. Get Case JSON Report
    report_resp = await client.get(f"/api/v1/cases/{case_id}/report")
    assert report_resp.status_code == 200
    assert report_resp.json()["case_number"] == case_number

    # 8. Get Case Printable HTML Report
    html_resp = await client.get(f"/api/v1/cases/{case_id}/report/html")
    assert html_resp.status_code == 200
    assert "<!DOCTYPE html>" in html_resp.text
    assert case_number in html_resp.text

    # 9. Export Case CSV
    csv_resp = await client.get(f"/api/v1/cases/{case_id}/export/csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "CASE DOSSIER EXPORT" in csv_resp.text
    assert case_number in csv_resp.text

    # 10. Historical Analytics Endpoint
    analytics_resp = await client.get("/api/v1/cases/analytics/historical")
    assert analytics_resp.status_code == 200
    analytics_data = analytics_resp.json()
    assert "total_cases" in analytics_data
    assert "cases_by_status" in analytics_data
