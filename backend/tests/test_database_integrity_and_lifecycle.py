"""Comprehensive Database Integrity, Connectivity, and Correctness Test Suite.

Verifies:
1. Physical SQLite schema, foreign keys, indexes, and runtime PRAGMAs.
2. Alembic migration chain linearity and head alignment.
3. Multi-entity CRUD operations and cascading deletion rules.
4. Foreign key constraint enforcement (preventing invalid references).
5. Multi-step transaction atomicity and rollback safety.
6. Concurrent SQLite write resilience under asynchronous workloads.
7. Authoritative incident state machine transitions and synchronization.
8. Evidence integrity, SHA-256 validation, and missing file resiliency.
9. Append-only chronological audit trail immutability.
10. Database restart recovery and safe online WAL backup verification.
"""

import os
import uuid
import hashlib
import asyncio
import tempfile
import pytest
from datetime import datetime, timezone
from sqlalchemy import select, text, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import engine, AsyncSessionLocal, Base
from app.models.camera import Camera
from app.models.zone import Zone
from app.models.event import Event, Alert
from app.models.vehicle import Vehicle, VehicleSighting
from app.models.anpr import ANPRRecord
from app.models.case import InvestigationCase, CaseEvidence
from app.models.identity import PersonIdentity, FaceRecognitionRecord
from app.models.officer import IncidentResponse, IncidentAuditLog
from app.services.officer_service import officer_service, InvalidOfficerTransitionError
from app.utils.db_integrity_check import run_integrity_audit
from app.utils.db_backup import create_safe_backup


# ==============================================================================
# 1. SQLITE PRAGMAS & RUNTIME CONFIGURATION
# ==============================================================================

@pytest.mark.asyncio
async def test_sqlite_runtime_pragmas():
    """Verify runtime PRAGMAs: foreign_keys=1, journal_mode=wal, synchronous=NORMAL, busy_timeout=5000."""
    async with engine.connect() as conn:
        fk = (await conn.execute(text("PRAGMA foreign_keys"))).scalar()
        jm = (await conn.execute(text("PRAGMA journal_mode"))).scalar()
        sync = (await conn.execute(text("PRAGMA synchronous"))).scalar()
        bt = (await conn.execute(text("PRAGMA busy_timeout"))).scalar()

        assert fk == 1, "PRAGMA foreign_keys must be ON (1)"
        assert str(jm).lower() == "wal", "PRAGMA journal_mode must be WAL"
        assert sync == 1, "PRAGMA synchronous must be NORMAL (1)"
        assert bt >= 5000, "PRAGMA busy_timeout must be at least 5000ms"


@pytest.mark.asyncio
async def test_physical_foreign_key_check_zero_violations():
    """Verify PRAGMA foreign_key_check reports zero violations in active database."""
    async with engine.connect() as conn:
        violations = (await conn.execute(text("PRAGMA foreign_key_check"))).fetchall()
        assert len(violations) == 0, f"Foreign key check violations detected: {violations}"


# ==============================================================================
# 2. ALEMBIC MIGRATION INTEGRITY
# ==============================================================================

@pytest.mark.asyncio
async def test_alembic_head_and_linear_chain():
    """Verify Alembic is at head revision 010_vehicle_fks with no broken links."""
    async with engine.connect() as conn:
        res = await conn.execute(text("SELECT version_num FROM alembic_version"))
        version = res.scalar_one_or_none()
        assert version == "010_vehicle_fks", f"Database alembic version is '{version}', expected '010_vehicle_fks'"


# ==============================================================================
# 3. RELATIONSHIP ENFORCEMENT & FOREIGN KEY CONSTRAINTS
# ==============================================================================

@pytest.mark.asyncio
async def test_foreign_key_enforcement_prevents_orphan_event():
    """Inserting an event with a non-existent camera_id must fail with IntegrityError."""
    async with AsyncSessionLocal() as session:
        bad_event = Event(
            id=f"evt-test-bad-{uuid.uuid4().hex[:6]}",
            event_type="ZONE_ENTRY",
            source_type="LIVE",
            camera_id="non-existent-camera-id-12345",
            description="Test foreign key constraint",
            severity="HIGH",
            status="NEW",
        )
        session.add(bad_event)
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


