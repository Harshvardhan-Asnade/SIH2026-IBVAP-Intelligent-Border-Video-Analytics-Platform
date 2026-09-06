"""Video Investigation & Analysis REST API router."""

import os
import math
from typing import Optional
from fastapi import APIRouter, Depends, UploadFile, File, Query, status, Response, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.api.errors import APIError
from app.services.video_analysis_service import video_analysis_service
from app.schemas.video_analysis import (
    VideoAnalysisResponse,
    VideoAnalysisProgressResponse,
    VideoAnalysisStartRequest,
    VideoAnalysisResultsResponse,
    VideoAnalysisListResponse,
    TimelineEvent,
)

router = APIRouter(prefix="/video-analysis", tags=["video-analysis"])


def _analysis_not_found(analysis_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="VIDEO_ANALYSIS_NOT_FOUND",
        message=f"Video analysis job '{analysis_id}' was not found.",
        details={"analysis_id": analysis_id},
    )


@router.post(
    "/upload",
    response_model=VideoAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video file for batch investigation",
)
async def upload_video(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload and validate a video file (MP4, MOV, AVI, MKV) and extract stream metadata."""
    try:
        job = await video_analysis_service.upload_video(file, db)
        return job
    except ValueError as e:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_VIDEO_FILE",
            message=str(e),
        )


@router.post(
    "/{analysis_id}/start",
    response_model=VideoAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Start batch AI analysis on an uploaded video",
)
async def start_analysis(
    analysis_id: str,
    start_req: VideoAnalysisStartRequest,
    db: AsyncSession = Depends(get_db),
):
    """Configure analysis rules and launch background processing."""
    try:
        job = await video_analysis_service.start_analysis(analysis_id, start_req, db)
        return job
    except ValueError as e:
        msg = str(e)
        if "not found" in msg.lower():
            raise _analysis_not_found(analysis_id)
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_ANALYSIS_REQUEST",
            message=msg,
        )


@router.post(
    "/{analysis_id}/cancel",
    response_model=VideoAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel an active or queued analysis job",
)
async def cancel_analysis(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Cancel video processing."""
    job = await video_analysis_service.cancel_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)
    return job


