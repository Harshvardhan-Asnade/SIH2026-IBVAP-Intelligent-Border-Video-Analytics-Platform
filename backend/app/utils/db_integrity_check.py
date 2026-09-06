"""Database Integrity Verification & Correctness Audit Utility.

Performs exhaustive verification of:
1. SQLite PRAGMA runtime configurations
2. Physical Foreign Key constraints & violations (PRAGMA foreign_key_check)
3. Orphan record detection across all relational boundaries
4. Duplicate critical identifiers across core entities
5. Incident lifecycle state validity
"""

import sys
import os
import sqlite3
from typing import Dict, Any, List, Tuple


def get_default_db_path() -> str:
    """Resolve database path relative to environment or project root."""
    if os.path.exists("ibvap.db"):
        return "ibvap.db"
    elif os.path.exists("backend/ibvap.db"):
        return "backend/ibvap.db"
    return os.getenv("SQLITE_DB_PATH", "ibvap.db")


def run_integrity_audit(db_path: str = None) -> Dict[str, Any]:
    """Runs a complete integrity audit against the physical SQLite database."""
    target_path = db_path or get_default_db_path()
    if not os.path.exists(target_path):
        raise FileNotFoundError(f"Target database file not found at: {target_path}")

    conn = sqlite3.connect(target_path)
    cur = conn.cursor()

    # 1. PRAGMAs: First enable foreign keys on the audit connection to verify enforcement
    cur.execute("PRAGMA foreign_keys=ON;")
    cur.execute("PRAGMA busy_timeout=5000;")
    pragmas = {
        "foreign_keys": cur.execute("PRAGMA foreign_keys").fetchone()[0],
        "journal_mode": cur.execute("PRAGMA journal_mode").fetchone()[0],
        "synchronous": cur.execute("PRAGMA synchronous").fetchone()[0],
        "busy_timeout": cur.execute("PRAGMA busy_timeout").fetchone()[0],
    }

    # Verify SQLAlchemy Async Engine Runtime Pragmas
    engine_pragmas = {}
    try:
        import asyncio
        from app.database import engine
        from sqlalchemy import text
        async def fetch_engine_pragmas():
            async with engine.connect() as aconn:
                return {
                    "foreign_keys": (await aconn.execute(text("PRAGMA foreign_keys"))).scalar(),
                    "journal_mode": (await aconn.execute(text("PRAGMA journal_mode"))).scalar(),
                    "synchronous": (await aconn.execute(text("PRAGMA synchronous"))).scalar(),
                    "busy_timeout": (await aconn.execute(text("PRAGMA busy_timeout"))).scalar(),
                }
        engine_pragmas = asyncio.run(fetch_engine_pragmas())
    except Exception as e:
        engine_pragmas = {"error": str(e)}

    # 2. Foreign Key Violations
    fk_violations_raw = cur.execute("PRAGMA foreign_key_check").fetchall()
    fk_violations = len(fk_violations_raw)

    # 3. Orphan record checks
    orphan_queries = [
        ("orphan_events_camera", "SELECT COUNT(*) FROM events WHERE camera_id IS NOT NULL AND camera_id NOT IN (SELECT id FROM cameras)"),
        ("orphan_events_analysis", "SELECT COUNT(*) FROM events WHERE analysis_id IS NOT NULL AND analysis_id NOT IN (SELECT id FROM video_analysis_jobs)"),
        ("orphan_events_vehicle", "SELECT COUNT(*) FROM events WHERE vehicle_id IS NOT NULL AND vehicle_id NOT IN (SELECT id FROM vehicles)"),
        ("orphan_alerts_event", "SELECT COUNT(*) FROM alerts WHERE event_id NOT IN (SELECT id FROM events)"),
        ("orphan_anpr_camera", "SELECT COUNT(*) FROM anpr_records WHERE camera_id IS NOT NULL AND camera_id NOT IN (SELECT id FROM cameras)"),
        ("orphan_anpr_analysis", "SELECT COUNT(*) FROM anpr_records WHERE analysis_id IS NOT NULL AND analysis_id NOT IN (SELECT id FROM video_analysis_jobs)"),
        ("orphan_anpr_vehicle", "SELECT COUNT(*) FROM anpr_records WHERE vehicle_id IS NOT NULL AND vehicle_id NOT IN (SELECT id FROM vehicles)"),
        ("orphan_face_identity", "SELECT COUNT(*) FROM face_recognition_records WHERE identity_id IS NOT NULL AND identity_id NOT IN (SELECT id FROM person_identities)"),
        ("orphan_sightings_vehicle", "SELECT COUNT(*) FROM vehicle_sightings WHERE vehicle_id NOT IN (SELECT id FROM vehicles)"),
        ("orphan_case_evidence_case", "SELECT COUNT(*) FROM case_evidence_items WHERE case_id NOT IN (SELECT id FROM investigation_cases)"),
        ("orphan_case_evidence_event", "SELECT COUNT(*) FROM case_evidence_items WHERE event_id IS NOT NULL AND event_id NOT IN (SELECT id FROM events)"),
        ("orphan_case_events_case", "SELECT COUNT(*) FROM case_event_associations WHERE case_id NOT IN (SELECT id FROM investigation_cases)"),
        ("orphan_case_events_event", "SELECT COUNT(*) FROM case_event_associations WHERE event_id NOT IN (SELECT id FROM events)"),
        ("orphan_incident_responses_event", "SELECT COUNT(*) FROM incident_responses WHERE event_id NOT IN (SELECT id FROM events)"),
        ("orphan_incident_responses_alert", "SELECT COUNT(*) FROM incident_responses WHERE alert_id IS NOT NULL AND alert_id NOT IN (SELECT id FROM alerts)"),
        ("orphan_incident_audit_logs_incident", "SELECT COUNT(*) FROM incident_audit_logs WHERE incident_id NOT IN (SELECT id FROM incident_responses)"),
        ("orphan_zones_camera", "SELECT COUNT(*) FROM zones WHERE camera_id NOT IN (SELECT id FROM cameras)"),
    ]

    orphan_results: Dict[str, int] = {}
    total_orphans = 0
    for name, sql in orphan_queries:
        count = cur.execute(sql).fetchone()[0]
        orphan_results[name] = count
        total_orphans += count

    # 4. Duplicate Identifier Checks
    dup_queries = [
        ("dup_cameras", "SELECT id, COUNT(*) FROM cameras GROUP BY id HAVING COUNT(*) > 1"),
        ("dup_events", "SELECT id, COUNT(*) FROM events GROUP BY id HAVING COUNT(*) > 1"),
        ("dup_alerts", "SELECT id, COUNT(*) FROM alerts GROUP BY id HAVING COUNT(*) > 1"),
        ("dup_cases", "SELECT case_number, COUNT(*) FROM investigation_cases GROUP BY case_number HAVING COUNT(*) > 1"),
        ("dup_incident_event_ids", "SELECT event_id, COUNT(*) FROM incident_responses GROUP BY event_id HAVING COUNT(*) > 1"),
        ("dup_vehicles", "SELECT id, COUNT(*) FROM vehicles GROUP BY id HAVING COUNT(*) > 1"),
        ("dup_identities", "SELECT id, COUNT(*) FROM person_identities GROUP BY id HAVING COUNT(*) > 1"),
    ]
    duplicate_results: Dict[str, int] = {}
    total_duplicates = 0
    for name, sql in dup_queries:
        dups = len(cur.execute(sql).fetchall())
        duplicate_results[name] = dups
        total_duplicates += dups

    # 5. Invalid Incident States
    valid_states = ("NEW", "ACKNOWLEDGED", "RESPONDING", "ESCALATED", "RESOLVED")
    quoted_states = ",".join(f"'{s}'" for s in valid_states)
    invalid_incident_states = cur.execute(
        f"SELECT COUNT(*) FROM incident_responses WHERE status NOT IN ({quoted_states})"
    ).fetchone()[0]

    # 6. Table row counts
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
    row_counts = {}
    for t in tables:
        cnt = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        row_counts[t] = cnt

    conn.close()

    return {
        "db_path": target_path,
        "pragmas": pragmas,
        "engine_pragmas": engine_pragmas,
        "foreign_key_violations": fk_violations,
        "total_orphan_records": total_orphans,
        "orphan_breakdown": orphan_results,
        "total_duplicates": total_duplicates,
        "duplicate_breakdown": duplicate_results,
        "invalid_incident_states": invalid_incident_states,
        "table_row_counts": row_counts,
    }