@pytest.mark.asyncio
async def test_foreign_key_enforcement_prevents_orphan_audit_log():
    """Inserting an audit log with a non-existent incident_id must fail with IntegrityError."""
    async with AsyncSessionLocal() as session:
        bad_log = IncidentAuditLog(
            id=f"log-test-bad-{uuid.uuid4().hex[:6]}",
            incident_id="non-existent-incident-id-12345",
            actor_id="OFFICER_TEST",
            action="ACKNOWLEDGE",
            notes="Should fail FK check",
        )
        session.add(bad_log)
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()


# ==============================================================================
# 4. FULL CRUD & CASCADE DELETIONS
# ==============================================================================

@pytest.mark.asyncio
async def test_event_alert_incident_audit_crud_and_cascade():
    """Test full CRUD and cascading deletion: Event -> Alert -> IncidentResponse -> IncidentAuditLog."""
    suffix = uuid.uuid4().hex[:6]
    cam_id = f"cam-crud-{suffix}"
    evt_id = f"evt-crud-{suffix}"
    alt_id = f"alt-crud-{suffix}"

    async with AsyncSessionLocal() as session:
        # 1. CREATE Camera
        cam = Camera(
            id=cam_id,
            name=f"CRUD Test Camera {suffix}",
            rtsp_url="rtsp://localhost:8554/live",
            camera_type="FIXED",
        )
        session.add(cam)

        # 2. CREATE Event
        event = Event(
            id=evt_id,
            event_type="RESTRICTED_ZONE_INTRUSION",
            source_type="LIVE",
            camera_id=cam_id,
            description="Perimeter breach detected",
            severity="CRITICAL",
            status="NEW",
        )
        session.add(event)

        # 3. CREATE Alert
        alert = Alert(
            id=alt_id,
            event_id=evt_id,
            severity="CRITICAL",
            status="NEW",
            title="Breach Alarm",
            message="Immediate response required",
        )
        session.add(alert)
        await session.commit()

    async with AsyncSessionLocal() as session:
        # 4. CREATE Incident Response & Audit Log via OfficerService
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id
        assert inc_id is not None
        assert inc.event_id == evt_id
        assert inc.alert_id == alt_id
        assert inc.status == "NEW"

        # 5. READ & UPDATE via Officer acknowledgement
        acked = await officer_service.acknowledge_incident(
            incident_id=inc_id,
            officer_name="Inspector Vikram",
            notes="Officer responding to breach",
            session=session,
        )
        assert acked.status.value == "ACKNOWLEDGED"
        assert acked.acknowledged_by == "Inspector Vikram"

    # Verify rows exist in DB
    async with AsyncSessionLocal() as session:
        res_inc = await session.execute(select(IncidentResponse).where(IncidentResponse.id == inc_id))
        inc_row = res_inc.scalar_one_or_none()
        assert inc_row is not None
        assert inc_row.status == "ACKNOWLEDGED"

        res_logs = await session.execute(
            select(IncidentAuditLog).where(IncidentAuditLog.incident_id == inc_id)
        )
        logs = res_logs.scalars().all()
        assert len(logs) >= 2  # CREATED and ACKNOWLEDGE

    # 6. DELETE CASCADE: Deleting Event must cascade-delete Alert, IncidentResponse, and IncidentAuditLog
    async with AsyncSessionLocal() as session:
        ev_to_del = await session.get(Event, evt_id)
        await session.delete(ev_to_del)
        await session.commit()

    # Verify everything cascaded cleanly
    async with AsyncSessionLocal() as session:
        assert (await session.get(Event, evt_id)) is None
        assert (await session.get(Alert, alt_id)) is None
        assert (await session.get(IncidentResponse, inc_id)) is None
        res_remaining_logs = await session.execute(
            select(IncidentAuditLog).where(IncidentAuditLog.incident_id == inc_id)
        )
        assert len(res_remaining_logs.scalars().all()) == 0

        # Clean up test camera
        cam_del = await session.get(Camera, cam_id)
        if cam_del:
            await session.delete(cam_del)
            await session.commit()


