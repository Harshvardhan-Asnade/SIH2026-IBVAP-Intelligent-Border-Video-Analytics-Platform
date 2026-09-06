"""
Comprehensive Multi-Device Benchmark & Performance Optimization Runner.
Measures and compares:
1. CPU with Stride 2 & Batch Size 4
2. CPU with Stride 3 & Batch Size 4
3. GPU (Apple Silicon Metal MPS) with Stride 2 & Batch Size 4
4. GPU (Apple Silicon Metal MPS) with Stride 3 & Batch Size 4
5. Controlled ANPR test on 03_vehicle_anpr.mp4 across configurations
"""

import asyncio
import os
import sys
import time
import uuid
from pathlib import Path
import cv2
import torch

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.database import AsyncSessionLocal
from app.models.video_analysis import VideoAnalysisJob
from app.services.video_analysis_service import VideoAnalysisService
from app.services.anpr_service import anpr_service
from app.config import settings


async def run_single_benchmark(device: str, frame_stride: int, batch_size: int = 4):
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

    print(f"\n--- Running: Device={device.upper()} | Stride={frame_stride} | Batch={batch_size} ---")

    job_id = f"bench-{device}-{frame_stride}-{uuid.uuid4().hex[:6]}"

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
                "frame_stride": frame_stride,
                "batch_size": batch_size,
                "device": device,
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
    wall_time = time.monotonic() - t0

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        res = await session.execute(select(VideoAnalysisJob).where(VideoAnalysisJob.id == job_id))
        completed_job = res.scalar_one()

    results_summary = completed_job.results_summary or {}
    timeline = results_summary.get("timeline", [])
    
    sec_count = sum(1 for e in timeline if e.get("category") == "SECURITY")
    intel_count = sum(1 for e in timeline if e.get("category") == "INTELLIGENCE")
    telem_count = sum(1 for e in timeline if e.get("category") == "TELEMETRY")

    processed_frames = completed_job.processed_frames
    effective_fps = frame_count / wall_time if wall_time > 0 else 0.0
    inference_fps = processed_frames / wall_time if wall_time > 0 else 0.0
    realtime_factor = duration_sec / wall_time if wall_time > 0 else 0.0

    print(f"Result: Wall Time={wall_time:.2f}s | Processed Frames={processed_frames}/{frame_count}")
    print(f"        Relative Speed={effective_fps:.2f} FPS | Realtime Factor={realtime_factor:.2f}x")
    print(f"        Persons={completed_job.persons_detected} | Vehicles={completed_job.vehicles_detected} | Tracks={completed_job.tracks_count} | Security Events={sec_count}")

    return {
        "device": device.upper(),
        "stride": frame_stride,
        "batch_size": batch_size,
        "wall_time": round(wall_time, 2),
        "total_frames": frame_count,
        "processed_frames": processed_frames,
        "source_fps": round(source_fps, 2),
        "effective_fps": round(effective_fps, 2),
        "inference_fps": round(inference_fps, 2),
        "realtime_factor": round(realtime_factor, 2),
        "persons": completed_job.persons_detected,
        "vehicles": completed_job.vehicles_detected,
        "unique_tracks": completed_job.tracks_count,
        "security_events": sec_count,
        "telemetry_events": telem_count,
    }


def verify_anpr_accuracy():
    video_path = BASE_DIR / "data" / "acceptance_test" / "03_vehicle_anpr.mp4"
    cap = cv2.VideoCapture(str(video_path))
    confirmed = []
    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame_idx += 1
        vx = int(50 + (500 * (frame_idx - 1) / 60))
        vy = 300
        vw, vh = 240, 140
        res = anpr_service.process_vehicle(frame, [vx, vy, vx + vw, vy + vh], "car", vehicle_track_id=200, source_type="OFFLINE")
        if res and res.is_valid and res.plate_text not in [c["plate"] for c in confirmed]:
            confirmed.append({"plate": res.plate_text, "confidence": res.confidence, "frame": frame_idx})
    cap.release()
    return confirmed


async def main():
    print("=================================================================")
    print("IBVAP HIGH-PERFORMANCE MULTI-DEVICE OPTIMIZATION BENCHMARK")
    print(f"PyTorch CUDA Available: {torch.cuda.is_available()}")
    print(f"PyTorch MPS (Apple GPU) Available: {torch.backends.mps.is_available()}")
    print("=================================================================")

    results = []

    # 1. CPU Benchmarks
    cpu_s2 = await run_single_benchmark(device="cpu", frame_stride=2, batch_size=4)
    if cpu_s2:
        results.append(cpu_s2)

    cpu_s3 = await run_single_benchmark(device="cpu", frame_stride=3, batch_size=4)
    if cpu_s3:
        results.append(cpu_s3)

    # 2. GPU Benchmarks (MPS on Apple Silicon, or CUDA on Linux/NVIDIA)
    gpu_device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else None)

    if gpu_device:
        gpu_s2 = await run_single_benchmark(device=gpu_device, frame_stride=2, batch_size=4)
        if gpu_s2:
            results.append(gpu_s2)

        gpu_s3 = await run_single_benchmark(device=gpu_device, frame_stride=3, batch_size=4)
        if gpu_s3:
            results.append(gpu_s3)

    # 3. ANPR Verification
    anpr_records = verify_anpr_accuracy()
    print("\n=================================================================")
    print("CONTROLLED ANPR ACCEPTANCE VERIFICATION:")
    print(f"Confirmed: {anpr_records}")
    print("=================================================================")

    # 4. Comparative Summary Table
    print("\n" + "="*80)
    print("FINAL BENCHMARK COMPARISON TABLE")
    print("="*80)
    print(f"{'Device':<8} | {'Stride':<6} | {'Time (s)':<8} | {'Inference FPS':<14} | {'Throughput FPS':<14} | {'RT Factor':<10} | {'Tracks':<6} | {'Persons':<8} | {'Vehicles':<8}")
    print("-" * 95)
    for r in results:
        print(f"{r['device']:<8} | {r['stride']:<6} | {r['wall_time']:<8.2f} | {r['inference_fps']:<14.2f} | {r['effective_fps']:<14.2f} | {r['realtime_factor']:<10.2f} | {r['unique_tracks']:<6} | {r['persons']:<8} | {r['vehicles']:<8}")


if __name__ == "__main__":
    asyncio.run(main())
