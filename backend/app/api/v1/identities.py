"""REST API Router for Border Personnel Identity Gallery (Phase 10)."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.identity import (
    PersonIdentityResponse,
    PersonIdentityListResponse,
    PersonIdentityUpdate,
)
from app.services.face_service import face_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/identities", tags=["identities"])


@router.get("", response_model=PersonIdentityListResponse)
async def list_identities(
    category: Optional[str] = Query(None, description="Filter by category (AUTHORIZED_STAFF, WATCHLIST, SUSPECT, VIP)"),
    active_only: bool = Query(True, description="Filter active only"),
    search: Optional[str] = Query(None, description="Search by name"),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve all enrolled persons in the border identity gallery."""
    return await face_service.list_identities(session, category=category, active_only=active_only, search=search)


@router.post("/enroll", response_model=PersonIdentityResponse, status_code=status.HTTP_201_CREATED)
async def enroll_identity(
    display_name: str = Form(..., description="Full name or designated callsign of individual"),
    category: str = Form("AUTHORIZED_STAFF", description="AUTHORIZED_STAFF, WATCHLIST, SUSPECT, VIP, OFFICER"),
    external_reference: Optional[str] = Form(None, description="Badge or ID reference"),
    notes: Optional[str] = Form(None, description="Operational notes"),
    file: UploadFile = File(..., description="Frontal face portrait photo"),
    session: AsyncSession = Depends(get_db),
):
    """Enroll an approved frontal face portrait photo into the identity gallery."""
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded photo is empty")

    success, msg, identity = await face_service.enroll_identity(
        session=session,
        display_name=display_name,
        category=category,
        image_bytes=image_bytes,
        external_reference=external_reference,
        notes=notes,
    )
    if not success or identity is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=msg)

    return identity


@router.get("/{identity_id}", response_model=PersonIdentityResponse)
async def get_identity(identity_id: str, session: AsyncSession = Depends(get_db)):
    """Fetch details of an enrolled identity."""
    identity = await face_service.get_identity(session, identity_id)
    if not identity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Identity '{identity_id}' not found")
    return identity


@router.patch("/{identity_id}", response_model=PersonIdentityResponse)
async def update_identity(
    identity_id: str,
    payload: PersonIdentityUpdate,
    session: AsyncSession = Depends(get_db),
):
    """Update identity metadata or toggle active state."""
    updated = await face_service.update_identity(
        session=session,
        identity_id=identity_id,
        display_name=payload.display_name,
        category=payload.category,
        external_reference=payload.external_reference,
        active=payload.active,
        notes=payload.notes,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Identity '{identity_id}' not found")
    return updated


@router.delete("/{identity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_identity(identity_id: str, session: AsyncSession = Depends(get_db)):
    """Delete an identity from the gallery."""
    deleted = await face_service.delete_identity(session, identity_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Identity '{identity_id}' not found")
    return None