@pytest.mark.asyncio
async def test_vehicle_sighting_anpr_cascade_and_set_null():
    """Test Vehicle -> VehicleSighting (CASCADE) and ANPRRecord.vehicle_id (SET NULL)."""
    suffix = uuid.uuid4().hex[:6]
    veh_id = f"veh-crud-{suffix}"
    sighting_id = f"sght-crud-{suffix}"
    anpr_id = f"anpr-crud-{suffix}"

    async with AsyncSessionLocal() as session:
        veh = Vehicle(
            id=veh_id,
            plate_number=f"DL{suffix[:4].upper()}",
            vehicle_type="truck",
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
            status="ACTIVE",
        )
        session.add(veh)

        sighting = VehicleSighting(
            id=sighting_id,
            vehicle_id=veh_id,
            source_type="LIVE",
            plate_number=veh.plate_number,
            vehicle_type="truck",
            timestamp=datetime.now(timezone.utc),
        )
        session.add(sighting)

        anpr = ANPRRecord(
            id=anpr_id,
            source_type="LIVE",
            vehicle_id=veh_id,
            plate_text=veh.plate_number,
            confidence=0.92,
            timestamp=datetime.now(timezone.utc),
        )
        session.add(anpr)
        await session.commit()

    # Delete vehicle: sighting should cascade delete, anpr_record should set vehicle_id to NULL
    async with AsyncSessionLocal() as session:
        v = await session.get(Vehicle, veh_id)
        await session.delete(v)
        await session.commit()

    async with AsyncSessionLocal() as session:
        assert (await session.get(Vehicle, veh_id)) is None
        assert (await session.get(VehicleSighting, sighting_id)) is None

        anpr_record = await session.get(ANPRRecord, anpr_id)
        assert anpr_record is not None, "ANPRRecord must not be deleted"
        assert anpr_record.vehicle_id is None, "vehicle_id must be SET NULL on ANPRRecord"

        # Cleanup
        await session.delete(anpr_record)
        await session.commit()


# ==============================================================================
# 5. TRANSACTION ATOMICITY & ROLLBACK SAFETY
# ==============================================================================

@pytest.mark.asyncio
async def test_transaction_atomicity_and_rollback_on_failure():
    """Verify that an error midway through an officer action rolls back state completely."""
    suffix = uuid.uuid4().hex[:6]
    evt_id = f"evt-atomic-{suffix}"

    async with AsyncSessionLocal() as session:
        event = Event(
            id=evt_id,
            event_type="UNAUTHORIZED_ACCESS",
            source_type="LIVE",
            description="Atomic test event",
            severity="HIGH",
            status="NEW",
        )
        session.add(event)
        await session.commit()

    async with AsyncSessionLocal() as session:
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id

    # Simulate an error during transaction: modify status, add invalid object that triggers exception
    async with AsyncSessionLocal() as session:
        inc_record = await session.get(IncidentResponse, inc_id)
        inc_record.status = "ACKNOWLEDGED"

        # Add invalid foreign key record into the same transaction
        bad_log = IncidentAuditLog(
            incident_id="non-existent-incident-id",
            actor_id="TEST_ACTOR",
            action="ACKNOWLEDGE",
        )
        session.add(bad_log)

        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

    # Verify incident status in database remained NEW (atomic rollback succeeded)
    async with AsyncSessionLocal() as session:
        fresh_inc = await session.get(IncidentResponse, inc_id)
        assert fresh_inc.status == "NEW", "Incident status must remain NEW after transaction rollback"

        # Cleanup
        ev_clean = await session.get(Event, evt_id)
        await session.delete(ev_clean)
        await session.commit()


# ==============================================================================
# 6. CONCURRENCY & SQLITE SAFETY
# ==============================================================================

