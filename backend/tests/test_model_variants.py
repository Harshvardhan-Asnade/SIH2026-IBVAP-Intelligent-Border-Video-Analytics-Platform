"""Unit tests for YOLO26 model variants configuration, resolution, and schema integration."""

import pytest
from pydantic import ValidationError
from app.config import MODEL_VARIANT_MAP, get_model_path_for_variant, settings
from app.schemas.video_analysis import VideoAnalysisConfig, VideoAnalysisResultsResponse, VideoAnalysisStatus


def test_model_variant_map_keys():
    """Ensure all required variants are registered in MODEL_VARIANT_MAP."""
    assert "N" in MODEL_VARIANT_MAP
    assert "S" in MODEL_VARIANT_MAP
    assert "M" in MODEL_VARIANT_MAP
    assert "L" in MODEL_VARIANT_MAP
    assert MODEL_VARIANT_MAP["N"].endswith("yolo26n.pt")
    assert MODEL_VARIANT_MAP["S"].endswith("yolo26s.pt")
    assert MODEL_VARIANT_MAP["M"].endswith("yolo26m.pt")
    assert MODEL_VARIANT_MAP["L"].endswith("yolo26l.pt")


def test_get_model_path_for_variant():
    """Verify resolution of model paths for case-insensitive inputs."""
    assert get_model_path_for_variant("N") == MODEL_VARIANT_MAP["N"]
    assert get_model_path_for_variant("n") == MODEL_VARIANT_MAP["N"]
    assert get_model_path_for_variant("S") == MODEL_VARIANT_MAP["S"]
    assert get_model_path_for_variant("s") == MODEL_VARIANT_MAP["S"]
    assert get_model_path_for_variant("M") == MODEL_VARIANT_MAP["M"]
    assert get_model_path_for_variant("m") == MODEL_VARIANT_MAP["M"]
    assert get_model_path_for_variant("L") == MODEL_VARIANT_MAP["L"]
    assert get_model_path_for_variant("l") == MODEL_VARIANT_MAP["L"]


def test_get_model_path_fallback():
    """Verify default and fallback behaviors for None and unknown variants."""
    # None should return default variant path (N)
    path_none = get_model_path_for_variant(None)
    assert path_none == MODEL_VARIANT_MAP[settings.ai_model_variant.upper()]

    # Unknown variant should fall back to settings.ai_model_path or default
    path_unknown = get_model_path_for_variant("UNKNOWN_VARIANT_XYZ")
    assert path_unknown == settings.ai_model_path


def test_video_analysis_config_model_variant():
    """Test VideoAnalysisConfig schema with model_variant."""
    cfg = VideoAnalysisConfig(model_variant="M")
    assert cfg.model_variant == "M"

    cfg_default = VideoAnalysisConfig()
    assert cfg_default.model_variant is None


def test_video_analysis_results_model_variant():
    """Test VideoAnalysisResultsResponse schema with model_variant."""
    resp = VideoAnalysisResultsResponse(
        job_id="job-123",
        filename="test.mp4",
        status=VideoAnalysisStatus.COMPLETED,
        duration_seconds=10.0,
        processing_time_seconds=5.0,
        avg_inference_fps=20.0,
        total_frames=250,
        processed_frames=125,
        persons_detected=2,
        vehicles_detected=1,
        total_detections=15,
        unique_tracks=3,
        intrusion_events=0,
        model_variant="S",
        timeline=[],
        video_url="/api/v1/video-analysis/job-123/video",
        thumbnail_url="/api/v1/video-analysis/job-123/thumbnail",
    )
    assert resp.model_variant == "S"
