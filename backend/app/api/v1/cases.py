"""API Router for Investigation Cases and Evidence Preservation (Phase 12)."""

import csv
import io
import math
import os
import shutil
import uuid
from typing import Optional
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    File,
    Form,
    status,
)
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.case_service import case_service, CaseNotFoundError, EvidenceNotFoundError
from app.schemas.case import (
    CaseCreateRequest,
    CaseUpdateRequest,
    CaseLinkEventRequest,
    CaseResponse,
    CaseDetailResponse,
    CaseListResponse,
    CaseEvidenceResponse,
)

router = APIRouter(prefix="/cases", tags=["Investigation Cases"])

EVIDENCE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "static", "evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)


@router.post("", response_model=CaseDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_case(payload: CaseCreateRequest, db: AsyncSession = Depends(get_db)):
    """Initialize a new investigation case and optionally link initial events."""
    case = await case_service.create_case(
        db=db,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        lead_investigator=payload.lead_investigator,
        notes=payload.notes,
        initial_event_ids=payload.initial_event_ids,
    )
    return _build_case_detail_dict(case)


@router.get("", response_model=CaseListResponse)
async def list_cases(
    status: Optional[str] = Query(None, description="Filter by case status"),
    priority: Optional[str] = Query(None, description="Filter by case priority"),
    search: Optional[str] = Query(None, description="Search case number, title, notes"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve paginated list of investigation cases."""
    cases, total = await case_service.list_cases(
        db=db,
        status=status,
        priority=priority,
        search=search,
        page=page,
        page_size=page_size,
    )

    items = [
        CaseResponse(
            id=c.id,
            case_number=c.case_number,
            title=c.title,
            description=c.description,
            status=c.status,
            priority=c.priority,
            lead_investigator=c.lead_investigator,
            notes=c.notes,
            created_at=c.created_at,
            updated_at=c.updated_at,
            closed_at=c.closed_at,
            events_count=len(c.events) if c.events else 0,
            evidence_count=len(c.evidence_items) if c.evidence_items else 0,
        )
        for c in cases
    ]

    pages = math.ceil(total / page_size) if total > 0 else 1
    return CaseListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/analytics/historical")
async def get_historical_analytics(db: AsyncSession = Depends(get_db)):
    """Retrieve historical surveillance metrics and case closure aggregations."""
    return await case_service.get_historical_analytics(db)


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case(case_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve full details of an investigation case."""
    try:
        case = await case_service.get_case(db, case_id)
        return _build_case_detail_dict(case)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch("/{case_id}", response_model=CaseDetailResponse)
async def update_case(
    case_id: str,
    payload: CaseUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update case fields, priority, investigator, notes, or operational status."""
    try:
        case = await case_service.update_case(
            db=db,
            case_id=case_id,
            title=payload.title,
            description=payload.description,
            status=payload.status,
            priority=payload.priority,
            lead_investigator=payload.lead_investigator,
            notes=payload.notes,
        )
        return _build_case_detail_dict(case)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{case_id}/events", response_model=CaseDetailResponse)
async def link_event(
    case_id: str,
    payload: CaseLinkEventRequest,
    db: AsyncSession = Depends(get_db),
):
    """Link a security event to an investigation case."""
    try:
        await case_service.link_event_to_case(db, case_id, payload.event_id)
        case = await case_service.get_case(db, case_id)
        return _build_case_detail_dict(case)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete("/{case_id}/events/{event_id}", response_model=CaseDetailResponse)
async def unlink_event(
    case_id: str,
    event_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Remove a linked security event from a case."""
    try:
        await case_service.unlink_event_from_case(db, case_id, event_id)
        case = await case_service.get_case(db, case_id)
        return _build_case_detail_dict(case)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{case_id}/evidence", response_model=CaseEvidenceResponse, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    case_id: str,
    evidence_type: str = Form("SNAPSHOT"),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    event_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload and preserve an evidence item (snapshot, video clip, log) with SHA-256 hashing."""
    try:
        # Validate case exists
        await case_service.get_case(db, case_id)

        # Save file safely
        ext = os.path.splitext(file.filename or "")[1] or ".bin"
        stored_filename = f"evi_{uuid.uuid4().hex[:12]}{ext}"
        target_path = os.path.join(EVIDENCE_DIR, stored_filename)

        with open(target_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_url = f"/static/evidence/{stored_filename}"

        evidence = await case_service.add_evidence(
            db=db,
            case_id=case_id,
            evidence_type=evidence_type,
            title=title,
            description=description,
            event_id=event_id,
            file_path=target_path,
            file_url=file_url,
            mime_type=file.content_type,
            metadata_json={"original_filename": file.filename},
        )
        return CaseEvidenceResponse.model_validate(evidence)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{case_id}/evidence/{evidence_id}/verify")
async def verify_evidence(
    case_id: str,
    evidence_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Verify cryptographic SHA-256 integrity of a preserved evidence file."""
    try:
        return await case_service.verify_evidence_integrity(db, evidence_id)
    except EvidenceNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{case_id}/report")
async def get_case_report(case_id: str, db: AsyncSession = Depends(get_db)):
    """Generate structured JSON incident dossier."""
    try:
        return await case_service.generate_case_report(db, case_id)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{case_id}/report/html", response_class=HTMLResponse)
async def get_case_html_report(case_id: str, db: AsyncSession = Depends(get_db)):
    """Generate formatted, printable HTML report ready for browser print or PDF generation."""
    try:
        report_data = await case_service.generate_case_report(db, case_id)
        html_content = case_service.generate_html_report(report_data)
        return HTMLResponse(content=html_content)
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{case_id}/export/csv")
async def export_case_csv(case_id: str, db: AsyncSession = Depends(get_db)):
    """Export case timeline events and evidence list to CSV format."""
    try:
        report_data = await case_service.generate_case_report(db, case_id)
        output = io.StringIO()
        writer = csv.writer(output)

        # Write Case Details Header
        writer.writerow(["CASE DOSSIER EXPORT"])
        writer.writerow(["Case Number", report_data["case_number"]])
        writer.writerow(["Title", report_data["title"]])
        writer.writerow(["Priority", report_data["priority"]])
        writer.writerow(["Status", report_data["status"]])
        writer.writerow(["Lead Investigator", report_data["lead_investigator"]])
        writer.writerow(["Created Date", report_data["created_at"]])
        writer.writerow([])

        # Write Events
        writer.writerow(["LINKED SECURITY EVENTS"])
        writer.writerow(["Timestamp", "Event Type", "Severity", "Source", "Zone", "Track ID", "Object", "Description"])
        for ev in report_data.get("timeline", []):
            writer.writerow([
                ev.get("timestamp"),
                ev.get("event_type"),
                ev.get("severity"),
                ev.get("source_type"),
                ev.get("zone_name"),
                ev.get("track_id"),
                ev.get("object_type"),
                ev.get("description"),
            ])
        writer.writerow([])

        # Write Evidence Items
        writer.writerow(["PRESERVED EVIDENCE & SHA-256 HASHES"])
        writer.writerow(["Title", "Evidence Type", "SHA-256 Checksum", "Size (bytes)", "Captured At"])
        for evi in report_data.get("evidence", []):
            writer.writerow([
                evi.get("title"),
                evi.get("evidence_type"),
                evi.get("sha256_checksum"),
                evi.get("file_size_bytes"),
                evi.get("captured_at"),
            ])

        csv_content = output.getvalue()
        output.close()

        case_num = report_data["case_number"]
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=IBVAP_{case_num}_export.csv"},
        )
    except CaseNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


def _build_case_detail_dict(case) -> CaseDetailResponse:
    """Helper to convert InvestigationCase with relationships into CaseDetailResponse."""
    events_list = [
        {
            "id": e.id,
            "event_type": e.event_type,
            "source_type": e.source_type,
            "camera_id": e.camera_id,
            "analysis_id": e.analysis_id,
            "zone_name": e.zone_name,
            "track_id": e.track_id,
            "object_type": e.object_type,
            "severity": e.severity,
            "status": e.status,
            "description": e.description,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            "extra_data": e.extra_data,
        }
        for e in (case.events or [])
    ]

    evidence_list = [
        CaseEvidenceResponse(
            id=evi.id,
            case_id=evi.case_id,
            event_id=evi.event_id,
            evidence_type=evi.evidence_type,
            title=evi.title,
            description=evi.description,
            file_path=evi.file_path,
            file_url=evi.file_url,
            file_size_bytes=evi.file_size_bytes,
            mime_type=evi.mime_type,
            sha256_checksum=evi.sha256_checksum,
            metadata_json=evi.metadata_json,
            captured_at=evi.captured_at,
            created_at=evi.created_at,
        )
        for evi in (case.evidence_items or [])
    ]

    return CaseDetailResponse(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
        priority=case.priority,
        lead_investigator=case.lead_investigator,
        notes=case.notes,
        created_at=case.created_at,
        updated_at=case.updated_at,
        closed_at=case.closed_at,
        events_count=len(events_list),
        evidence_count=len(evidence_list),
        events=events_list,
        evidence_items=evidence_list,
    )
