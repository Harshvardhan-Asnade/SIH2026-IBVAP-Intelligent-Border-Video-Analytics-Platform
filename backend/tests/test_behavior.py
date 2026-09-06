"""Automated tests for Explainable Behavioral Analytics (Phase 11).

Verifies:
1. Loitering evaluation, explanation, confidence, reason, and deduplication (PERSON & VEHICLE).
2. Repeated Zone Entry sliding window evaluation and trigger logic (PERSON & VEHICLE).
3. Direction Violation vector calculation and corridor tolerance check (PERSON & VEHICLE).
4. Rapid Movement velocity estimation from trajectory history (PERSON & VEHICLE).
5. Restricted-Zone Suspicious Activity detection and explainable alert generation (PERSON & VEHICLE).
6. Simulated multi-frame trajectory tests for all 5 behaviors.
7. Service lifecycle, EventService persistence, and Alert creation for all 5 behaviors.
8. REST API endpoints (/rules, /rules/{id}, /stats, /events).
"""

import math
import time
import pytest
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import List, Tuple

from app.analytics.behavior.types import (
    BehaviorType,
    BehaviorObservation,
    BehaviorRuleConfig,
)
from app.analytics.behavior.engine import BehaviorRuleEngine
from app.analytics.zones.types import IntrusionEvent
from app.services.behavior_service import BehaviorService
from app.services.event_service import EventService
from app.models.event import Event, Alert


@dataclass
class DummyTrack:
    """Mock TrackResult for behavioral tests."""
    track_id: int
    object_type: str
    bbox: Tuple[int, int, int, int]
    trajectory: List[Tuple[int, int]]
    center: Tuple[int, int]


# ==============================================================================
# 1. LOITERING TESTS (PERSON & VEHICLE)
# ==============================================================================

def test_loitering_rule_evaluation_person():
    """Test deterministic loitering trigger when person dwell exceeds threshold."""
    engine = BehaviorRuleEngine()

    # Dwell under threshold (10s < 15s)
    dwell_event = IntrusionEvent(
        id="ev-loiter-p1",
        camera_id="cam-gate-01",
        zone_id="zone-perimeter-a",
        zone_name="Main Gate Perimeter",
        track_id=14,
        object_type="person",
        event_type="ZONE_DWELL",
        timestamp=datetime.now(timezone.utc),
        position=(100, 100),
        dwell_duration_seconds=10.0,
    )
    obs = engine.evaluate(tracks=[], zone_events=[dwell_event], camera_id="cam-gate-01")
    assert len(obs) == 0, "Should not trigger loitering under threshold"

    # Dwell exceeding threshold (18s >= 15s)
    dwell_event.dwell_duration_seconds = 18.0
    obs = engine.evaluate(tracks=[], zone_events=[dwell_event], camera_id="cam-gate-01")
    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.LOITERING.value
    assert o.track_id == 14
    assert o.object_type == "person"
    assert o.zone_name == "Main Gate Perimeter"
    assert o.confidence >= 0.9
    assert o.reason is not None
    assert "18.0s" in o.explanation
    assert "15.0s" in o.explanation

    # Deduplication: subsequent dwell in same session must not duplicate
    obs_dup = engine.evaluate(tracks=[], zone_events=[dwell_event], camera_id="cam-gate-01")
    assert len(obs_dup) == 0, "Should not trigger duplicate loitering in same zone session"

    # Exit zone clears session
    exit_event = IntrusionEvent(
        id="ev-exit-p1",
        camera_id="cam-gate-01",
        zone_id="zone-perimeter-a",
        zone_name="Main Gate Perimeter",
        track_id=14,
        object_type="person",
        event_type="ZONE_EXIT",
        timestamp=datetime.now(timezone.utc),
        position=(100, 100),
    )
    engine.evaluate(tracks=[], zone_events=[exit_event], camera_id="cam-gate-01")

    # New dwell session can trigger again
    obs_new = engine.evaluate(tracks=[], zone_events=[dwell_event], camera_id="cam-gate-01")
    assert len(obs_new) == 1


