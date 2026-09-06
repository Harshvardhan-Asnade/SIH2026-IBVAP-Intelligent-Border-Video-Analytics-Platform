import os
from pathlib import Path
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = BACKEND_DIR / "ibvap.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            str(BACKEND_DIR / ".env"),
            ".env",
            "backend/.env",
        ),
        extra="ignore",
        protected_namespaces=("settings_",),
    )

    environment: str = "development"
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_SQLITE_PATH}"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Optional[str]) -> str:
        if not v or "postgres" in v:
            return f"sqlite+aiosqlite:///{DEFAULT_SQLITE_PATH}"
        if v.startswith("sqlite+aiosqlite:///") and not v.startswith("sqlite+aiosqlite:////"):
            rel_path = v.replace("sqlite+aiosqlite:///", "")
            if not os.path.exists(rel_path) and DEFAULT_SQLITE_PATH.exists():
                return f"sqlite+aiosqlite:///{DEFAULT_SQLITE_PATH}"
        return v

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    evidence_storage_path: str = "/data/evidence"
    model_dir: str = "/data/models"
    default_ai_device: str = "cpu"
    log_level: str = "INFO"

    # Stream Manager settings
    rtsp_reconnect_initial_delay: float = 1.0
    rtsp_reconnect_max_delay: float = 30.0
    stream_target_fps: int = 15

    # MediaMTX settings
    mediamtx_rtsp_host: str = "mediamtx"
    mediamtx_rtsp_port: int = 8554

    # AI Detection settings (Two AI Profiles: LIVE_SURVEILLANCE=YOLO26S, FORENSIC_HIGH_ACCURACY=YOLO26M)
    ai_default_profile: str = "LIVE_SURVEILLANCE"
    ai_model_path: str = "yolo26s.pt"
    ai_model_variant: str = "S"  # S for LIVE_SURVEILLANCE, M for FORENSIC_HIGH_ACCURACY
    ai_device: str = "cpu"
    ai_confidence_threshold: float = 0.40
    ai_iou_threshold: float = 0.45
    ai_image_size: int = 640
    ai_inference_interval: int = 1
    ai_auto_download: bool = True

    # Multi-Object Tracking settings
    tracker_type: str = "bytetrack"
    track_max_missed_frames: int = 30
    track_match_threshold: float = 0.5
    track_min_confidence: float = 0.3
    track_trajectory_length: int = 50

    # Video Investigation & Analysis settings
    video_upload_dir: str = str(BACKEND_DIR / "data" / "uploads") if (BACKEND_DIR / "data" / "uploads").exists() else "data/uploads"
    video_output_dir: str = str(BACKEND_DIR / "data" / "outputs") if (BACKEND_DIR / "data" / "outputs").exists() else "data/outputs"
    video_max_upload_mb: int = 500
    video_analysis_max_concurrent_jobs: int = 1
    video_frame_stride: int = 2
    video_batch_size: int = 4

    # ANPR settings (Phase 9 & Phase 13 Hardening)
    anpr_crop_dir: str = str(BACKEND_DIR / "data" / "anpr") if (BACKEND_DIR / "data" / "anpr").exists() else "data/anpr"
    anpr_min_confidence: float = 0.50
    anpr_crop_min_width: int = 60
    anpr_crop_min_height: int = 18
    anpr_crop_min_area: int = 1200
    anpr_crop_min_sharpness: float = 25.0
    anpr_crop_min_contrast: float = 14.0
    anpr_aggregation_window_seconds: float = 15.0
    anpr_format_mode: str = "GENERIC"  # "GENERIC" or "INDIA"

    # Face Recognition settings (Phase 10)
    faces_dir: str = str(BACKEND_DIR / "data" / "faces") if (BACKEND_DIR / "data" / "faces").exists() else "data/faces"
    face_match_threshold: float = 0.70


settings = Settings()
from typing import Optional

MODEL_VARIANT_MAP = {
    "S": "yolo26s.pt",
    "M": "yolo26m.pt",
    # Legacy fallbacks for internal test scripts
    "N": "yolo26n.pt",
    "L": "yolo26l.pt",
}


def get_model_path_for_variant(variant: Optional[str] = None) -> str:
    """Resolve model weights path for a given YOLO26 variant (S, M).
    Falls back to settings.ai_model_path (yolo26s.pt) if unrecognized.
    """
    var = (variant or getattr(settings, "ai_model_variant", "S")).upper()
    return MODEL_VARIANT_MAP.get(var, getattr(settings, "ai_model_path", "yolo26s.pt"))

