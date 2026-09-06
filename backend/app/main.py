import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.health import router as health_router
from app.api.v1.cameras import router as cameras_router
from app.api.v1.streams import router as streams_router
from app.api.v1.ai import router as ai_router
from app.api.v1.tracking import router as tracking_router
from app.api.v1.zones import router as zones_router
from app.api.v1.video_analysis import router as video_analysis_router
from app.api.v1.events import events_router, alerts_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.anpr import router as anpr_router
from app.api.v1.identities import router as identities_router
from app.api.v1.face_recognition import router as face_recognition_router
from app.api.v1.behavior import router as behavior_router
from app.api.v1.cases import router as cases_router
from app.api.v1.vehicles import router as vehicles_router
from app.api.v1.officer import router as officer_router
from app.api.v1.evidence import evidence_router
from fastapi.staticfiles import StaticFiles
from app.api.v1.websocket_manager import ws_manager
from app.config import settings
from app.api.errors import APIError
from app.services.stream import stream_manager
from app.ai.service import ai_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    logger.info("IBVAP Backend starting up...")
    loop = asyncio.get_running_loop()
    ws_manager.set_loop(loop)
    from app.api.v1.officer import officer_ws_manager
    officer_ws_manager.set_loop(loop)
    # Initialize database tables
    try:
        from app.database import engine, Base
        import app.models  # noqa
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized.")
    except Exception as e:
        logger.error("Error initializing database tables: %s", e)
    # Initialize AI perception engine
    try:
        ai_service.initialize()
    except Exception as e:
        logger.error("Error during AI service initialization: %s", e)
    yield
    logger.info("IBVAP Backend shutting down, cleaning up AI workers and streams...")
    try:
        ai_service.shutdown()
    except Exception as e:
        logger.error("Error during AI service shutdown: %s", e)
    try:
        stream_manager.shutdown()
    except Exception as e:
        logger.error("Error during stream manager shutdown: %s", e)


app = FastAPI(
    title="IBVAP",
    version="0.1.0",
    description="Intelligent Border Video Analytics Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Development configuration
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    first_msg = errors[0]["msg"] if errors else "Invalid request data"
    # Convert error locations for details
    details = {"errors": [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in errors]}
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": first_msg,
                "details": details,
            }
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "HTTP_ERROR",
                "message": str(exc.detail),
                "details": {},
            }
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled server exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": str(exc),
                "details": {"path": request.url.path},
            }
        },
    )



app.include_router(health_router, prefix="/api/v1", tags=["health"])
app.include_router(cameras_router, prefix="/api/v1", tags=["cameras"])
app.include_router(streams_router, prefix="/api/v1", tags=["streams"])
app.include_router(ai_router, prefix="/api/v1", tags=["ai"])
app.include_router(tracking_router, prefix="/api/v1", tags=["tracking"])
app.include_router(zones_router, prefix="/api/v1", tags=["zones"])
app.include_router(video_analysis_router, prefix="/api/v1", tags=["video-analysis"])
app.include_router(events_router, prefix="/api/v1", tags=["events"])
app.include_router(alerts_router, prefix="/api/v1", tags=["alerts"])
app.include_router(dashboard_router, prefix="/api/v1", tags=["dashboard"])
app.include_router(anpr_router, prefix="/api/v1", tags=["anpr"])
app.include_router(identities_router, prefix="/api/v1", tags=["identities"])
app.include_router(face_recognition_router, prefix="/api/v1", tags=["face-recognition"])
app.include_router(behavior_router, prefix="/api/v1", tags=["behavior"])
app.include_router(cases_router, prefix="/api/v1", tags=["cases"])
app.include_router(vehicles_router, prefix="/api/v1", tags=["vehicles"])
app.include_router(officer_router, prefix="/api/v1", tags=["officer"])
app.include_router(evidence_router, prefix="/api/v1", tags=["evidence"])

# Mount static plate crops, face crops, and evidence directories
import os
os.makedirs(settings.anpr_crop_dir, exist_ok=True)
os.makedirs(settings.faces_dir, exist_ok=True)
evidence_dir = os.path.join(os.path.dirname(__file__), "static", "evidence")
os.makedirs(evidence_dir, exist_ok=True)
app.mount("/static/anpr", StaticFiles(directory=settings.anpr_crop_dir), name="anpr_crops")
app.mount("/static/faces", StaticFiles(directory=settings.faces_dir), name="face_crops")
app.mount("/static/evidence", StaticFiles(directory=evidence_dir), name="evidence_files")


@app.get("/")
async def root():
    return {"name": "IBVAP — Intelligent Border Video Analytics Platform", "status": "running"}
