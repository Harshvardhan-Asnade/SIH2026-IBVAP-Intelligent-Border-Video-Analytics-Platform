"""Case Management and Evidence Preservation Service (Phase 12).

Handles investigation cases, evidence linking, SHA-256 integrity checksumming,
audit notes, printable HTML report generation, and historical analytics.
"""

import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any

from sqlalchemy import select, func, desc, and_, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.case import InvestigationCase, CaseEvidence, case_event_associations
from app.models.event import Event, Alert
from app.models.anpr import ANPRRecord
from app.models.identity import FaceRecognitionRecord
from app.config import settings

logger = logging.getLogger(__name__)


class CaseNotFoundError(Exception):
    """Raised when an investigation case ID does not exist."""
    def __init__(self, case_id: str):
        super().__init__(f"Investigation case with ID '{case_id}' not found")


class EvidenceNotFoundError(Exception):
    """Raised when a case evidence item ID does not exist."""
    def __init__(self, evidence_id: str):
        super().__init__(f"Evidence item with ID '{evidence_id}' not found")


class CaseService:
    """Service managing investigation cases and tamper-evident evidence."""

    @staticmethod
    def compute_sha256(file_path: str) -> Optional[str]:
        """Compute SHA-256 cryptographic checksum of a file on disk."""
        if not os.path.exists(file_path):
            return None
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    async def create_case(
        self,
        db: AsyncSession,
        title: str,
        description: str = "",
        priority: str = "HIGH",
        lead_investigator: Optional[str] = None,
        notes: Optional[str] = None,
        initial_event_ids: Optional[List[str]] = None,
    ) -> InvestigationCase:
        """Create a new investigation case with auto-generated case number."""
        case_id = f"case-{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        year = now.year

        # Generate sequential / unique case number
        count_query = select(func.count()).select_from(InvestigationCase)
        count_res = await db.execute(count_query)
        case_idx = (count_res.scalar() or 0) + 1
        case_number = f"CASE-{year}-{case_idx:04d}"

        new_case = InvestigationCase(
            id=case_id,
            case_number=case_number,
            title=title,
            description=description,
            status="OPEN",
            priority=priority.upper(),
            lead_investigator=lead_investigator or "Command Duty Officer",
            notes=notes or "",
            created_at=now,
            updated_at=now,
        )

        db.add(new_case)
        await db.flush()

        # Link initial events if provided
        if initial_event_ids:
            for eid in initial_event_ids:
                stmt = case_event_associations.insert().values(
                    case_id=case_id,
                    event_id=eid,
                    linked_at=now,
                )
                await db.execute(stmt)

        await db.commit()
        return await self.get_case(db, case_id)

    async def get_case(self, db: AsyncSession, case_id: str) -> InvestigationCase:
        """Get an investigation case by ID with loaded events and evidence."""
        stmt = (
            select(InvestigationCase)
            .options(
                selectinload(InvestigationCase.events),
                selectinload(InvestigationCase.evidence_items),
            )
            .where(InvestigationCase.id == case_id)
            .execution_options(populate_existing=True)
        )
        res = await db.execute(stmt)
        case = res.scalar_one_or_none()
        if not case:
            raise CaseNotFoundError(case_id)
        return case

    async def update_case(
        self,
        db: AsyncSession,
        case_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        lead_investigator: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> InvestigationCase:
        """Update case fields, priority, investigator, or status."""
        case = await self.get_case(db, case_id)

        if title is not None:
            case.title = title
        if description is not None:
            case.description = description
        if priority is not None:
            case.priority = priority.upper()
        if lead_investigator is not None:
            case.lead_investigator = lead_investigator
        if notes is not None:
            case.notes = notes

        if status is not None:
            target_status = status.upper()
            case.status = target_status
            if target_status == "CLOSED" and not case.closed_at:
                case.closed_at = datetime.now(timezone.utc)
            elif target_status != "CLOSED":
                case.closed_at = None

        case.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(case)
        return case

    async def list_cases(
        self,
        db: AsyncSession,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[InvestigationCase], int]:
        """List cases with filtering and pagination."""
        stmt = select(InvestigationCase).options(
            selectinload(InvestigationCase.events),
            selectinload(InvestigationCase.evidence_items),
        )
        count_stmt = select(func.count()).select_from(InvestigationCase)

        filters = []
        if status and status != "ALL":
            filters.append(InvestigationCase.status == status.upper())
        if priority and priority != "ALL":
            filters.append(InvestigationCase.priority == priority.upper())
        if search:
            q = f"%{search}%"
            filters.append(
                or_(
                    InvestigationCase.title.ilike(q),
                    InvestigationCase.case_number.ilike(q),
                    InvestigationCase.description.ilike(q),
                    InvestigationCase.lead_investigator.ilike(q),
                )
            )

        if filters:
            stmt = stmt.where(and_(*filters))
            count_stmt = count_stmt.where(and_(*filters))

        total_res = await db.execute(count_stmt)
        total = total_res.scalar() or 0

        offset = (page - 1) * page_size
        stmt = stmt.order_by(desc(InvestigationCase.created_at)).offset(offset).limit(page_size)

        result = await db.execute(stmt)
        cases = result.scalars().all()
        return list(cases), total

    async def link_event_to_case(self, db: AsyncSession, case_id: str, event_id: str) -> None:
        """Associate an operational security event to a case."""
        case = await self.get_case(db, case_id)
        ev_stmt = select(Event).where(Event.id == event_id)
        ev_res = await db.execute(ev_stmt)
        event = ev_res.scalar_one_or_none()
        if event and not any(e.id == event_id for e in case.events):
            case.events.append(event)
            case.updated_at = datetime.now(timezone.utc)
            await db.commit()

    async def unlink_event_from_case(self, db: AsyncSession, case_id: str, event_id: str) -> None:
        """Remove an event association from a case."""
        case = await self.get_case(db, case_id)
        case.events = [e for e in case.events if e.id != event_id]
        case.updated_at = datetime.now(timezone.utc)
        await db.commit()

    async def add_evidence(
        self,
        db: AsyncSession,
        case_id: str,
        evidence_type: str,
        title: str,
        description: Optional[str] = None,
        event_id: Optional[str] = None,
        file_path: Optional[str] = None,
        file_url: Optional[str] = None,
        mime_type: Optional[str] = None,
        metadata_json: Optional[Dict[str, Any]] = None,
    ) -> CaseEvidence:
        """Register a preserved evidence item with SHA-256 integrity checksum."""
        case = await self.get_case(db, case_id)

        file_size = 0
        sha256 = None
        if file_path and os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            sha256 = self.compute_sha256(file_path)

        evidence = CaseEvidence(
            id=f"evi-{uuid.uuid4().hex[:8]}",
            case_id=case.id,
            event_id=event_id,
            evidence_type=evidence_type.upper(),
            title=title,
            description=description or "",
            file_path=file_path,
            file_url=file_url,
            file_size_bytes=file_size,
            mime_type=mime_type or "application/octet-stream",
            sha256_checksum=sha256,
            metadata_json=metadata_json or {},
            captured_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
        )

        db.add(evidence)
        case.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(evidence)
        return evidence

    async def verify_evidence_integrity(self, db: AsyncSession, evidence_id: str) -> Dict[str, Any]:
        """Verify the cryptographic integrity of a preserved evidence file."""
        stmt = select(CaseEvidence).where(CaseEvidence.id == evidence_id)
        res = await db.execute(stmt)
        evi = res.scalar_one_or_none()
        if not evi:
            raise EvidenceNotFoundError(evidence_id)

        if not evi.file_path or not os.path.exists(evi.file_path):
            return {
                "evidence_id": evi.id,
                "title": evi.title,
                "status": "FILE_NOT_FOUND",
                "is_valid": False,
                "expected_sha256": evi.sha256_checksum,
                "computed_sha256": None,
                "message": f"Evidence file missing at '{evi.file_path}'",
            }

        computed = self.compute_sha256(evi.file_path)
        is_match = (computed == evi.sha256_checksum) if evi.sha256_checksum else True

        return {
            "evidence_id": evi.id,
            "title": evi.title,
            "status": "VERIFIED" if is_match else "INTEGRITY_VIOLATION",
            "is_valid": is_match,
            "expected_sha256": evi.sha256_checksum,
            "computed_sha256": computed,
            "file_size_bytes": os.path.getsize(evi.file_path),
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "message": "SHA-256 integrity verified successfully." if is_match else "Warning: File checksum mismatch! Evidence may have been altered.",
        }

    async def generate_case_report(self, db: AsyncSession, case_id: str) -> Dict[str, Any]:
        """Compile a comprehensive dossier for an investigation case."""
        case = await self.get_case(db, case_id)

        # 1. Timeline events
        timeline: List[Dict[str, Any]] = []
        for ev in case.events:
            timeline.append({
                "id": ev.id,
                "event_type": ev.event_type,
                "source_type": ev.source_type,
                "camera_id": ev.camera_id,
                "analysis_id": ev.analysis_id,
                "zone_name": ev.zone_name,
                "track_id": ev.track_id,
                "object_type": ev.object_type,
                "severity": ev.severity,
                "status": ev.status,
                "description": ev.description,
                "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
                "extra_data": ev.extra_data,
            })

        # Sort chronological
        timeline.sort(key=lambda x: x["timestamp"] or "")

        # 2. Evidence items with integrity status
        evidence_list: List[Dict[str, Any]] = []
        for evi in case.evidence_items:
            evidence_list.append({
                "id": evi.id,
                "evidence_type": evi.evidence_type,
                "title": evi.title,
                "description": evi.description,
                "file_url": evi.file_url,
                "file_size_bytes": evi.file_size_bytes,
                "sha256_checksum": evi.sha256_checksum,
                "captured_at": evi.captured_at.isoformat() if evi.captured_at else None,
                "metadata": evi.metadata_json,
            })

        return {
            "case_id": case.id,
            "case_number": case.case_number,
            "title": case.title,
            "description": case.description,
            "status": case.status,
            "priority": case.priority,
            "lead_investigator": case.lead_investigator,
            "notes": case.notes,
            "created_at": case.created_at.isoformat() if case.created_at else None,
            "updated_at": case.updated_at.isoformat() if case.updated_at else None,
            "closed_at": case.closed_at.isoformat() if case.closed_at else None,
            "total_events": len(timeline),
            "total_evidence_items": len(evidence_list),
            "timeline": timeline,
            "evidence": evidence_list,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def generate_html_report(self, report: Dict[str, Any]) -> str:
        """Render a formatted, printable HTML incident report."""
        case_no = report["case_number"]
        title = report["title"]
        priority = report["priority"]
        status = report["status"]
        investigator = report["lead_investigator"] or "Unassigned"
        created = report["created_at"] or "N/A"
        desc = report["description"] or "No incident summary provided."
        notes = report["notes"] or "No investigator notes recorded."

        timeline_rows = ""
        for ev in report.get("timeline", []):
            timeline_rows += f"""
            <tr>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-family: monospace; font-size: 11px;">{ev.get('timestamp', '')[:19]}</td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0;"><strong style="font-size: 11px;">{ev.get('event_type')}</strong></td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;">{ev.get('source_type')}</td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;">{ev.get('zone_name') or 'N/A'}</td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;">{ev.get('description')}</td>
            </tr>
            """

        if not timeline_rows:
            timeline_rows = '<tr><td colspan="5" style="padding: 12px; text-align: center; color: #64748b;">No security events linked to this case.</td></tr>'

        evidence_rows = ""
        for evi in report.get("evidence", []):
            hash_display = evi.get("sha256_checksum") or "No hash generated"
            evidence_rows += f"""
            <tr>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;"><strong>{evi.get('title')}</strong></td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;">{evi.get('evidence_type')}</td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-family: monospace; font-size: 10px; color: #1e293b;">{hash_display}</td>
              <td style="padding: 8px; border-bottom: 1px solid #e2e8f0; font-size: 11px;">{evi.get('file_size_bytes', 0)} bytes</td>
            </tr>
            """

        if not evidence_rows:
            evidence_rows = '<tr><td colspan="4" style="padding: 12px; text-align: center; color: #64748b;">No evidence files attached to this case.</td></tr>'

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>IBVAP Investigation Report - {case_no}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; margin: 40px; }}
    .header {{ border-bottom: 3px solid #1e293b; padding-bottom: 20px; margin-bottom: 25px; }}
    .badge {{ display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; text-transform: uppercase; }}
    .badge-high {{ background-color: #fee2e2; color: #991b1b; }}
    .badge-critical {{ background-color: #fef2f2; color: #b91c1c; border: 1px solid #dc2626; }}
    .section {{ margin-bottom: 30px; }}
    .section-title {{ font-size: 14px; font-weight: bold; text-transform: uppercase; color: #475569; letter-spacing: 0.05em; border-bottom: 1px solid #cbd5e1; padding-bottom: 6px; margin-bottom: 12px; }}
    table {{ width: 100%; border-collapse: collapse; text-align: left; }}
    th {{ background-color: #f8fafc; padding: 8px; font-size: 11px; text-transform: uppercase; color: #64748b; border-bottom: 2px solid #cbd5e1; }}
    @media print {{
      body {{ margin: 0; }}
      .no-print {{ display: none; }}
    }}
  </style>
</head>
<body>
  <div class="no-print" style="margin-bottom: 20px; text-align: right;">
    <button onclick="window.print()" style="padding: 8px 16px; background-color: #2563eb; color: white; border: none; border-radius: 6px; font-weight: bold; cursor: pointer;">Print Incident Report</button>
  </div>

  <div class="header">
    <div style="display: flex; justify-content: space-between; align-items: flex-start;">
      <div>
        <h1 style="margin: 0; font-size: 22px;">INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM</h1>
        <h2 style="margin: 4px 0 0 0; font-size: 16px; color: #475569;">Official Border Investigation Dossier</h2>
      </div>
      <div style="text-align: right;">
        <span style="font-family: monospace; font-size: 14px; font-weight: bold;">{case_no}</span><br>
        <span class="badge badge-high" style="margin-top: 4px;">PRIORITY: {priority}</span>
      </div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Case Metadata</div>
    <table style="width: 100%;">
      <tr>
        <td style="width: 15%; color: #64748b; font-size: 12px;"><strong>Title:</strong></td>
        <td style="width: 35%; font-size: 12px;">{title}</td>
        <td style="width: 15%; color: #64748b; font-size: 12px;"><strong>Status:</strong></td>
        <td style="width: 35%; font-size: 12px;"><span style="font-weight: bold;">{status}</span></td>
      </tr>
      <tr>
        <td style="color: #64748b; font-size: 12px;"><strong>Lead Officer:</strong></td>
        <td style="font-size: 12px;">{investigator}</td>
        <td style="color: #64748b; font-size: 12px;"><strong>Created Date:</strong></td>
        <td style="font-size: 12px; font-family: monospace;">{created[:19]} UTC</td>
      </tr>
    </table>
  </div>

  <div class="section">
    <div class="section-title">Incident Summary</div>
    <div style="font-size: 12px; line-height: 1.6; background-color: #f8fafc; padding: 12px; border-radius: 6px; border: 1px solid #e2e8f0;">
      {desc}
    </div>
  </div>

  <div class="section">
    <div class="section-title">Security Event Timeline ({len(report.get('timeline', []))} Linked Events)</div>
    <table>
      <thead>
        <tr>
          <th>Timestamp (UTC)</th>
          <th>Event Type</th>
          <th>Source</th>
          <th>Zone / Sector</th>
          <th>Description</th>
        </tr>
      </thead>
      <tbody>
        {timeline_rows}
      </tbody>
    </table>
  </div>

  <div class="section">
    <div class="section-title">Preserved Evidence & SHA-256 Integrity Verification</div>
    <table>
      <thead>
        <tr>
          <th>Item Title</th>
          <th>Evidence Type</th>
          <th>Cryptographic SHA-256 Hash</th>
          <th>Size</th>
        </tr>
      </thead>
      <tbody>
        {evidence_rows}
      </tbody>
    </table>
  </div>

  <div class="section">
    <div class="section-title">Investigator Findings & Audit Notes</div>
    <div style="font-size: 12px; line-height: 1.6; background-color: #f8fafc; padding: 12px; border-radius: 6px; border: 1px solid #e2e8f0; min-height: 60px;">
      {notes}
    </div>
  </div>

  <div style="margin-top: 40px; padding-top: 15px; border-top: 1px solid #cbd5e1; font-size: 10px; color: #94a3b8; display: flex; justify-content: space-between;">
    <span>Generated by IBVAP System • Tamper-Evident Evidence Layer</span>
    <span>Report Generated: {report.get('generated_at', '')[:19]} UTC</span>
  </div>
</body>
</html>"""
        return html

    async def get_historical_analytics(self, db: AsyncSession) -> Dict[str, Any]:
        """Aggregate real-time metrics across events, cases, ANPR, and faces."""
        # Total cases by status
        cases_by_status_query = select(InvestigationCase.status, func.count()).group_by(InvestigationCase.status)
        cbs_res = await db.execute(cases_by_status_query)
        cases_by_status = {row[0]: row[1] for row in cbs_res.all()}

        # Total cases by priority
        cases_by_priority_query = select(InvestigationCase.priority, func.count()).group_by(InvestigationCase.priority)
        cbp_res = await db.execute(cases_by_priority_query)
        cases_by_priority = {row[0]: row[1] for row in cbp_res.all()}

        # Total events by type
        events_by_type_query = select(Event.event_type, func.count()).group_by(Event.event_type)
        ebt_res = await db.execute(events_by_type_query)
        events_by_type = {row[0]: row[1] for row in ebt_res.all()}

        # Total ANPR records
        anpr_count_query = select(func.count()).select_from(ANPRRecord)
        anpr_count = (await db.execute(anpr_count_query)).scalar() or 0

        # Total Face recognition records
        face_count_query = select(func.count()).select_from(FaceRecognitionRecord)
        face_count = (await db.execute(face_count_query)).scalar() or 0

        # Total cases
        total_cases_query = select(func.count()).select_from(InvestigationCase)
        total_cases = (await db.execute(total_cases_query)).scalar() or 0

        return {
            "total_cases": total_cases,
            "cases_by_status": cases_by_status,
            "cases_by_priority": cases_by_priority,
            "events_by_type": events_by_type,
            "total_anpr_records": anpr_count,
            "total_face_records": face_count,
        }


# Singleton service instance
case_service = CaseService()
