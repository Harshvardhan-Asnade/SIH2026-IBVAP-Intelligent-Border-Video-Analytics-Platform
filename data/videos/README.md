# Development CCTV Sample Videos

This directory is where you place sample `.mp4` video files for the IBVAP
development CCTV simulator.

## How It Works

The IBVAP development environment uses **MediaMTX** as a local RTSP server.
A publisher container reads video files from this directory and publishes
them as RTSP streams, simulating real IP CCTV cameras.

## Required Files

Place at least one `.mp4` file in this directory:

| File              | Description                          | RTSP Path |
|-------------------|--------------------------------------|-----------|
| `border_day.mp4`  | Daytime border/perimeter footage     | `/bop01`  |
| `border_night.mp4`| Nighttime border/perimeter footage   | `/bop02`  |
| `vehicle.mp4`     | Vehicle traffic footage (optional)   | `/bop03`  |

## Where to Get Test Videos

Use any royalty-free surveillance or dashcam footage. Some sources:

- **Pexels**: https://www.pexels.com/search/videos/surveillance/
- **Pixabay**: https://pixabay.com/videos/search/security%20camera/
- **VIRAT Dataset**: https://viratdata.org/ (research use)

Download a video, rename it (e.g., `border_day.mp4`), and place it here.

## Requirements

- Format: `.mp4` (H.264 codec preferred)
- Resolution: 720p or 1080p recommended
- Duration: At least 30 seconds (will be looped)

## Fallback

If no video files are present, the publisher container will generate a
synthetic test pattern stream using FFmpeg's `testsrc` filter. This
ensures the system always has a working RTSP source for development.

## Simulated RTSP URLs

Once the Docker environment is running:

| Internal (Docker)               | External (Host)              |
|---------------------------------|------------------------------|
| `rtsp://mediamtx:8554/bop01`    | `rtsp://localhost:8554/bop01`|
| `rtsp://mediamtx:8554/bop02`    | `rtsp://localhost:8554/bop02`|

The backend uses the internal Docker URL (`mediamtx:8554`).
For testing from the host machine, use `localhost:8554`.