@router.get(
    "",
    response_model=VideoAnalysisListResponse,
    status_code=status.HTTP_200_OK,
    summary="List past and active video analysis jobs",
)
async def list_jobs(
    status_filter: Optional[str] = Query(None, description="Filter by status (QUEUED, PROCESSING, COMPLETED, FAILED, CANCELLED)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve video investigation history with pagination."""
    jobs, total = await video_analysis_service.list_jobs(db, status_filter, page, page_size)
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return VideoAnalysisListResponse(
        items=jobs,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{analysis_id}",
    response_model=VideoAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Get video analysis job details and progress",
)
async def get_analysis(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Fetch video analysis job metadata."""
    job = await video_analysis_service.get_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)

    # Merge transient live progress if active
    live = video_analysis_service.get_live_progress(analysis_id)
    if live and job.status == "PROCESSING":
        job.progress_percent = live.get("progress_percent", job.progress_percent)
        job.processed_frames = live.get("frames_processed", job.processed_frames)
        job.detections_count = live.get("detections_count", job.detections_count)
        job.tracks_count = live.get("tracks_count", job.tracks_count)
        job.intrusion_events_count = live.get("intrusion_events_count", job.intrusion_events_count)
        job.processing_time_seconds = live.get("elapsed_seconds", job.processing_time_seconds)
        job.avg_inference_fps = live.get("current_fps", job.avg_inference_fps)

    return job


@router.get(
    "/{analysis_id}/progress",
    response_model=VideoAnalysisProgressResponse,
    status_code=status.HTTP_200_OK,
    summary="Get live progress updates for an ongoing video analysis",
)
async def get_analysis_progress(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Poll live analysis progress."""
    live = video_analysis_service.get_live_progress(analysis_id)
    if live:
        return VideoAnalysisProgressResponse(**live)

    job = await video_analysis_service.get_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)

    return VideoAnalysisProgressResponse(
        id=job.id,
        filename=job.filename,
        status=job.status,
        progress_percent=job.progress_percent,
        frames_total=job.frame_count or 0,
        frames_processed=job.processed_frames,
        detections_count=job.detections_count,
        tracks_count=job.tracks_count,
        intrusion_events_count=job.intrusion_events_count,
        current_fps=job.avg_inference_fps,
        elapsed_seconds=job.processing_time_seconds,
    )


@router.get(
    "/{analysis_id}/results",
    response_model=VideoAnalysisResultsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get complete investigation results, KPI aggregates, and event timeline",
)
async def get_analysis_results(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Fetch completed intelligence results."""
    job = await video_analysis_service.get_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)

    results = job.results_summary or {}
    timeline_raw = results.get("timeline", [])
    timeline = []
    for ev in timeline_raw:
        if not ev.get("category"):
            etype = ev.get("event_type", "")
            if etype == "DETECTION":
                ev["category"] = "TELEMETRY"
            elif etype in ("ANPR", "FACE_RECOGNITION"):
                ev["category"] = "INTELLIGENCE"
            else:
                ev["category"] = "SECURITY"
        timeline.append(TimelineEvent(**ev))

    sec_count = sum(1 for e in timeline if e.category == "SECURITY")
    intel_count = sum(1 for e in timeline if e.category == "INTELLIGENCE")
    telem_count = sum(1 for e in timeline if e.category == "TELEMETRY")

    duration = job.duration_seconds or 0.0
    proc_time = results.get("processing_time_seconds", job.processing_time_seconds)
    rt_factor = round(duration / proc_time, 2) if (proc_time > 0 and duration > 0) else None

    return VideoAnalysisResultsResponse(
        job_id=job.id,
        filename=job.filename,
        status=job.status,
        duration_seconds=duration,
        processing_time_seconds=proc_time,
        avg_inference_fps=results.get("avg_inference_fps", job.avg_inference_fps),
        source_fps=job.source_fps or results.get("source_fps", 25.0),
        processing_fps=results.get("processing_fps", results.get("avg_inference_fps", job.avg_inference_fps)),
        realtime_factor=results.get("realtime_factor", rt_factor),
        total_frames=results.get("total_frames", job.frame_count or 0),
        processed_frames=results.get("processed_frames", job.processed_frames),
        persons_detected=results.get("persons_detected", job.persons_detected),
        vehicles_detected=results.get("vehicles_detected", job.vehicles_detected),
        total_detections=results.get("total_detections", job.detections_count),
        unique_tracks=results.get("unique_tracks", job.tracks_count),
        intrusion_events=results.get("intrusion_events", job.intrusion_events_count),
        security_events_count=results.get("security_events_count", sec_count),
        intelligence_events_count=results.get("intelligence_events_count", intel_count),
        telemetry_count=results.get("telemetry_count", telem_count),
        device=results.get("device", "cpu"),
        model_variant=results.get("model_variant", "M"),
        ai_profile=results.get("ai_profile", "FORENSIC_HIGH_ACCURACY"),
        profile_display_name=results.get("profile_display_name", "Forensic / High Accuracy"),
        model_name=results.get("model_name", "YOLO26M"),
        timeline=timeline,
        video_url=f"/api/v1/video-analysis/{job.id}/video",
        thumbnail_url=f"/api/v1/video-analysis/{job.id}/thumbnail",
    )


@router.get(
    "/{analysis_id}/video",
    summary="Stream the annotated output video for HTML5 playback and download",
)
async def stream_annotated_video(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Stream annotated video file."""
    job = await video_analysis_service.get_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)

    if not job.output_path or not os.path.exists(job.output_path):
        raise APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ANNOTATED_VIDEO_NOT_READY",
            message="Annotated video is not available or analysis has not completed.",
        )

    # Return safe FileResponse with Range request headers supported
    return FileResponse(
        path=job.output_path,
        media_type="video/mp4",
        filename=f"{os.path.splitext(job.filename)[0]}_analyzed.mp4",
    )


@router.get(
    "/{analysis_id}/thumbnail",
    summary="Get the first frame thumbnail for zone drawing and preview",
)
async def get_video_thumbnail(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get video first frame snapshot."""
    job = await video_analysis_service.get_job(analysis_id, db)
    if not job:
        raise _analysis_not_found(analysis_id)

    if not job.thumbnail_path or not os.path.exists(job.thumbnail_path):
        raise APIError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="THUMBNAIL_NOT_AVAILABLE",
            message="Thumbnail image is not available for this video.",
        )

    return FileResponse(
        path=job.thumbnail_path,
        media_type="image/jpeg",
        filename=f"{job.id}_thumb.jpg",
    )


@router.delete(
    "/{analysis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a video analysis job and purge stored files",
)
async def delete_analysis(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete job and clean up files."""
    deleted = await video_analysis_service.delete_job(analysis_id, db)
    if not deleted:
        raise _analysis_not_found(analysis_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
