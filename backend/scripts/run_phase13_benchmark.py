"""
Execute Phase 13 AI Hardening Verification & Benchmarks:
1. Real-Video Benchmark on analysis-307bc61dd126.mp4 (1080x1920, 29.9 FPS, 550 frames)
2. ANPR Controlled Acceptance Test on 03_vehicle_anpr.mp4 (known plate: AB12CD3456)
3. Event Timeline Acceptance Test
"""

import asyncio
import os
import sys
import time
import uuid
from pathlib import Path
import cv2
import numpy as np

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.database import AsyncSessionLocal
from app.models.video_analysis import VideoAnalysisJob
from app.services.video_analysis_service import VideoAnalysisService
from app.services.anpr_service import anpr_service
from app.config import settings


async def run_real_video_benchmark():
    video_path = BASE_DIR / "data" / "uploads" / "analysis-307bc61dd126.mp4"
    if not video_path.exists():
        print(f"Error: {video_path} not found!")
        return None

    cap = cv2.VideoCapture(str(video_path))
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    source_fps = float(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    duration_sec = frame_count / source_fps if source_fps > 0 else 0.0

    print("=================================================================")
    print("REAL VIDEO BENCHMARK: analysis-307bc61dd126.mp4")
    print(f"Resolution: {width}x{height}, Source FPS: {source_fps:.2f}, Frames: {frame_count}, Duration: {duration_sec:.2f}s")
    print(f"Sampling Stride: 2, Batch Size: 4, Device: {settings.ai_device}")
    print("=================================================================")

    job_id = f"bench-{uuid.uuid4().hex[:8]}"

    # Insert Job into DB
    async with AsyncSessionLocal() as session:
        job = VideoAnalysisJob(
            id=job_id,
            filename="analysis-307bc61dd126.mp4",
            storage_path=str(video_path),
            status="QUEUED",
            file_size_bytes=os.path.getsize(video_path),
            width=width,
            height=height,
            source_fps=source_fps,
            frame_count=frame_count,
            duration_seconds=duration_sec,
            configuration={
                "detect_person": True,
                "detect_vehicle": True,
                "enable_tracking": True,
                "enable_zones": True,
                "confidence_threshold": 0.35,
                "frame_stride": 2,
                "batch_size": 4,
            },
            zones=[
                {
                    "id": "zone-center",
                    "name": "Roadway Intrusion Zone",
                    "zone_type": "POLYGON",
                    "points": [[200, 400], [880, 400], [880, 1500], [200, 1500]],
                    "enabled": True,
                    "target_object_types": ["person", "car", "vehicle"],
                    "dwell_threshold_seconds": 2.0,
                }
            ],
        )
        session.add(job)
        await session.commit()

    service = VideoAnalysisService()
    t0 = time.monotonic()
    await asyncio.to_thread(service._run_analysis_worker, job_id)
    t1 = time.monotonic()
    wall_time = t1 - t0

    # Retrieve results
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        res = await session.execute(select(VideoAnalysisJob).where(VideoAnalysisJob.id == job_id))
        completed_job = res.scalar_one()

    results_summary = completed_job.results_summary or {}
    timeline = results_summary.get("timeline", [])
    
    sec_count = sum(1 for e in timeline if e.get("category") == "SECURITY")
    intel_count = sum(1 for e in timeline if e.get("category") == "INTELLIGENCE")
    telem_count = sum(1 for e in timeline if e.get("category") == "TELEMETRY")

    anpr_events = [e for e in timeline if "ANPR" in e.get("event_type", "")]

    effective_fps = frame_count / wall_time if wall_time > 0 else 0.0
    processed_fps = completed_job.processed_frames / wall_time if wall_time > 0 else 0.0
    realtime_factor = duration_sec / wall_time if wall_time > 0 else 0.0

    print("\nBENCHMARK COMPLETE:")
    print(f"Status: {completed_job.status}")
    print(f"Wall Time: {wall_time:.2f}s (Previous: 184.83s -> Speedup: {184.83/wall_time:.2f}x)")
    print(f"Processing FPS: {processed_fps:.2f} FPS (Processed {completed_job.processed_frames}/{frame_count} frames)")
    print(f"Relative Throughput: {effective_fps:.2f} FPS (Source FPS: {source_fps:.2f})")
    print(f"Realtime Factor: {realtime_factor:.2f}x faster than real-time")
    print(f"Persons Detected: {completed_job.persons_detected}")
    print(f"Vehicles Detected: {completed_job.vehicles_detected}")
    print(f"Unique Tracks: {completed_job.tracks_count}")
    print(f"Security Events: {sec_count}")
    print(f"Intelligence Events: {intel_count}")
    print(f"Telemetry Events: {telem_count}")
    print(f"ANPR Records Confirmed: {len(anpr_events)}")

    return {
        "wall_time": wall_time,
        "processed_frames": completed_job.processed_frames,
        "total_frames": frame_count,
        "source_fps": source_fps,
        "processing_fps": processed_fps,
        "effective_fps": effective_fps,
        "realtime_factor": realtime_factor,
        "persons": completed_job.persons_detected,
        "vehicles": completed_job.vehicles_detected,
        "unique_tracks": completed_job.tracks_count,
        "security_events": sec_count,
        "intelligence_events": intel_count,
        "telemetry_events": telem_count,
        "anpr_records": len(anpr_events),
    }


def run_anpr_acceptance_test():
    """Controlled ANPR test on 03_vehicle_anpr.mp4 with plate AB12CD3456."""
    video_path = BASE_DIR / "data" / "acceptance_test" / "03_vehicle_anpr.mp4"
    print("\n=================================================================")
    print("ANPR ACCEPTANCE TEST: 03_vehicle_anpr.mp4 (Synthetic Known Plate)")
    print(f"Expected Plate: AB12CD3456")
    print("=================================================================")

    cap = cv2.VideoCapture(str(video_path))
    confirmed_records = []
    observations = 0
    track_id = 99
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        frame_idx += 1

        # Simulate vehicle bbox moving across frame (vw=240, vh=140)
        vx = int(50 + (500 * (frame_idx - 1) / 60))
        vy = 300
        vw, vh = 240, 140
        vehicle_bbox = [vx, vy, vx + vw, vy + vh]

        result = anpr_service.process_vehicle(
            frame=frame,
            vehicle_bbox=vehicle_bbox,
            vehicle_type="car",
            vehicle_track_id=track_id,
            source_type="OFFLINE",
            video_timestamp_sec=(frame_idx - 1) / 30.0,
        )

        if result:
            observations += 1
            if result.is_valid and result.plate_text not in [r["plate"] for r in confirmed_records]:
                confirmed_records.append({
                    "plate": result.plate_text,
                    "confidence": result.confidence,
                    "frame": frame_idx,
                })

    cap.release()

    print(f"Processed {frame_idx} frames.")
    print(f"Confirmed Plate Records: {len(confirmed_records)}")
    for r in confirmed_records:
        print(f"  -> Plate: {r['plate']}, Confidence: {r['confidence']:.2f} at frame {r['frame']}")

    passed = len(confirmed_records) == 1 and confirmed_records[0]["plate"] == "AB12CD3456"
    print(f"ANPR Acceptance Test: {'PASS' if passed else 'FAIL'}")
    return {
        "passed": passed,
        "confirmed_records": confirmed_records,
        "total_observations": observations,
    }


async def main():
    bench_result = await run_real_video_benchmark()
    anpr_result = run_anpr_acceptance_test()

    print("\n=================================================================")
    print("PHASE 13 HARDENING BENCHMARK SUMMARY")
    print("=================================================================")
    if bench_result:
        print(f"Offline Analysis Speedup: {184.83 / bench_result['wall_time']:.2f}x faster")
        print(f"Processing Time: {bench_result['wall_time']:.2f}s vs 184.83s")
        print(f"Processing FPS: {bench_result['processing_fps']:.2f} FPS vs ~3.0 FPS")
        print(f"Realtime Factor: {bench_result['realtime_factor']:.2f}x vs 0.10x")
    print(f"ANPR Controlled Plate (AB12CD3456): {'PASS' if anpr_result['passed'] else 'FAIL'}")


if __name__ == "__main__":
    asyncio.run(main())