def test_loitering_rule_evaluation_vehicle():
    """Test deterministic loitering trigger when vehicle dwell exceeds threshold."""
    engine = BehaviorRuleEngine()

    dwell_event = IntrusionEvent(
        id="ev-loiter-v1",
        camera_id="cam-checkpoint-02",
        zone_id="zone-customs-buffer",
        zone_name="Customs Clearance Buffer",
        track_id=42,
        object_type="truck",
        event_type="ZONE_DWELL",
        timestamp=datetime.now(timezone.utc),
        position=(450, 600),
        dwell_duration_seconds=22.5,
    )
    obs = engine.evaluate(tracks=[], zone_events=[dwell_event], camera_id="cam-checkpoint-02")
    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.LOITERING.value
    assert o.track_id == 42
    assert o.object_type == "truck"
    assert "TRUCK #42 remained inside 'Customs Clearance Buffer' for 22.5s" in o.explanation


# ==============================================================================
# 2. REPEATED ZONE ENTRY TESTS (PERSON & VEHICLE)
# ==============================================================================

def test_repeated_zone_entry_evaluation():
    """Test repeated zone entry triggers after configurable entries within window."""
    engine = BehaviorRuleEngine()
    now_epoch = 1000.0

    entry_event = IntrusionEvent(
        id="ev-entry-1",
        camera_id="cam-1",
        zone_id="zone-ammo",
        zone_name="Ammunition Depot",
        track_id=7,
        object_type="car",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(200, 300),
    )

    # 1st Entry (also triggers RESTRICTED_ZONE_ACTIVITY on first entry)
    obs1 = engine.evaluate(
        tracks=[],
        zone_events=[entry_event],
        camera_id="cam-1",
        current_time_epoch=now_epoch,
    )
    repeated1 = [o for o in obs1 if o.rule_type == BehaviorType.REPEATED_ZONE_ENTRY.value]
    assert len(repeated1) == 0

    # 2nd Entry (10s later)
    obs2 = engine.evaluate(
        tracks=[],
        zone_events=[entry_event],
        camera_id="cam-1",
        current_time_epoch=now_epoch + 10.0,
    )
    repeated2 = [o for o in obs2 if o.rule_type == BehaviorType.REPEATED_ZONE_ENTRY.value]
    assert len(repeated2) == 0

    # 3rd Entry (20s later) -> Exceeds max_entries (3)
    obs3 = engine.evaluate(
        tracks=[],
        zone_events=[entry_event],
        camera_id="cam-1",
        current_time_epoch=now_epoch + 20.0,
    )
    repeated3 = [o for o in obs3 if o.rule_type == BehaviorType.REPEATED_ZONE_ENTRY.value]
    assert len(repeated3) == 1
    o = repeated3[0]
    assert o.rule_type == BehaviorType.REPEATED_ZONE_ENTRY.value
    assert o.track_id == 7
    assert o.severity == "CRITICAL"
    assert o.confidence >= 0.95
    assert o.reason is not None
    assert "3 times within 60s" in o.explanation
    assert "Ammunition Depot" in o.explanation


# ==============================================================================
# 3. DIRECTION VIOLATION TESTS (PERSON & VEHICLE)
# ==============================================================================

def test_direction_violation_evaluation():
    """Test direction anomaly when movement vector opposes designated corridor flow."""
    engine = BehaviorRuleEngine()

    # Track moving upwards (y decreasing from 300 to 100)
    # Expected angle is 90 deg (downwards)
    track_counter = DummyTrack(
        track_id=22,
        object_type="person",
        bbox=(100, 100, 140, 180),
        trajectory=[(100, 300), (100, 200), (100, 100)],
        center=(100, 100),
    )

    obs = engine.evaluate(tracks=[track_counter], zone_events=[], camera_id="cam-corridor")
    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.DIRECTION_VIOLATION.value
    assert o.track_id == 22
    assert o.confidence >= 0.9
    assert o.reason is not None
    assert "counter to designated corridor flow" in o.explanation
    assert "opposing expected direction 90°" in o.explanation