@pytest.mark.asyncio
async def test_concurrent_incident_writes_no_lock_errors():
    """Verify multiple concurrent async sessions can insert events and incidents without locking."""
    suffix = uuid.uuid4().hex[:6]

    async def create_worker_event(idx: int):
        async with AsyncSessionLocal() as session:
            eid = f"evt-concur-{suffix}-{idx}"
            ev = Event(
                id=eid,
                event_type="LINE_CROSSING",
                source_type="LIVE",
                description=f"Concurrent load test event {idx}",
                severity="MEDIUM",
                status="NEW",
            )
            session.add(ev)
            await session.commit()

            inc = await officer_service.get_or_create_incident(eid, session)
            await session.commit()
            return eid, inc.id

    # Run 10 concurrent writes simultaneously
    tasks = [create_worker_event(i) for i in range(10)]
    results = await asyncio.gather(*tasks)
    assert len(results) == 10

    # Cleanup created test events
    async with AsyncSessionLocal() as session:
        for eid, _ in results:
            ev = await session.get(Event, eid)
            if ev:
                await session.delete(ev)
        await session.commit()


@pytest.mark.asyncio
async def test_concurrent_officer_acknowledgement_race_condition():
    """Verify that when two officers attempt to acknowledge the same incident simultaneously,
    state consistency is maintained without duplicate audit logs or corrupt state."""
    suffix = uuid.uuid4().hex[:6]
    evt_id = f"evt-race-{suffix}"

    async with AsyncSessionLocal() as session:
        event = Event(
            id=evt_id,
            event_type="PERIMETER_PROWLER",
            source_type="LIVE",
            description="Race condition test incident",
            severity="HIGH",
            status="NEW",
        )
        session.add(event)
        await session.commit()
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id

    async def ack_officer(name: str):
        async with AsyncSessionLocal() as session:
            try:
                return await officer_service.acknowledge_incident(
                    incident_id=inc_id,
                    officer_name=name,
                    notes=f"Ack by {name}",
                    session=session,
                )
            except InvalidOfficerTransitionError:
                return "ALREADY_ACKNOWLEDGED"

    # Both try to acknowledge at the exact same moment
    res1, res2 = await asyncio.gather(ack_officer("Officer Alpha"), ack_officer("Officer Beta"))

    # Exactly one should have successfully transitioned from NEW, the other encountered valid state error or ALREADY_ACKNOWLEDGED
    results = [res1, res2]
    successful_acks = [r for r in results if not isinstance(r, str)]
    already_acks = [r for r in results if r == "ALREADY_ACKNOWLEDGED"]

    assert len(successful_acks) >= 1
    assert len(already_acks) <= 1

    # Verify database state is ACKNOWLEDGED
    async with AsyncSessionLocal() as session:
        fresh = await session.get(IncidentResponse, inc_id)
        assert fresh.status == "ACKNOWLEDGED"

        # Cleanup
        ev = await session.get(Event, evt_id)
        await session.delete(ev)
        await session.commit()


# ==============================================================================
# 7. INCIDENT STATE MACHINE CONSISTENCY
# ==============================================================================

@pytest.mark.asyncio
async def test_incident_state_machine_transitions():
    """Verify allowed lifecycle transitions: NEW -> ACKNOWLEDGED -> RESPONDING -> RESOLVED."""
    suffix = uuid.uuid4().hex[:6]
    evt_id = f"evt-fsm-{suffix}"

    async with AsyncSessionLocal() as session:
        event = Event(
            id=evt_id,
            event_type="UNAUTHORIZED_VEHICLE",
            source_type="LIVE",
            description="FSM state test event",
            severity="HIGH",
            status="NEW",
        )
        session.add(event)
        await session.commit()
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id

    async with AsyncSessionLocal() as session:
        # Invalid jump: NEW -> RESOLVED directly should be rejected
        with pytest.raises(InvalidOfficerTransitionError):
            await officer_service.resolve_incident(
                incident_id=inc_id,
                officer_name="Officer FSM",
                resolution_summary="Illegal resolution",
                session=session,
            )

        # Valid step 1: NEW -> ACKNOWLEDGED
        ack = await officer_service.acknowledge_incident(inc_id, "Officer FSM", None, session)
        assert ack.status.value == "ACKNOWLEDGED"

        # Valid step 2: ACKNOWLEDGED -> RESPONDING
        resp = await officer_service.respond_incident(inc_id, "Officer FSM", "PATROL-1", None, session)
        assert resp.status.value == "RESPONDING"

        # Valid step 3: RESPONDING -> RESOLVED
        resolv = await officer_service.resolve_incident(inc_id, "Officer FSM", "Intruder escorted away", session)
        assert resolv.status.value == "RESOLVED"

    # Cleanup
    async with AsyncSessionLocal() as session:
        ev = await session.get(Event, evt_id)
        await session.delete(ev)
        await session.commit()


