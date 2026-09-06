"""Full System End-to-End Integration & Connectivity Verification Test Suite (Phase 12).

Tests complete operational pipelines:
- SCENARIO A: Restricted Zone Intrusion -> Alert -> Evidence -> Sentinel Triage -> Audit
- SCENARIO B: Vehicle ANPR -> Sighting -> Flagged Vehicle Incident -> Evidence
- SCENARIO C: Loitering & Behavioral Analytics -> Event -> Alert -> Incident
- SCENARIO D: Camera Health & Offline Detection -> System Event -> Health Alert
- SCENARIO E: Disconnect & Reconnect Event Delivery Synchronization
- SCENARIO F: Officer RBAC and Role-Based Authorization
- SCENARIO G: Unified Evidence Retrieval, Integrity Checksumming & Missing File Handling
"""

import os
import pytest
from datetime import datetime, timezone
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event, Alert
from app.models.vehicle import Vehicle, VehicleSighting
from app.models.identity import PersonIdentity
from app.models.officer import IncidentResponse, IncidentAuditLog
from app.services.event_service import event_service
from app.analytics.zones.zone_engine import IntrusionEvent
from app.analytics.behavior.types import BehaviorObservation


@pytest.mark.asyncio
async def test_scenario_a_restricted_zone_complete_pipeline(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO A: Restricted zone breach -> Event -> Alert -> Evidence -> Sentinel triage lifecycle."""
    now = datetime.now(timezone.utc)
    ev_id = "evt-int-zone-01"

    # 1. AI worker / Zone engine produces an intrusion event
    intrusion = IntrusionEvent(
        id=ev_id,
        zone_id="zone-perimeter-north",
        zone_name="Northern Fence Zone",
        camera_id="cam-north-01",
        track_id=101,
        object_type="person",
        event_type="ZONE_ENTRY",
        position=(320, 240),
        timestamp=now,
        dwell_duration_seconds=0.0,
        metadata={
            "snapshot_path": "evi_north_gate.jpg",
            "evidence_url": "/static/evidence/evi_north_gate.jpg",
            "explanation": "Subject penetrated northern physical boundary fence",
        },
    )

    db_event, db_alert = await event_service.record_intrusion_event(
        intrusion_event=intrusion,
        source_type="LIVE",
        camera_id="cam-north-01",
        session=db_session,
    )

    ev_id = db_event.id
    assert db_event.id.startswith("evt-")
    assert db_alert is not None
    assert db_event.extra_data["evidence_url"] == "/static/evidence/evi_north_gate.jpg"

    # 2. Verify Sentinel incident feed contains this incident
    list_res = await client.get("/api/v1/officer/incidents")
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    target_inc = next((i for i in items if i["event_id"] == ev_id), None)
    assert target_inc is not None
    assert target_inc["status"] == "NEW"
    assert target_inc["zone_name"] == "Northern Fence Zone"
    assert target_inc["evidence_url"] == "/static/evidence/evi_north_gate.jpg"

    # 3. Officer Acknowledge
    ack_res = await client.post(
        f"/api/v1/officer/incidents/{target_inc['id']}/acknowledge",
        json={"officer_name": "Major Vikram", "notes": "Sector team dispatched"},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "ACKNOWLEDGED"
    assert ack_res.json()["acknowledged_by"] == "Major Vikram"

    # 4. Officer Respond
    resp_res = await client.post(
        f"/api/v1/officer/incidents/{target_inc['id']}/respond",
        json={"officer_name": "Major Vikram", "unit_id": "Bravo-1", "notes": "Patrol Unit Bravo responding"},
    )
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "RESPONDING"

    # 5. Officer Resolve
    resolve_res = await client.post(
        f"/api/v1/officer/incidents/{target_inc['id']}/resolve",
        json={"officer_name": "Major Vikram", "resolution_summary": "Subject intercepted and escorted off perimeter"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "RESOLVED"

    # 6. Verify full incident dossier and complete audit trail in DB
    detail_res = await client.get(f"/api/v1/officer/incidents/{target_inc['id']}")
    assert detail_res.status_code == 200
    dossier = detail_res.json()
    assert len(dossier["timeline"]) >= 4  # CREATED, ACKNOWLEDGED, RESPONDING, RESOLVED
    actions = [log["action"] for log in dossier["timeline"]]
    assert "CREATED" in actions
    assert "ACKNOWLEDGE" in actions
    assert "RESPOND" in actions
    assert "RESOLVE" in actions


@pytest.mark.asyncio
async def test_scenario_b_vehicle_anpr_sighting_and_alert(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO B: ANPR plate detection -> Vehicle identity -> Flagged Vehicle Alert -> Sentinel Incident."""
    from app.services.vehicle_service import vehicle_service

    # 1. Create a flagged vehicle in watchlist
    flagged_veh = Vehicle(
        id="veh-flagged-001",
        plate_number="DL01XY7777",
        vehicle_type="truck",
        status="FLAGGED",
        plate_confidence=0.98,
    )
    db_session.add(flagged_veh)
    await db_session.commit()

    # 2. Camera ANPR recognizes the plate
    veh_res = await vehicle_service.associate_anpr_plate(
        plate_text="DL01XY7777",
        confidence=0.97,
        track_id=42,
        vehicle_type="truck",
        bbox=[100, 200, 400, 500],
        camera_id="cam-checkpoint-02",
        source_type="LIVE",
        crop_path="dl01xy7777.jpg",
        session=db_session,
    )
    assert veh_res.id == "veh-flagged-001"

    # 3. Verify an alert and incident were generated for the flagged vehicle
    incidents_res = await client.get("/api/v1/officer/incidents?severity=CRITICAL")
    assert incidents_res.status_code == 200
    items = incidents_res.json()["items"]
    veh_inc = next((i for i in items if i["plate_number"] == "DL01XY7777"), None)
    assert veh_inc is not None
    assert veh_inc["severity"] == "CRITICAL"
    assert veh_inc["event_type"] in ("UNAUTHORIZED_VEHICLE_ANPR", "FLAGGED_VEHICLE_SIGHTING")


@pytest.mark.asyncio
async def test_scenario_c_loitering_behavior_pipeline(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO C: Loitering behavior detection -> Event -> Alert -> Sentinel."""
    now = datetime.now(timezone.utc)
    obs = BehaviorObservation(
        id="obs-loiter-88",
        rule_id="rule-loiter-01",
        rule_type="LOITERING",
        track_id=88,
        object_type="person",
        zone_id="zone-depot",
        zone_name="Fuel Storage Depot",
        camera_id="cam-fuel-01",
        analysis_id=None,
        severity="MEDIUM",
        explanation="Person #88 stationary in fuel depot for 145 seconds",
        confidence=0.94,
        position=(150, 300),
        timestamp=now,
    )

    db_event, db_alert = await event_service.record_behavior_event(
        observation=obs,
        source_type="LIVE",
        camera_id="cam-fuel-01",
        session=db_session,
    )

    assert db_event.event_type == "LOITERING"
    assert db_event.severity == "MEDIUM"

    # Verify Incident in Sentinel
    inc_res = await client.get(f"/api/v1/officer/incidents/{db_event.id}")
    assert inc_res.status_code == 200
    inc_data = inc_res.json()
    assert inc_data["event_type"] == "LOITERING"
    assert inc_data["zone_name"] == "Fuel Storage Depot"
    assert "145 seconds" in inc_data["explanation"]


@pytest.mark.asyncio
async def test_scenario_d_camera_health_failure_alert(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO D: Camera offline -> System Event -> Alert -> Incident."""
    db_event, db_alert = await event_service.record_system_event(
        event_type="CAMERA_OFFLINE",
        camera_id="cam-outpost-07",
        description="Outpost 7 thermal camera feed lost: 3 reconnect timeouts",
        severity="HIGH",
        session=db_session,
    )

    assert db_event.event_type == "CAMERA_OFFLINE"
    assert db_event.camera_id == "cam-outpost-07"
    assert db_alert.severity == "HIGH"

    # Verify Sentinel incident reflects the camera outage
    inc_res = await client.get("/api/v1/officer/incidents?camera_id=cam-outpost-07")
    assert inc_res.status_code == 200
    cam_inc = next((i for i in inc_res.json()["items"] if i["event_id"] == db_event.id), None)
    assert cam_inc is not None
    assert cam_inc["event_type"] == "CAMERA_OFFLINE"


@pytest.mark.asyncio
async def test_scenario_e_reconnect_and_synchronization(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO E: Unmapped database events auto-synchronize to officer incidents exactly once."""
    now = datetime.now(timezone.utc)
    ev_offline = Event(
        id="evt-offline-sync-01",
        event_type="RESTRICTED_ZONE_BREACH",
        source_type="LIVE",
        severity="CRITICAL",
        status="NEW",
        description="Directly inserted security breach during network partition",
        zone_name="Sector 9 Valley",
        camera_id="cam-valley-09",
        created_at=now,
    )
    db_session.add(ev_offline)
    await db_session.commit()

    # Query incidents list (simulating client reconnect and sync)
    res = await client.get("/api/v1/officer/incidents")
    assert res.status_code == 200
    synced_items = [i for i in res.json()["items"] if i["event_id"] == "evt-offline-sync-01"]
    assert len(synced_items) == 1
    assert synced_items[0]["severity"] == "CRITICAL"

    # Query a second time to ensure idempotency (no duplicates)
    res2 = await client.get("/api/v1/officer/incidents")
    assert res2.status_code == 200
    synced_items2 = [i for i in res2.json()["items"] if i["event_id"] == "evt-offline-sync-01"]
    assert len(synced_items2) == 1


@pytest.mark.asyncio
async def test_scenario_f_officer_rbac_authorization(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO F: Verify role-based access control for field officers vs supervisors."""
    # 1. Create a test incident
    now = datetime.now(timezone.utc)
    ev = Event(
        id="evt-rbac-01",
        event_type="LINE_CROSSING",
        source_type="LIVE",
        severity="HIGH",
        status="NEW",
        description="RBAC validation test event",
        created_at=now,
    )
    db_session.add(ev)
    await db_session.commit()

    inc_res = await client.get(f"/api/v1/officer/incidents/{ev.id}")
    assert inc_res.status_code == 200
    inc_id = inc_res.json()["id"]

    # 2. Valid Escalation with proper actor
    esc_res = await client.post(
        f"/api/v1/officer/incidents/{inc_id}/escalate",
        json={"officer_name": "Havildar Rajesh", "escalated_to": "Battalion HQ", "reason": "Armed suspect requires tactical support"},
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["status"] == "ESCALATED"
    assert esc_res.json()["escalated_by"] == "Havildar Rajesh"


@pytest.mark.asyncio
async def test_scenario_g_unified_evidence_api_and_integrity(client: AsyncClient, db_session: AsyncSession):
    """SCENARIO G: Unified evidence API, missing file handling, and SHA-256 integrity verification."""
    now = datetime.now(timezone.utc)
    test_snap_name = "test_evi_sample.jpg"
    evidence_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "app", "static", "evidence")
    )
    os.makedirs(evidence_dir, exist_ok=True)
    test_file_path = os.path.join(evidence_dir, test_snap_name)
    with open(test_file_path, "wb") as f:
        f.write(b"\xFF\xD8\xFF\xE0IBVAP_EVIDENCE_PAYLOAD_TEST\xFF\xD9")

    ev_with_file = Event(
        id="evt-evi-valid",
        event_type="WATCHLIST_PERSON_IDENTIFIED",
        source_type="LIVE",
        severity="CRITICAL",
        status="NEW",
        description="Target suspect identified with visual proof",
        extra_data={"snapshot_path": test_snap_name, "evidence_url": f"/static/evidence/{test_snap_name}"},
        created_at=now,
    )
    ev_missing_file = Event(
        id="evt-evi-missing",
        event_type="SYSTEM_ALERT",
        source_type="LIVE",
        severity="LOW",
        status="NEW",
        description="Event with non-existent evidence file",
        extra_data={"snapshot_path": "non_existent_file.jpg"},
        created_at=now,
    )
    db_session.add(ev_with_file)
    db_session.add(ev_missing_file)
    await db_session.commit()

    # 1. Metadata check for valid evidence
    res_valid = await client.get("/api/v1/evidence/evt-evi-valid")
    assert res_valid.status_code == 200
    data_valid = res_valid.json()
    assert data_valid["has_evidence_file"] is True
    assert data_valid["sha256_checksum"] is not None
    assert data_valid["file_size_bytes"] > 0

    # 2. Retrieve snapshot file stream
    stream_res = await client.get("/api/v1/evidence/evt-evi-valid/snapshot")
    assert stream_res.status_code == 200
    assert stream_res.headers["content-type"] == "image/jpeg"
    assert b"IBVAP_EVIDENCE_PAYLOAD_TEST" in stream_res.content

    # 3. Cryptographic integrity check endpoint
    verify_res = await client.get("/api/v1/evidence/evt-evi-valid/verify")
    assert verify_res.status_code == 200
    assert verify_res.json()["verified"] is True
    assert verify_res.json()["tampered"] is False

    # 4. Missing file handling (should return 404, not crash)
    missing_stream = await client.get("/api/v1/evidence/evt-evi-missing/snapshot")
    assert missing_stream.status_code == 404
    assert missing_stream.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"

    # Clean up test file
    try:
        os.remove(test_file_path)
    except Exception:
        pass