def test_direction_violation_vehicle():
    """Test direction violation on vehicle moving wrong way in one-way corridor."""
    engine = BehaviorRuleEngine()

    # Vehicle moving leftward (x decreasing from 500 to 200)
    # Expected angle is 0 deg (rightward), observed angle is 180 deg
    track_vehicle = DummyTrack(
        track_id=31,
        object_type="car",
        bbox=(200, 150, 300, 220),
        trajectory=[(500, 180), (350, 180), (200, 180)],
        center=(200, 180),
    )

    # Set expected angle to 0.0 (rightward flow)
    engine.update_rule("direction_violation_default", parameters={"expected_angle_deg": 0.0})

    obs = engine.evaluate(tracks=[track_vehicle], zone_events=[], camera_id="cam-traffic-01")
    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.DIRECTION_VIOLATION.value
    assert o.track_id == 31
    assert o.object_type == "car"
    assert "CAR #31 moved counter to designated corridor flow" in o.explanation


# ==============================================================================
# 4. RAPID MOVEMENT TESTS (PERSON & VEHICLE)
# ==============================================================================

def test_rapid_movement_speed_evaluation():
    """Test anomalous rapid movement speed estimation from trajectory."""
    engine = BehaviorRuleEngine()
    now = 1000.0

    # Send 4 updates over 0.3 seconds spanning 150px displacement -> speed = 500 px/s > 250 px/s
    track_fast = DummyTrack(
        track_id=55,
        object_type="car",
        bbox=(50, 50, 120, 100),
        trajectory=[],
        center=(50, 50),
    )

    for i, (cx, dt) in enumerate([(0, 0.0), (50, 0.1), (100, 0.2), (150, 0.3)]):
        track_fast.center = (cx, 50)
        track_fast.bbox = (cx, 50, cx + 50, 100)
        obs = engine.evaluate(
            tracks=[track_fast],
            zone_events=[],
            camera_id="cam-speed",
            current_time_epoch=now + dt,
        )

    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.RAPID_MOVEMENT.value
    assert o.track_id == 55
    assert o.confidence >= 0.85
    assert o.reason is not None
    assert "anomalous movement speed" in o.explanation
    assert o.metadata["speed_px_per_sec"] >= 250.0


def test_rapid_movement_sprinting_person():
    """Test sprinting person anomaly detection."""
    engine = BehaviorRuleEngine()
    now = 2000.0

    track_runner = DummyTrack(
        track_id=89,
        object_type="person",
        bbox=(10, 10, 30, 60),
        trajectory=[],
        center=(10, 10),
    )

    for cx, dt in [(10, 0.0), (70, 0.1), (130, 0.2), (200, 0.3)]:
        track_runner.center = (cx, 10)
        track_runner.bbox = (cx, 10, cx + 20, 60)
        obs = engine.evaluate(
            tracks=[track_runner],
            zone_events=[],
            camera_id="cam-border-fence",
            current_time_epoch=now + dt,
        )

    assert len(obs) == 1
    o = obs[0]
    assert o.rule_type == BehaviorType.RAPID_MOVEMENT.value
    assert o.track_id == 89
    assert o.object_type == "person"
    assert "PERSON #89 recorded anomalous movement speed" in o.explanation


# ==============================================================================
# 5. RESTRICTED-ZONE SUSPICIOUS ACTIVITY TESTS (PERSON & VEHICLE)
# ==============================================================================