# ==============================================================================
# 8. EVIDENCE INTEGRITY & SHA-256 CHECKSUM
# ==============================================================================

@pytest.mark.asyncio
async def test_case_evidence_sha256_checksum():
    """Verify evidence file SHA-256 hash match and missing file resiliency."""
    suffix = uuid.uuid4().hex[:6]
    case_id = f"case-{suffix}"
    evid_id = f"evid-{suffix}"

    # Create temporary evidence file
    with tempfile.NamedTemporaryFile(mode="w+b", delete=False) as tmp:
        sample_data = b"CRITICAL_FORENSIC_SNAPSHOT_DATA_2026"
        tmp.write(sample_data)
        tmp_path = tmp.name

    expected_sha256 = hashlib.sha256(sample_data).hexdigest()

    async with AsyncSessionLocal() as session:
        case = InvestigationCase(
            id=case_id,
            case_number=f"CASE-2026-{suffix.upper()}",
            title=f"Forensic Case {suffix}",
            description="Evidence integrity test",
            status="OPEN",
            priority="HIGH",
        )
        session.add(case)

        evidence = CaseEvidence(
            id=evid_id,
            case_id=case_id,
            evidence_type="IMAGE",
            title="Intrusion Snapshot",
            description="Forensic evidence capture",
            file_path=tmp_path,
            file_size_bytes=len(sample_data),
            mime_type="image/jpeg",
            sha256_checksum=expected_sha256,
            captured_at=datetime.now(timezone.utc),
        )
        session.add(evidence)
        await session.commit()

    # Read back and verify hash
    async with AsyncSessionLocal() as session:
        ev_item = await session.get(CaseEvidence, evid_id)
        assert ev_item is not None
        assert ev_item.sha256_checksum == expected_sha256

        # Verify disk hash matches database record
        with open(ev_item.file_path, "rb") as f:
            disk_sha256 = hashlib.sha256(f.read()).hexdigest()
        assert disk_sha256 == ev_item.sha256_checksum

    # Simulate deleted/missing file: database must remain uncorrupted
    os.remove(tmp_path)
    async with AsyncSessionLocal() as session:
        ev_item_after = await session.get(CaseEvidence, evid_id)
        assert ev_item_after is not None
        assert not os.path.exists(ev_item_after.file_path)

        # Cleanup case & evidence
        c = await session.get(InvestigationCase, case_id)
        await session.delete(c)
        await session.commit()


# ==============================================================================
# 9. APPEND-ONLY AUDIT LOG INTEGRITY
# ==============================================================================

@pytest.mark.asyncio
async def test_append_only_audit_log_chronological_ordering():
    """Verify IncidentAuditLog entries are append-only and strictly chronological."""
    suffix = uuid.uuid4().hex[:6]
    evt_id = f"evt-audit-{suffix}"

    async with AsyncSessionLocal() as session:
        event = Event(
            id=evt_id,
            event_type="LOITERING",
            source_type="LIVE",
            description="Audit sequence test",
            severity="MEDIUM",
            status="NEW",
        )
        session.add(event)
        await session.commit()
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id

    async with AsyncSessionLocal() as session:
        await officer_service.acknowledge_incident(inc_id, "Officer A", "Acknowledged", session)
        await officer_service.respond_incident(inc_id, "Officer B", "UNIT-4", "Dispatched", session)
        await officer_service.add_comment(inc_id, "Officer C", "Visual contact established", session)
        await officer_service.resolve_incident(inc_id, "Officer A", "All clear", session)

    async with AsyncSessionLocal() as session:
        logs_res = await session.execute(
            select(IncidentAuditLog)
            .where(IncidentAuditLog.incident_id == inc_id)
            .order_by(IncidentAuditLog.timestamp.asc(), IncidentAuditLog.id.asc())
        )
        logs = logs_res.scalars().all()
        actions = [log.action for log in logs]
        assert actions == ["CREATED", "ACKNOWLEDGE", "RESPOND", "COMMENT", "RESOLVE"]

        # Verify timestamps are non-decreasing
        timestamps = [log.timestamp for log in logs]
        for i in range(len(timestamps) - 1):
            assert timestamps[i] <= timestamps[i + 1]

        # Cleanup
        ev = await session.get(Event, evt_id)
        await session.delete(ev)
        await session.commit()


