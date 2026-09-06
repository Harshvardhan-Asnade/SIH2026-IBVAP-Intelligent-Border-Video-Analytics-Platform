import re
import logging
import math
from typing import Optional, Tuple, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from app.models.camera import Camera
from app.schemas.camera import (
    CameraCreate,
    CameraUpdate,
    CameraStatus,
    CameraResponse,
    CameraListResponse,
)

logger = logging.getLogger(__name__)


def redact_rtsp_url(url: str) -> str:
    """Redact credentials in an RTSP URL.
    Example: rtsp://admin:secret123@192.168.1.100:554/stream -> rtsp://admin:****@192.168.1.100:554/stream
    """
    if not url:
        return ""
    pattern = r"^(rtsp://)(?:([^:@/]+))?(?::([^@/]+))?(@.+)$"
    match = re.match(pattern, url)
    if match:
        scheme, user, password, rest = match.groups()
        if password is not None:
            user_part = f"{user}:****" if user else "****"
            return f"{scheme}{user_part}{rest}"
        elif user is not None:
            return f"{scheme}{user}{rest}"
    return url


def to_camera_response(camera: Camera) -> CameraResponse:
    """Convert a Camera model to CameraResponse schema with credentials redacted."""
    return CameraResponse(
        id=camera.id,
        name=camera.name,
        rtsp_url=redact_rtsp_url(camera.rtsp_url),
        location_lat=camera.location_lat,
        location_lng=camera.location_lng,
        location_description=camera.location_description,
        camera_type=camera.camera_type,
        status=camera.status,
        active=camera.active,
        created_at=camera.created_at,
        updated_at=camera.updated_at,
    )


class CameraService:
    @staticmethod
    async def create_camera(db: AsyncSession, camera_in: CameraCreate) -> Camera:
        """Create a new camera. Default status is INACTIVE and active is True."""
        camera = Camera(
            name=camera_in.name,
            rtsp_url=camera_in.rtsp_url,
            location_lat=camera_in.location_lat,
            location_lng=camera_in.location_lng,
            location_description=camera_in.location_description,
            camera_type=camera_in.camera_type or "FIXED",
            status=CameraStatus.INACTIVE.value,
            active=True,
        )
        db.add(camera)
        await db.commit()
        await db.refresh(camera)
        logger.info(
            "Created camera id=%s name='%s' with status=%s rtsp_url=%s",
            camera.id,
            camera.name,
            camera.status,
            redact_rtsp_url(camera.rtsp_url),
        )
        return camera

    @staticmethod
    async def get_camera(db: AsyncSession, camera_id: str) -> Optional[Camera]:
        """Fetch a single camera by ID."""
        result = await db.execute(select(Camera).where(Camera.id == camera_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_cameras(
        db: AsyncSession,
        status: Optional[str] = None,
        active: Optional[bool] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[Camera], int]:
        """List cameras with filtering and pagination."""
        page = max(1, page)
        page_size = max(1, min(100, page_size))

        query = select(Camera)
        count_query = select(func.count()).select_from(Camera)

        conditions = []
        if status:
            conditions.append(Camera.status == status.upper())
        if active is not None:
            conditions.append(Camera.active == active)
        if search:
            search_pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    Camera.name.ilike(search_pattern),
                    Camera.location_description.ilike(search_pattern),
                )
            )

        if conditions:
            for cond in conditions:
                query = query.where(cond)
                count_query = count_query.where(cond)

        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(Camera.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        cameras = list(result.scalars().all())

        return cameras, total

    @staticmethod
    async def update_camera(db: AsyncSession, camera: Camera, camera_in: CameraUpdate) -> Camera:
        """Update editable camera fields."""
        update_data = camera_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(camera, field, value)

        await db.commit()
        await db.refresh(camera)
        logger.info(
            "Updated camera id=%s name='%s' fields=%s",
            camera.id,
            camera.name,
            list(update_data.keys()),
        )
        return camera

    @staticmethod
    async def deactivate_camera(db: AsyncSession, camera: Camera) -> Camera:
        """Deactivate camera: sets status to DEACTIVATED and active to False."""
        camera.status = CameraStatus.DEACTIVATED.value
        camera.active = False
        await db.commit()
        await db.refresh(camera)
        logger.info("Deactivated camera id=%s name='%s'", camera.id, camera.name)
        return camera

    @staticmethod
    async def delete_camera(db: AsyncSession, camera: Camera) -> None:
        """Permanently delete camera configuration."""
        camera_id = camera.id
        camera_name = camera.name
        await db.delete(camera)
        await db.commit()
        logger.info("Deleted camera id=%s name='%s'", camera_id, camera_name)

    @staticmethod
    async def update_camera_status(db: AsyncSession, camera: Camera, new_status: str) -> Camera:
        """Update camera operational status (e.g. from stream manager)."""
        valid_statuses = {s.value for s in CameraStatus}
        if new_status not in valid_statuses:
            raise ValueError(f"Invalid camera status: {new_status}. Allowed: {valid_statuses}")

        camera.status = new_status
        if new_status == CameraStatus.DEACTIVATED.value:
            camera.active = False
        elif new_status in (CameraStatus.ACTIVE.value, CameraStatus.INACTIVE.value, CameraStatus.ERROR.value):
            camera.active = True

        await db.commit()
        await db.refresh(camera)
        logger.info("Changed camera id=%s status to %s", camera.id, new_status)
        return camera