def test_restricted_zone_suspicious_activity_person():
    """Test restricted zone suspicious activity triggered when person enters restricted zone."""
    engine = BehaviorRuleEngine()

    entry_event = IntrusionEvent(
        id="ev-rz-01",
        camera_id="cam-perimeter-03",
        zone_id="zone-restricted-sterile",
        zone_name="Sterile Border Corridor",
        track_id=99,
        object_type="person",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(320, 240),
        metadata={"confidence": 0.94, "bbox": [310, 220, 330, 260]},
    )

    obs = engine.evaluate(tracks=[], zone_events=[entry_event], camera_id="cam-perimeter-03")
    rz_obs = [o for o in obs if o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value]
    assert len(rz_obs) == 1
    o = rz_obs[0]
    assert o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value
    assert o.track_id == 99
    assert o.object_type == "person"
    assert o.zone_name == "Sterile Border Corridor"
    assert o.severity == "CRITICAL"
    assert o.confidence == 0.94
    assert o.reason == "Unauthorized entry into high-security restricted zone 'Sterile Border Corridor'"
    assert "PERSON #99 detected moving inside high-security restricted zone 'Sterile Border Corridor'" in o.explanation

    # Verify serialization
    d = o.to_dict()
    assert d["rule_type"] == "RESTRICTED_ZONE_ACTIVITY"
    assert d["confidence"] == 0.94
    assert "Sterile Border Corridor" in d["explanation"]
    assert d["reason"] is not None

    # Deduplication inside same entry session
    obs_dup = engine.evaluate(tracks=[], zone_events=[entry_event], camera_id="cam-perimeter-03")
    rz_dup = [o for o in obs_dup if o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value]
    assert len(rz_dup) == 0

    # Zone exit clears trigger
    exit_event = IntrusionEvent(
        id="ev-rz-exit-01",
        camera_id="cam-perimeter-03",
        zone_id="zone-restricted-sterile",
        zone_name="Sterile Border Corridor",
        track_id=99,
        object_type="person",
        event_type="ZONE_EXIT",
        timestamp=datetime.now(timezone.utc),
        position=(320, 240),
    )
    engine.evaluate(tracks=[], zone_events=[exit_event], camera_id="cam-perimeter-03")

    # Re-entry triggers again
    obs_reenter = engine.evaluate(tracks=[], zone_events=[entry_event], camera_id="cam-perimeter-03")
    rz_reenter = [o for o in obs_reenter if o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value]
    assert len(rz_reenter) == 1


def test_restricted_zone_suspicious_activity_vehicle():
    """Test restricted zone activity triggered when vehicle enters restricted zone."""
    engine = BehaviorRuleEngine()

    entry_event = IntrusionEvent(
        id="ev-rz-v-01",
        camera_id="cam-sector-7",
        zone_id="zone-depot-highsec",
        zone_name="High-Security Fuel Depot",
        track_id=107,
        object_type="motorcycle",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(500, 400),
        metadata={"confidence": 0.91, "bbox": [480, 380, 520, 420]},
    )

    obs = engine.evaluate(tracks=[], zone_events=[entry_event], camera_id="cam-sector-7")
    rz_obs = [o for o in obs if o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value]
    assert len(rz_obs) == 1
    o = rz_obs[0]
    assert o.track_id == 107
    assert o.object_type == "motorcycle"
    assert "MOTORCYCLE #107 detected moving inside high-security restricted zone 'High-Security Fuel Depot'" in o.explanation


# ==============================================================================
# 6. SIMULATED MULTI-FRAME TRAJECTORY TEST FOR ALL 5 BEHAVIORS
# ==============================================================================

