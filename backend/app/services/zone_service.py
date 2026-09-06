"""Zone Service for managing Virtual Fence database records and synchronizing with ZoneEngine."""

import logging
from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.models.zone import Zone
from app.models.camera import Camera
from app.schemas.zone import ZoneCreate, ZoneUpdate
from app.analytics.zones.types import ZoneDefinition
from app.analytics.zones.zone_engine import zone_engine

logger = logging.getLogger(__name__)


class ZoneService:
    """Service handling Zone CRUD operations and runtime ZoneEngine synchronization."""

    @staticmethod
    def _validate_geometry(zone_type: str, points: List[List[int]]) -> None:
        """Validate points length based on zone type."""
        zt = zone_type.upper().strip()
        if zt == "POLYGON":
            if len(points) < 3:
                raise ValueError("Polygon zone must have at least 3 vertices")
        elif zt == "LINE":
            if len(points) != 2:
                raise ValueError("Line zone must have exactly 2 endpoints (Point A and Point B)")

    @staticmethod
    async def create_zone(db: AsyncSession, zone_in: ZoneCreate) -> Zone:
        """Create a new zone in the database and synchronize with ZoneEngine."""
        # 1. Validate camera exists
        camera = await db.get(Camera, zone_in.camera_id)
        if not camera:
            raise KeyError(f"Camera with ID '{zone_in.camera_id}' not found")

        # 2. Validate geometry
        ZoneService._validate_geometry(zone_in.zone_type, zone_in.geometry.points)

        # 3. Create model
        config_dict = (
            zone_in.configuration.model_dump()
            if zone_in.configuration
            else {
                "target_object_types": ["person", "car", "motorcycle", "bus", "truck", "bicycle", "vehicle"],
                "direction": "ANY",
                "dwell_threshold_seconds": 10.0,
            }
        )

        zone = Zone(
            camera_id=zone_in.camera_id,
            name=zone_in.name.strip(),
            zone_type=zone_in.zone_type.upper().strip(),
            geometry=zone_in.geometry.model_dump(),
            enabled=zone_in.enabled,
            configuration=config_dict,
        )
        db.add(zone)
        await db.commit()
        await db.refresh(zone)

        # 4. Synchronize with runtime ZoneEngine
        await ZoneService.sync_camera_zones(db, zone.camera_id)
        logger.info("Created zone '%s' (%s) for camera %s", zone.name, zone.id, zone.camera_id)
        return zone

    @staticmethod
    async def get_zone(db: AsyncSession, zone_id: str) -> Optional[Zone]:
        """Fetch a single zone by ID."""
        return await db.get(Zone, zone_id)

    @staticmethod
    async def list_zones(
        db: AsyncSession,
        camera_id: Optional[str] = None,
        enabled: Optional[bool] = None,
        zone_type: Optional[str] = None,
    ) -> List[Zone]:
        """Query zones with optional filtering."""
        query = select(Zone).order_by(Zone.created_at.desc())

        if camera_id:
            query = query.where(Zone.camera_id == camera_id)
        if enabled is not None:
            query = query.where(Zone.enabled == enabled)
        if zone_type:
            query = query.where(Zone.zone_type == zone_type.upper().strip())

        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_zone(db: AsyncSession, zone_id: str, zone_in: ZoneUpdate) -> Optional[Zone]:
        """Update an existing zone."""
        zone = await db.get(Zone, zone_id)
        if not zone:
            return None

        update_data = zone_in.model_dump(exclude_unset=True)

        if "geometry" in update_data and update_data["geometry"] is not None:
            zt = update_data.get("zone_type", zone.zone_type)
            ZoneService._validate_geometry(zt, update_data["geometry"]["points"])
            zone.geometry = update_data["geometry"]

        if "name" in update_data and update_data["name"] is not None:
            zone.name = update_data["name"].strip()

        if "zone_type" in update_data and update_data["zone_type"] is not None:
            zone.zone_type = update_data["zone_type"].upper().strip()

        if "enabled" in update_data and update_data["enabled"] is not None:
            zone.enabled = update_data["enabled"]

        if "configuration" in update_data and update_data["configuration"] is not None:
            zone.configuration = update_data["configuration"]

        await db.commit()
        await db.refresh(zone)

        # Synchronize runtime engine
        await ZoneService.sync_camera_zones(db, zone.camera_id)
        logger.info("Updated zone '%s' (%s)", zone.name, zone.id)
        return zone

    @staticmethod
    async def delete_zone(db: AsyncSession, zone_id: str) -> bool:
        """Delete a zone by ID."""
        zone = await db.get(Zone, zone_id)
        if not zone:
            return False

        camera_id = zone.camera_id
        await db.delete(zone)
        await db.commit()

        # Synchronize runtime engine
        await ZoneService.sync_camera_zones(db, camera_id)
        logger.info("Deleted zone '%s' for camera %s", zone_id, camera_id)
        return True

    @staticmethod
    async def sync_camera_zones(db: AsyncSession, camera_id: str) -> None:
        """Load all enabled zones for a camera from database into the in-memory ZoneEngine."""
        query = select(Zone).where(Zone.camera_id == camera_id, Zone.enabled == True)
        result = await db.execute(query)
        db_zones = result.scalars().all()

        definitions: List[ZoneDefinition] = []
        for z in db_zones:
            geom = z.geometry or {}
            raw_pts = geom.get("points", [])
            points = [(int(p[0]), int(p[1])) for p in raw_pts]
            config = z.configuration or {}

            definitions.append(
                ZoneDefinition(
                    id=z.id,
                    camera_id=z.camera_id,
                    name=z.name,
                    zone_type=z.zone_type,
                    points=points,
                    enabled=z.enabled,
                    target_object_types=config.get("target_object_types", ["person", "car", "motorcycle", "bus", "truck", "bicycle", "vehicle"]),
                    direction=config.get("direction", "ANY"),
                    dwell_threshold_seconds=float(config.get("dwell_threshold_seconds", 10.0)),
                )
            )

        zone_engine.load_camera_zones(camera_id, definitions)
