"""Tests for Officer Incident Response Service and REST APIs (Phase 20)."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.event import Event, Alert
from app.models.officer import IncidentResponse, IncidentAuditLog
from app.services.officer_service import officer_service, OfficerIncidentNotFoundError, InvalidOfficerTransitionError


@pytest.mark.asyncio
async def test_officer_empty_incidents_and_stats(client: AsyncClient):
    """Verify clean state returns 0 incidents and zeroed KPIs."""
    res = await client.get("/api/v1/officer/incidents")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 0
    assert data["items"] == []

    stats_res = await client.get("/api/v1/officer/incidents/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_active"] == 0
    assert stats["critical_count"] == 0
    assert stats["high_count"] == 0


@pytest.mark.asyncio
async def test_officer_incident_lifecycle(client: AsyncClient, db_session: AsyncSession):
    """Verify full operational lifecycle: NEW -> ACKNOWLEDGED -> RESPONDING -> ESCALATED -> RESOLVED."""
    # 1. Create a security event and alert
    event = Event(
        id="evt-officer-test-01",
        event_type="RESTRICTED_ZONE_ACTIVITY",
        source_type="LIVE",
        severity="CRITICAL",
        status="NEW",
        object_type="person",
        zone_id="zone-red-line",
        zone_name="Red Line Sector 4",
        track_id=101,
        description="Unauthorized intruder inside Red Line Sector 4",
        extra_data={
            "confidence": 0.95,
            "reason": "Intrusion detected in sterile zone",
            "explanation": "PERSON #101 breached restricted perimeter.",
            "snapshot_path": "snapshot_101.jpg",
        },
    )
    alert = Alert(
        id="alt-officer-test-01",
        event_id="evt-officer-test-01",
        severity="CRITICAL",
        status="NEW",
        title="CRITICAL: Sterile Zone Breach",
        message="Intrusion in Red Line Sector 4",
    )
    db_session.add(event)
    db_session.add(alert)
    await db_session.commit()

    # 2. Ensure incident row exists
    inc = await officer_service.get_or_create_incident("evt-officer-test-01", db_session)
    await db_session.commit()
    assert inc.status == "NEW"
    assert inc.severity == "CRITICAL"

    # 3. List incidents via API
    list_res = await client.get("/api/v1/officer/incidents?severity=CRITICAL")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] >= 1
    target = next((item for item in list_data["items"] if item["event_id"] == "evt-officer-test-01"), None)
    assert target is not None
    assert target["severity"] == "CRITICAL"
    assert target["status"] == "NEW"
    assert target["zone_name"] == "Red Line Sector 4"
    assert target["evidence_url"] == "/static/evidence/snapshot_101.jpg"

    incident_id = target["id"]

    # 4. Check stats KPI
    stats_res = await client.get("/api/v1/officer/incidents/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["critical_count"] >= 1

    # 5. Acknowledge incident
    ack_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/acknowledge",
        json={"officer_name": "Captain Vikram", "notes": "Dispatched sector patrol unit"},
    )
    assert ack_res.status_code == 200
    ack_data = ack_res.json()
    assert ack_data["status"] == "ACKNOWLEDGED"
    assert ack_data["acknowledged_by"] == "Captain Vikram"
    assert ack_data["acknowledged_at"] is not None

    # 6. Assign incident
    assign_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/assign",
        json={"assigned_to": "Patrol Unit Alpha-2", "officer_name": "Captain Vikram", "notes": "Sector intercept"},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assigned_to"] == "Patrol Unit Alpha-2"

    # 7. Respond incident
    resp_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/respond",
        json={"officer_name": "Havildar Rajesh", "unit_id": "Alpha-2", "notes": "Arrived at breach perimeter"},
    )
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "RESPONDING"
    assert resp_res.json()["response_started_at"] is not None

    # 8. Escalate incident
    esc_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/escalate",
        json={"officer_name": "Havildar Rajesh", "escalated_to": "Battalion HQ", "reason": "Suspect armed with wire cutters"},
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["status"] == "ESCALATED"
    assert esc_res.json()["escalated_to"] == "Battalion HQ"

    # 9. Add comment
    comment_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/comment",
        json={"officer_name": "Major Singh", "comment": "QRT team deployed from outpost."},
    )
    assert comment_res.status_code == 200
    assert comment_res.json()["action"] == "COMMENT"

    # 10. Resolve incident
    res_res = await client.post(
        f"/api/v1/officer/incidents/{incident_id}/resolve",
        json={"officer_name": "Major Singh", "resolution_summary": "Target detained, perimeter fence inspected and secured."},
    )
    assert res_res.status_code == 200
    resolved = res_res.json()
    assert resolved["status"] == "RESOLVED"
    assert resolved["resolved_by"] == "Major Singh"
    assert resolved["resolved_at"] is not None

    # 11. Verify Timeline
    timeline_res = await client.get(f"/api/v1/officer/incidents/{incident_id}/timeline")
    assert timeline_res.status_code == 200
    timeline = timeline_res.json()
    actions = [item["action"] for item in timeline]
    assert "CREATED" in actions
    assert "ACKNOWLEDGE" in actions
    assert "ASSIGN" in actions
    assert "RESPOND" in actions
    assert "ESCALATE" in actions
    assert "COMMENT" in actions
    assert "RESOLVE" in actions


@pytest.mark.asyncio
async def test_officer_invalid_transition(client: AsyncClient, db_session: AsyncSession):
    """Verify illegal transitions are rejected with HTTP 400."""
    event = Event(
        id="evt-officer-invalid-01",
        event_type="LOITERING",
        source_type="LIVE",
        severity="MEDIUM",
        status="NEW",
        description="Person loitering",
    )
    db_session.add(event)
    await db_session.commit()

    inc = await officer_service.get_or_create_incident("evt-officer-invalid-01", db_session)
    await db_session.commit()

    # Attempt to resolve directly while status is NEW (illegal transition)
    res = await client.post(
        f"/api/v1/officer/incidents/{inc.id}/resolve",
        json={"officer_name": "Officer Dave", "resolution_summary": "Direct resolve attempt"},
    )
    assert res.status_code == 400
    assert "Cannot transition" in res.text


@pytest.mark.asyncio
async def test_officer_websocket_manager_lifecycle():
    """Verify OfficerWebSocketManager connection, broadcast, and dead-socket pruning."""
    from unittest.mock import AsyncMock
    import asyncio
    from fastapi import WebSocket
    from app.api.v1.officer import OfficerWebSocketManager

    mgr = OfficerWebSocketManager()
    mgr.set_loop(asyncio.get_running_loop())

    ws1 = AsyncMock(spec=WebSocket)
    ws2 = AsyncMock(spec=WebSocket)
    ws2.send_json.side_effect = RuntimeError("Broken pipe")

    await mgr.connect(ws1)
    await mgr.connect(ws2)
    assert len(mgr._active_connections) == 2

    # Broadcast should succeed and prune broken ws2
    payload = {"type": "new_incident", "data": {"id": "inc-100", "severity": "CRITICAL"}}
    await mgr.broadcast(payload)

    ws1.send_json.assert_awaited_once_with(payload)
    assert len(mgr._active_connections) == 1

    await mgr.disconnect(ws1)
    assert len(mgr._active_connections) == 0


@pytest.mark.asyncio
async def test_officer_sla_escalation_policy(client: AsyncClient, db_session: AsyncSession):
    """Phase 7: Test automated SLA escalation for unacknowledged critical/high breaches."""
    from datetime import datetime, timezone, timedelta

    # 1. Create a critical event 10 minutes in the past
    past_time = datetime.now(timezone.utc) - timedelta(minutes=10)
    event_crit = Event(
        id="evt-sla-crit-01",
        event_type="RESTRICTED_ZONE_BREACH",
        source_type="LIVE",
        severity="CRITICAL",
        status="NEW",
        description="Armed breach detected at northern fence",
        created_at=past_time,
    )
    # 2. Create a medium event (should not auto-escalate)
    event_med = Event(
        id="evt-sla-med-01",
        event_type="LOITERING",
        source_type="LIVE",
        severity="MEDIUM",
        status="NEW",
        description="Unidentified person lingering near gate",
        created_at=past_time,
    )
    db_session.add_all([event_crit, event_med])
    await db_session.commit()

    # Ensure incident responses exist
    inc_crit = await officer_service.get_or_create_incident("evt-sla-crit-01", db_session)
    inc_crit.created_at = past_time
    inc_med = await officer_service.get_or_create_incident("evt-sla-med-01", db_session)
    inc_med.created_at = past_time
    await db_session.commit()

    # 3. Trigger SLA check with 300s timeout
    res = await client.post("/api/v1/officer/check-escalations?timeout_seconds=300")
    assert res.status_code == 200
    escalated_items = res.json()
    assert len(escalated_items) >= 1
    crit_ids = [item["id"] for item in escalated_items]
    assert inc_crit.id in crit_ids

    # 4. Verify detail & audit log of the escalated incident
    detail_res = await client.get(f"/api/v1/officer/incidents/{inc_crit.id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["status"] == "ESCALATED"
    assert "Sector Supervisor" in detail["escalated_to"]

    # Verify timeline contains SLA Escalation log
    timeline = detail["timeline"]
    sla_logs = [log for log in timeline if log["action"] == "ESCALATE" and log["actor_id"] == "System Escalation Policy"]
    assert len(sla_logs) == 1
    assert "Automated SLA breach escalation" in sla_logs[0]["notes"]

    # 5. Verify Medium incident was NOT escalated
    med_detail_res = await client.get(f"/api/v1/officer/incidents/{inc_med.id}")
    assert med_detail_res.status_code == 200
    assert med_detail_res.json()["status"] == "NEW"

    # 6. Idempotency test: subsequent check does not duplicate escalation
    res2 = await client.post("/api/v1/officer/check-escalations?timeout_seconds=300")
    assert res2.status_code == 200
    subsequent_crit_ids = [item["id"] for item in res2.json()]
    assert inc_crit.id not in subsequent_crit_ids


@pytest.mark.asyncio
async def test_officer_e2e_all_event_types_and_lifecycle(client: AsyncClient, db_session: AsyncSession):
    """Phase 8: Comprehensive E2E test verifying all border event types, ANPR, evidence, and response actions."""
    from datetime import datetime, timezone
    from app.models.vehicle import Vehicle

    now = datetime.now(timezone.utc)

    # 1. Seed events covering all border incident categories
    event_specs = [
        ("evt-e2e-01", "RESTRICTED_ZONE_BREACH", "CRITICAL", "Northern Fence Breach", None),
        ("evt-e2e-02", "TRIPWIRE_BREACH", "HIGH", "Perimeter tripwire laser cut", None),
        ("evt-e2e-03", "LOITERING", "MEDIUM", "Loitering near ammunition depot", None),
        ("evt-e2e-04", "DIRECTION_VIOLATION", "MEDIUM", "Wrong-way movement towards border line", None),
        ("evt-e2e-05", "RAPID_MOVEMENT", "HIGH", "Sprint across buffer zone", None),
    ]

    for eid, etype, sev, desc, _ in event_specs:
        ev = Event(
            id=eid,
            event_type=etype,
            source_type="LIVE",
            severity=sev,
            status="NEW",
            description=desc,
            zone_name="Sector-4 Bravo",
            camera_id="cam-sector-4",
            created_at=now,
        )
        db_session.add(ev)

    # Add vehicle with ANPR plate
    vehicle_rec = Vehicle(
        id="veh-e2e-99",
        plate_number="DL01AB9999",
        vehicle_type="SUV",
        plate_confidence=0.96,
        status="FLAGGED",
    )
    db_session.add(vehicle_rec)

    ev_vehicle = Event(
        id="evt-e2e-veh",
        event_type="UNAUTHORIZED_VEHICLE_ANPR",
        source_type="LIVE",
        severity="CRITICAL",
        status="NEW",
        description="Blacklisted vehicle DL01AB9999 entered checkpoint",
        zone_name="Checkpoint Alpha",
        camera_id="cam-checkpoint-1",
        vehicle_id="veh-e2e-99",
        extra_data={"evidence_url": "/api/v1/evidence/files/crops/veh_9999.jpg"},
        created_at=now,
    )
    db_session.add(ev_vehicle)

    # Event with missing evidence path (fallback verification)
    ev_missing_ev = Event(
        id="evt-e2e-noevidence",
        event_type="UNAUTHORIZED_CROSSING",
        source_type="LIVE",
        severity="HIGH",
        status="NEW",
        description="Crossing detected without visual evidence",
        zone_name="Riverbed Sector",
        camera_id="cam-river-01",
        extra_data=None,
        created_at=now,
    )
    db_session.add(ev_missing_ev)

    await db_session.commit()

    all_eids = ["evt-e2e-01", "evt-e2e-02", "evt-e2e-03", "evt-e2e-04", "evt-e2e-05", "evt-e2e-veh", "evt-e2e-noevidence"]
    for eid in all_eids:
        await officer_service.get_or_create_incident(eid, db_session)
    await db_session.commit()

    # 2. Query incidents list via API and verify all 7 appear
    list_res = await client.get("/api/v1/officer/incidents?page_size=50")
    assert list_res.status_code == 200
    list_data = list_res.json()
    item_ids = [i["event_id"] for i in list_data["items"]]

    for eid in ["evt-e2e-01", "evt-e2e-02", "evt-e2e-03", "evt-e2e-04", "evt-e2e-05", "evt-e2e-veh", "evt-e2e-noevidence"]:
        assert eid in item_ids

    # 3. Verify vehicle incident detail contains plate & evidence URL
    veh_detail_res = await client.get(f"/api/v1/officer/incidents/evt-e2e-veh")
    assert veh_detail_res.status_code == 200
    veh_detail = veh_detail_res.json()
    assert veh_detail["plate_number"] == "DL01AB9999"
    assert veh_detail["evidence_url"] == "/api/v1/evidence/files/crops/veh_9999.jpg"
    assert veh_detail["severity"] == "CRITICAL"

    # 4. Verify missing evidence fallback
    noev_res = await client.get(f"/api/v1/officer/incidents/evt-e2e-noevidence")
    assert noev_res.status_code == 200
    assert noev_res.json()["evidence_url"] is None

    # 5. Full tactical lifecycle on vehicle incident:
    # Acknowledge
    ack_res = await client.post(
        "/api/v1/officer/incidents/evt-e2e-veh/acknowledge",
        json={"officer_name": "Major Sharma", "notes": "Intercept protocol initiated"},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "ACKNOWLEDGED"

    # Assign
    assign_res = await client.post(
        "/api/v1/officer/incidents/evt-e2e-veh/assign",
        json={"assigned_to": "Border Patrol Unit Charlie", "officer_name": "Major Sharma"},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["assigned_to"] == "Border Patrol Unit Charlie"

    # Respond
    resp_res = await client.post(
        "/api/v1/officer/incidents/evt-e2e-veh/respond",
        json={"officer_name": "Captain Vikram", "unit_id": "Unit-Charlie", "notes": "Roadblock established"},
    )
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "RESPONDING"

    # Escalate
    esc_res = await client.post(
        "/api/v1/officer/incidents/evt-e2e-veh/escalate",
        json={"officer_name": "Major Sharma", "escalated_to": "Inter-Agency Taskforce", "reason": "Suspect vehicle broke barricade"},
    )
    assert esc_res.status_code == 200
    assert esc_res.json()["status"] == "ESCALATED"

    # Resolve
    res_res = await client.post(
        "/api/v1/officer/incidents/evt-e2e-veh/resolve",
        json={"officer_name": "Major Sharma", "resolution_summary": "Vehicle neutralized with spike strip; occupants detained"},
    )
    assert res_res.status_code == 200
    assert res_res.json()["status"] == "RESOLVED"

    # 6. Verify audit timeline completeness
    timeline_res = await client.get("/api/v1/officer/incidents/evt-e2e-veh/timeline")
    assert timeline_res.status_code == 200
    actions = [entry["action"] for entry in timeline_res.json()]
    assert actions == ["CREATED", "ACKNOWLEDGE", "ASSIGN", "RESPOND", "ESCALATE", "RESOLVE"]