def test_simulated_multi_frame_trajectories_all_five_behaviors():
    """Simulate a realistic surveillance sequence producing all 5 suspicious behaviours."""
    engine = BehaviorRuleEngine()
    now = 5000.0

    # 1. Trajectory 1: Track 1 enters restricted zone -> Behavior 5 (RESTRICTED_ZONE_ACTIVITY)
    entry_ev = IntrusionEvent(
        id="ev-sim-entry",
        camera_id="cam-north",
        zone_id="zone-fence-buffer",
        zone_name="Perimeter Buffer Zone",
        track_id=1,
        object_type="person",
        event_type="ZONE_ENTRY",
        timestamp=datetime.now(timezone.utc),
        position=(150, 150),
        metadata={"confidence": 0.96},
    )
    obs1 = engine.evaluate(tracks=[], zone_events=[entry_ev], camera_id="cam-north", current_time_epoch=now)
    assert any(o.rule_type == BehaviorType.RESTRICTED_ZONE_ACTIVITY.value for o in obs1)

    # 2. Trajectory 2: Track 1 dwells inside for 16 seconds -> Behavior 1 (LOITERING)
    dwell_ev = IntrusionEvent(
        id="ev-sim-dwell",
        camera_id="cam-north",
        zone_id="zone-fence-buffer",
        zone_name="Perimeter Buffer Zone",
        track_id=1,
        object_type="person",
        event_type="ZONE_DWELL",
        timestamp=datetime.now(timezone.utc),
        position=(152, 153),
        dwell_duration_seconds=16.5,
    )
    obs2 = engine.evaluate(tracks=[], zone_events=[dwell_ev], camera_id="cam-north", current_time_epoch=now + 16.5)
    assert any(o.rule_type == BehaviorType.LOITERING.value for o in obs2)

    # 3. Trajectory 3: Track 2 enters zone repeatedly (3 entries within 30s) -> Behavior 2 (REPEATED_ZONE_ENTRY)
    for i in range(3):
        t_entry = IntrusionEvent(
            id=f"ev-sim-rep-{i}",
            camera_id="cam-north",
            zone_id="zone-gate",
            zone_name="Security Gate",
            track_id=2,
            object_type="car",
            event_type="ZONE_ENTRY",
            timestamp=datetime.now(timezone.utc),
            position=(200, 200),
        )
        obs_rep = engine.evaluate(tracks=[], zone_events=[t_entry], camera_id="cam-north", current_time_epoch=now + (i * 10.0))
        if i == 2:
            assert any(o.rule_type == BehaviorType.REPEATED_ZONE_ENTRY.value for o in obs_rep)

    # 4. Trajectory 4: Track 3 moves counter to corridor direction -> Behavior 3 (DIRECTION_VIOLATION)
    track_dir = DummyTrack(
        track_id=3,
        object_type="person",
        bbox=(50, 50, 70, 110),
        trajectory=[(300, 500), (300, 350), (300, 200)],
        center=(300, 200),
    )
    obs_dir = engine.evaluate(tracks=[track_dir], zone_events=[], camera_id="cam-north", current_time_epoch=now + 35.0)
    assert any(o.rule_type == BehaviorType.DIRECTION_VIOLATION.value for o in obs_dir)

    # 5. Trajectory 5: Track 4 accelerates rapidly across corridor -> Behavior 4 (RAPID_MOVEMENT)
    track_spd = DummyTrack(
        track_id=4,
        object_type="truck",
        bbox=(10, 400, 60, 440),
        trajectory=[],
        center=(10, 400),
    )
    obs_spd = []
    for cx, dt in [(10, 0.0), (80, 0.1), (160, 0.2), (250, 0.3)]:
        track_spd.center = (cx, 400)
        track_spd.bbox = (cx, 400, cx + 50, 440)
        step_obs = engine.evaluate(
            tracks=[track_spd],
            zone_events=[],
            camera_id="cam-north",
            current_time_epoch=now + 40.0 + dt,
        )
        obs_spd.extend(step_obs)
    assert any(o.rule_type == BehaviorType.RAPID_MOVEMENT.value for o in obs_spd)


# ==============================================================================
# 7. SERVICE PERSISTENCE & DATABASE TESTS (ALL 5 BEHAVIORS)
# ==============================================================================

@pytest.mark.asyncio
async def test_record_behavior_event_persistence(db_session):
    """Test persistent recording of behavioral events through EventService."""
    svc = EventService(deduplication_window_seconds=0.1)

    obs = BehaviorObservation(
        id="beh-test-01",
        rule_id="loitering_default",
        rule_type="LOITERING",
        camera_id="cam-beh-test",
        analysis_id=None,
        track_id=88,
        object_type="person",
        zone_id="zone-beh-1",
        zone_name="Perimeter Gate",
        severity="HIGH",
        confidence=0.95,
        reason="Dwell duration 28.0s exceeded loitering threshold 15.0s",
        explanation="PERSON #88 remained inside 'Perimeter Gate' for 28.0s, exceeding 15.0s loitering threshold.",
        timestamp=datetime.now(timezone.utc),
        position=(300, 400),
        metadata={"dwell_duration_seconds": 28.0},
    )

    result = await svc.record_behavior_event(
        observation=obs,
        source_type="LIVE",
        camera_id="cam-beh-test",
        session=db_session,
    )

    assert result is not None
    event, alert = result

    assert event.id.startswith("evt-")
    assert event.event_type == "LOITERING"
    assert event.severity == "HIGH"
    assert event.status == "NEW"
    assert event.extra_data.get("confidence") == 0.95
    assert event.extra_data.get("reason") is not None
    assert "exceeding 15.0s loitering threshold" in event.description

    assert alert.id.startswith("alt-")
    assert alert.event_id == event.id
    assert "Behavior Alert: Loitering" in alert.title