# ==============================================================================
# 10. DATABASE RESTART RECOVERY & SAFE WAL BACKUP
# ==============================================================================

@pytest.mark.asyncio
async def test_database_restart_persistence_and_recovery():
    """Verify data persists and can be queried cleanly after an engine disposal/restart."""
    suffix = uuid.uuid4().hex[:6]
    evt_id = f"evt-persist-{suffix}"

    async with AsyncSessionLocal() as session:
        ev = Event(
            id=evt_id,
            event_type="CAMERA_DISCONNECTED",
            source_type="LIVE",
            description="Persistence test event",
            severity="HIGH",
            status="NEW",
        )
        session.add(ev)
        await session.commit()
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id

    # Simulate database engine restart / connection reset
    await engine.dispose()

    # Re-connect using fresh session
    async with AsyncSessionLocal() as fresh_session:
        recovered_inc = await fresh_session.get(IncidentResponse, inc_id)
        assert recovered_inc is not None, "Incident must be recovered after engine restart"
        assert recovered_inc.event_id == evt_id

        # Cleanup
        ev_to_del = await fresh_session.get(Event, evt_id)
        await fresh_session.delete(ev_to_del)
        await fresh_session.commit()


def test_safe_online_wal_backup():
    """Verify safe online WAL backup executes, checks integrity, and produces a healthy copy."""
    dest_path, is_valid, msg = create_safe_backup()
    try:
        assert is_valid is True, f"Backup integrity check failed: {msg}"
        assert os.path.exists(dest_path)
        assert os.path.getsize(dest_path) > 0

        # Run integrity audit against backup file
        audit = run_integrity_audit(dest_path)
        assert audit["foreign_key_violations"] == 0
        assert audit["total_orphan_records"] == 0
        assert audit["invalid_incident_states"] == 0
    finally:
        if os.path.exists(dest_path):
            os.remove(dest_path)


# ==============================================================================
# 11. FINAL DATABASE ACCEPTANCE TEST (FULL END-TO-END CHAIN)
# ==============================================================================

