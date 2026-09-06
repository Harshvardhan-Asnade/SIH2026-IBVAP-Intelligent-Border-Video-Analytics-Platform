"""AI Profile definitions and model mapping for IBVAP.

IBVAP operates with exactly TWO user-facing AI profiles:
1. LIVE_SURVEILLANCE: Powered by YOLO26S (Real-time CCTV and webcam monitoring)
2. FORENSIC_HIGH_ACCURACY: Powered by YOLO26M (Recorded-video investigation & detailed analysis)
"""

from enum import Enum
from typing import Dict, Any, Union, Optional
import os


class AIProfile(str, Enum):
    LIVE_SURVEILLANCE = "LIVE_SURVEILLANCE"
    FORENSIC_HIGH_ACCURACY = "FORENSIC_HIGH_ACCURACY"


AI_PROFILES_METADATA: Dict[AIProfile, Dict[str, Any]] = {
    AIProfile.LIVE_SURVEILLANCE: {
        "profile": AIProfile.LIVE_SURVEILLANCE.value,
        "display_name": "Live Surveillance",
        "model_name": "YOLO26S",
        "model_file": "yolo26s.pt",
        "purpose": "Real-time CCTV and webcam monitoring",
        "recommended_for": ["CCTV", "RTSP", "WEBCAM"],
    },
    AIProfile.FORENSIC_HIGH_ACCURACY: {
        "profile": AIProfile.FORENSIC_HIGH_ACCURACY.value,
        "display_name": "Forensic / High Accuracy",
        "model_name": "YOLO26M",
        "model_file": "yolo26m.pt",
        "purpose": "Recorded-video investigation and detailed analysis",
        "recommended_for": ["UPLOADED_VIDEO"],
    },
}

SOURCE_DEFAULT_PROFILES: Dict[str, AIProfile] = {
    "CCTV": AIProfile.LIVE_SURVEILLANCE,
    "RTSP": AIProfile.LIVE_SURVEILLANCE,
    "WEBCAM": AIProfile.LIVE_SURVEILLANCE,
    "UPLOADED_VIDEO": AIProfile.FORENSIC_HIGH_ACCURACY,
}


def get_default_profile_for_source(source_type: str) -> AIProfile:
    """Return the default AI profile for a given video source type."""
    normalized = source_type.upper().replace(" ", "_").replace("/", "_")
    if "WEBCAM" in normalized:
        return AIProfile.LIVE_SURVEILLANCE
    if "CCTV" in normalized or "RTSP" in normalized:
        return AIProfile.LIVE_SURVEILLANCE
    if "UPLOAD" in normalized or "OFFLINE" in normalized or "RECORD" in normalized:
        return AIProfile.FORENSIC_HIGH_ACCURACY
    return SOURCE_DEFAULT_PROFILES.get(normalized, AIProfile.LIVE_SURVEILLANCE)


def validate_ai_profile(
    profile_val: Optional[Union[str, AIProfile]],
    default: Optional[AIProfile] = None,
) -> AIProfile:
    """Validate and resolve an AI profile value.
    
    If profile_val is None, returns default if provided, otherwise AIProfile.LIVE_SURVEILLANCE.
    
    Raises:
        ValueError: If profile_val is invalid or not in approved AI profiles.
    """
    if profile_val is None:
        return default if default is not None else AIProfile.LIVE_SURVEILLANCE

    if isinstance(profile_val, AIProfile):
        return profile_val

    normalized = str(profile_val).strip().upper()
    # Direct match on enum value or key
    for p in AIProfile:
        if normalized == p.value or normalized == p.name:
            return p

    # Allow mapping shorthand S -> LIVE_SURVEILLANCE, M -> FORENSIC_HIGH_ACCURACY
    if normalized in ("S", "YOLO26S", "LIVE", "LIVE_SURVEILLANCE"):
        return AIProfile.LIVE_SURVEILLANCE
    if normalized in ("M", "YOLO26M", "FORENSIC", "HIGH_ACCURACY", "FORENSIC_HIGH_ACCURACY"):
        return AIProfile.FORENSIC_HIGH_ACCURACY

    valid_options = [p.value for p in AIProfile]
    raise ValueError(
        f"Invalid AI profile '{profile_val}'. Must be one of {valid_options} "
        f"(LIVE_SURVEILLANCE: YOLO26S, FORENSIC_HIGH_ACCURACY: YOLO26M)."
    )


def get_model_path_for_profile(profile: Union[str, AIProfile], base_dir: Optional[str] = None) -> str:
    """Resolve model weights file path for an AI profile."""
    validated = validate_ai_profile(profile)
    model_file = AI_PROFILES_METADATA[validated]["model_file"]
    if base_dir:
        return os.path.join(base_dir, model_file)
    return model_file


def get_profile_info(profile: Union[str, AIProfile]) -> Dict[str, Any]:
    """Get metadata dictionary for an AI profile."""
    validated = validate_ai_profile(profile)
    return dict(AI_PROFILES_METADATA[validated])
