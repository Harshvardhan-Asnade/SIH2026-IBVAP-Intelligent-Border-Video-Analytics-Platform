from fastapi import APIRouter
from app.database import check_db_health

router = APIRouter()

@router.get("/health")
async def health_check():
    db_status = await check_db_health()
    return {
        "status": "ok" if db_status else "degraded",
        "database": "ok" if db_status else "unavailable",
        "version": "0.1.0"
    }