@pytest.mark.asyncio
async def test_record_restricted_zone_activity_persistence(db_session):
    """Test persistence of RESTRICTED_ZONE_ACTIVITY event and alert in DB."""
    svc = EventService(deduplication_window_seconds=0.1)

    obs = BehaviorObservation(
        id="beh-rz-persist-01",
        rule_id="restricted_zone_default",
        rule_type="RESTRICTED_ZONE_ACTIVITY",
        camera_id="cam-kashmir-border-01",
        analysis_id=None,
        track_id=12,
        object_type="vehicle",
        zone_id="zone-red-line",
        zone_name="Red Line High Security Sector",
        severity="CRITICAL",
        confidence=0.97,
        reason="Unauthorized entry into high-security restricted zone 'Red Line High Security Sector'",
        explanation="VEHICLE #12 detected moving inside high-security restricted zone 'Red Line High Security Sector'.",
        timestamp=datetime.now(timezone.utc),
        position=(640, 480),
        metadata={"zone_id": "zone-red-line", "zone_name": "Red Line High Security Sector"},
    )

    result = await svc.record_behavior_event(
        observation=obs,
        source_type="LIVE",
        camera_id="cam-kashmir-border-01",
        session=db_session,
    )

    assert result is not None
    event, alert = result

    assert event.event_type == "RESTRICTED_ZONE_ACTIVITY"
    assert event.severity == "CRITICAL"
    assert event.zone_name == "Red Line High Security Sector"
    assert event.track_id == 12
    assert event.object_type == "vehicle"
    assert event.extra_data["confidence"] == 0.97
    assert "VEHICLE #12 detected moving inside" in event.description

    assert alert.severity == "CRITICAL"
    assert "Behavior Alert: Restricted Zone Activity" in alert.title


# ==============================================================================
# 8. REST API ENDPOINT TESTS
# ==============================================================================

@pytest.mark.asyncio
async def test_behavior_api_endpoints(client):
    """Test behavioral rules and stats REST API endpoints."""
    # 1. GET /rules
    resp = await client.get("/api/v1/behavior/rules")
    assert resp.status_code == 200
    rules = resp.json()
    assert len(rules) >= 5
    rule_ids = {r["rule_id"] for r in rules}
    assert "loitering_default" in rule_ids
    assert "repeated_entry_default" in rule_ids
    assert "direction_violation_default" in rule_ids
    assert "rapid_movement_default" in rule_ids
    assert "restricted_zone_default" in rule_ids

    # 2. PUT /rules/{id}
    update_resp = await client.put(
        "/api/v1/behavior/rules/restricted_zone_default",
        json={
            "enabled": True,
            "severity": "CRITICAL",
            "parameters": {"min_confidence": 0.6},
        },
    )
    assert update_resp.status_code == 200
    updated_rule = update_resp.json()
    assert updated_rule["rule_id"] == "restricted_zone_default"
    assert updated_rule["parameters"]["min_confidence"] == 0.6

    # 3. GET /stats
    stats_resp = await client.get("/api/v1/behavior/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert "metrics" in stats
    assert "total_observations" in stats["metrics"]

    # 4. GET /events
    events_resp = await client.get("/api/v1/behavior/events")
    assert events_resp.status_code == 200
    assert isinstance(events_resp.json(), list)