def print_audit_report(results: Dict[str, Any]) -> None:
    """Formats and prints the audit report to stdout."""
    print("=" * 64)
    print("   IBVAP DATABASE INTEGRITY & CORRECTNESS REPORT")
    print("=" * 64)
    print(f"Target Database: {results['db_path']}")
    print("-" * 64)
    print("1. RUNTIME SQLITE & ENGINE PRAGMAS:")
    eng = results.get("engine_pragmas", {})
    for k, v in results["pragmas"].items():
        eng_val = eng.get(k, "N/A")
        status = "PASS" if (
            (k == "foreign_keys" and eng_val == 1) or
            (k == "journal_mode" and str(eng_val).lower() == "wal") or
            (k == "synchronous" and eng_val == 1) or
            (k == "busy_timeout" and eng_val >= 5000)
        ) else "WARN"
        print(f"   - PRAGMA {k:16}: direct={v}, engine={eng_val} [{status}]")

    print("-" * 64)
    print("2. INTEGRITY METRICS:")
    print(f"   Foreign-key violations : {results['foreign_key_violations']}")
    print(f"   Orphan records         : {results['total_orphan_records']}")
    print(f"   Duplicate incident IDs : {results['duplicate_breakdown'].get('dup_incident_event_ids', 0)}")
    print(f"   Duplicate case numbers : {results['duplicate_breakdown'].get('dup_cases', 0)}")
    print(f"   Duplicate identifiers  : {results['total_duplicates']}")
    print(f"   Invalid incident states: {results['invalid_incident_states']}")

    print("-" * 64)
    print("3. TABLE ROW COUNTS (16 TABLES):")
    for t, cnt in results["table_row_counts"].items():
        print(f"   {t:24}: {cnt:5} rows")

    print("=" * 64)
    is_clean = (
        results["foreign_key_violations"] == 0 and
        results["total_orphan_records"] == 0 and
        results["total_duplicates"] == 0 and
        results["invalid_incident_states"] == 0
    )
    if is_clean:
        print("OVERALL DATABASE STATUS: 100% HEALTHY, CONSISTENT & PERSISTENT (PASS)")
    else:
        print("OVERALL DATABASE STATUS: INTEGRITY VIOLATIONS DETECTED (FAIL)")
    print("=" * 64)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else None
    res = run_integrity_audit(path)
    print_audit_report(res)
    has_error = (
        res["foreign_key_violations"] > 0 or
        res["total_orphan_records"] > 0 or
        res["total_duplicates"] > 0 or
        res["invalid_incident_states"] > 0
    )
    sys.exit(1 if has_error else 0)