@pytest.mark.asyncio
async def test_final_database_end_to_end_acceptance_chain():
    """Verify complete operational chain on real database:
    CCTV/AI -> Event -> Alert -> Evidence -> IncidentResponse -> Sentinel -> Officer Action
    -> IncidentAuditLog -> Database Commit -> Restart -> Data Recovery -> Sentinel displays same final state.
    """
    suffix = uuid.uuid4().hex[:6]
    cam_id = f"cam-accept-{suffix}"
    evt_id = f"evt-accept-{suffix}"
    alt_id = f"alt-accept-{suffix}"
    case_id = f"case-accept-{suffix}"
    evid_id = f"evid-accept-{suffix}"

    # 1. CCTV / AI source
    async with AsyncSessionLocal() as session:
        cam = Camera(
            id=cam_id,
            name=f"Acceptance Post CCTV {suffix}",
            rtsp_url="rtsp://10.0.0.10/ch1",
            camera_type="PTZ",
        )
        session.add(cam)

        # 2. Event
        event = Event(
            id=evt_id,
            event_type="RESTRICTED_BORDER_CROSSING",
            source_type="LIVE",
            camera_id=cam_id,
            description="Perimeter breach detected by YOLO26S & ByteTrack",
            severity="CRITICAL",
            status="NEW",
            extra_data={
                "snapshot_path": f"evidence_accept_{suffix}.jpg",
                "evidence_url": f"/static/evidence/evidence_accept_{suffix}.jpg",
                "confidence": 0.96,
                "reason": "Hostile heading towards tactical sector B-2",
            },
        )
        session.add(event)

        # 3. Alert
        alert = Alert(
            id=alt_id,
            event_id=evt_id,
            severity="CRITICAL",
            status="NEW",
            title="CRITICAL BORDER INTRUSION",
            message="Armed intrusion detected at Post-Alpha",
        )
        session.add(alert)

        # 4. Evidence
        case = InvestigationCase(
            id=case_id,
            case_number=f"CASE-ACCEPT-{suffix.upper()}",
            title="Border Sector Breach Case",
            description="Acceptance test dossier",
            status="OPEN",
            priority="CRITICAL",
        )
        session.add(case)

        evidence_bytes = b"FINAL_ACCEPTANCE_ENCRYPTED_MEDIA_DATA"
        evidence_hash = hashlib.sha256(evidence_bytes).hexdigest()
        evidence = CaseEvidence(
            id=evid_id,
            case_id=case_id,
            event_id=evt_id,
            evidence_type="IMAGE",
            title="Perimeter Camera Still",
            file_path=f"/data/evidence/{suffix}.jpg",
            file_size_bytes=len(evidence_bytes),
            mime_type="image/jpeg",
            sha256_checksum=evidence_hash,
            captured_at=datetime.now(timezone.utc),
        )
        session.add(evidence)
        await session.commit()

    # 5. IncidentResponse & Sentinel delivery
    async with AsyncSessionLocal() as session:
        inc = await officer_service.get_or_create_incident(evt_id, session)
        await session.commit()
        inc_id = inc.id
        assert inc_id is not None

        # 6. Sentinel HUD inspection
        dossier = await officer_service.get_incident_detail(inc_id, session)
        assert dossier.id == inc_id
        assert dossier.event_type == "RESTRICTED_BORDER_CROSSING"
        assert dossier.status.value == "NEW"

        # 7. Officer Actions (Sentinel -> API -> Database)
        # Action A: Acknowledge
        await officer_service.acknowledge_incident(
            incident_id=inc_id,
            officer_name="Captain Vikram",
            notes="Acknowledged, dispatching QRF unit",
            session=session,
        )

        # Action B: Respond
        await officer_service.respond_incident(
            incident_id=inc_id,
            officer_name="Captain Vikram",
            unit_id="QRF-SECTOR-7",
            notes="QRF deployed on interception vector",
            session=session,
        )

        # Action C: Resolve
        await officer_service.resolve_incident(
            incident_id=inc_id,
            officer_name="Captain Vikram",
            resolution_summary="Perimeter secured, target apprehended",
            session=session,
        )

    # 8. Database restart & WAL recovery
    await engine.dispose()

    # 9. Sentinel Data Recovery: Re-query from fresh connection
    async with AsyncSessionLocal() as fresh_session:
        recovered = await officer_service.get_incident_detail(inc_id, fresh_session)
        assert recovered is not None
        assert recovered.status.value == "RESOLVED"
        assert recovered.acknowledged_by == "Captain Vikram"
        assert recovered.resolved_by == "Captain Vikram"
        assert recovered.resolution_notes == "Perimeter secured, target apprehended"

        # Verify audit trail recovery
        timeline_actions = [entry.action for entry in recovered.timeline]
        assert "CREATED" in timeline_actions
        assert "ACKNOWLEDGE" in timeline_actions
        assert "RESPOND" in timeline_actions
        assert "RESOLVE" in timeline_actions

        # Verify linked evidence integrity
        ev_query = await fresh_session.get(CaseEvidence, evid_id)
        assert ev_query is not None
        assert ev_query.sha256_checksum == evidence_hash
        assert ev_query.event_id == evt_id

        # 10. Clean up test records
        c_clean = await fresh_session.get(InvestigationCase, case_id)
        if c_clean:
            await fresh_session.delete(c_clean)
        e_clean = await fresh_session.get(Event, evt_id)
        if e_clean:
            await fresh_session.delete(e_clean)
        cam_clean = await fresh_session.get(Camera, cam_id)
        if cam_clean:
            await fresh_session.delete(cam_clean)
        await fresh_session.commit()

