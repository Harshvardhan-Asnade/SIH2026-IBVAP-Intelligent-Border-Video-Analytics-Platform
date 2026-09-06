# IBVAP — Intelligent Border Video Analytics Platform

> **Current Phase: Phase 7 — Event & Alert Management (COMPLETE)**

IBVAP is a high-performance, modular video analytics platform designed for border surveillance, perimeter security, intelligent threat detection, forensic video investigation, and unified real-time alert operations.

---

## Unified Incident & Alert Architecture (Phase 7)

Both **Live RTSP Surveillance** and **Offline Recorded Video Investigations** feed the same unified event and alert pipeline:

```text
  [ Live RTSP / Webcam ] ──┐
                           ├─► [ ZoneEngine ] ──► [ EventService ] ──► [ SQLite / PostgreSQL ]
  [ Recorded Video Job ] ──┘          │                      │             (Persistent Events & Alerts)
                                      ▼                      ▼
                           (IntrusionEvent)        (Thread-Safe WebSocket)
                                                             │
                                                             ▼
                                                    [ Operator Alert Center ]
                                                    - Real-Time Live Banners
                                                    - Multi-filter Incident Table
                                                    - State Machine (NEW -> ACK -> INV -> RES)
```

---

## Two AI Profiles Architecture

IBVAP is strictly standardized on **two user-facing AI profiles** mapped cleanly to operational workflows:

| AI Profile | Model | Primary Source | Operational Purpose |
| :--- | :--- | :--- | :--- |
| **Profile 1 — Live Surveillance** | **YOLO26S** (`yolo26s.pt`) | CCTV / RTSP Streams, Webcams | Continuous live surveillance, low latency, real-time alert generation, high-speed multi-camera monitoring. |
| **Profile 2 — Forensic / High Accuracy** | **YOLO26M** (`yolo26m.pt`) | Uploaded / Recorded Video | Offline forensic video investigations, deep frame inspection, distant/small object analysis, maximum recall precision. |

### Downstream Pipeline Unification
Both profiles feed into the exact same standardized downstream intelligence pipeline:
```text
Video Source (CCTV / Webcam / Upload)
  └──> YOLO26 Detection (Profile 1: S / Profile 2: M)
         └──> ByteTrack Multi-Object Tracking
                └──> ZoneEngine (Virtual Fences & Tripwires)
                       └──> EventService & AlertService
                              ├──> ANPR (License Plate Recognition)
                              ├──> Face Recognition (ArcFace Embedding Search)
                              ├──> Behavior Rule Engine (Loitering, Speed, Direction)
                              └──> Case Management & Evidence Vault
```

---

## Three Integrated Workflows

### 1. LIVE SURVEILLANCE & AI PERCEPTION
- RTSP / Webcam video ingestion via dedicated reader threads.
- Real-time YOLO26 person/vehicle detection with device auto-selection (MPS/CUDA/CPU).
- ByteTrack multi-object tracking with trajectory visualization.
- Virtual polygon fences, tripwires, directional line crossings, and dwell time monitoring.

### 2. VIDEO INVESTIGATION & FORENSIC ANALYSIS
- Drag-and-drop video upload (MP4, MOV, AVI, MKV up to 500 MB).
- First-frame virtual fence drawing canvas.
- Background batch processing worker with real-time frame progress reporting.
- Web-optimized H.264 annotated video rendering.
- Interactive timeline with click-to-seek video playback.

### 3. OPERATIONAL EVENTS & ALERT CENTER (Phase 7)
- Persistent `Event` and `Alert` records across Live and Offline analysis sources.
- Deterministic severity rules (`ZONE_ENTRY` / `ZONE_DWELL` / `LINE_CROSSING` → `HIGH`, `ZONE_EXIT` → `LOW`).
- Deterministic deduplication window preventing event storming.
- Thread-safe WebSocket real-time event streaming (`/api/v1/events/ws`).
- Operational state machine: `NEW` ➔ `ACKNOWLEDGED` ➔ `INVESTIGATING` ➔ `RESOLVED`.
- Direct navigation from alerts to Live Cameras or Forensic Investigations.

---

## Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.11+ (for local backend development)
- FFmpeg (`brew install ffmpeg` on macOS for live webcam demo and web video faststart optimization)

---

## Quick Start (Docker)

To run the complete system stack (including the CCTV simulator, AI engine, multi-object tracker, virtual fence zone engine, and video investigation workspace):
```bash
docker compose up -d --build
```
Or with Makefile:
```bash
make docker-up
```

This starts:
- **Backend API**: `http://localhost:8000` (Swagger docs at `/docs`)
- **Frontend UI**: `http://localhost:5173`
- **PostgreSQL**: `localhost:5432`
- **MediaMTX RTSP Server**: `localhost:8554`
- **FFmpeg Publisher**: Continuously publishes test feeds to MediaMTX

---

## Demo Input Sources

IBVAP supports two live development/demo input modes simultaneously:

```text
MODE A (Simulated Video):
Pre-recorded MP4 → Docker Publisher → MediaMTX → rtsp://mediamtx:8554/bop01 → IBVAP

MODE B (Live Mac Webcam):
Mac Webcam → Host FFmpeg (AVFoundation) → MediaMTX → rtsp://mediamtx:8554/webcam01 → IBVAP
```

### Mode A: Pre-Recorded Video Simulator
The Docker container automatically streams videos placed under `data/videos/`:
- `data/videos/border_day.mp4` → published to `/bop01`
- `data/videos/border_night.mp4` → published to `/bop02`

### Mode B: Live Mac Laptop Webcam
You can stream your laptop's built-in webcam as an RTSP camera stream directly into MediaMTX.

#### 1. Discover Connected Cameras:
```bash
./scripts/webcam/list_devices.sh
```

#### 2. Start the Host Webcam Publisher:
```bash
./scripts/webcam/start_webcam.sh
```

#### 3. Add to IBVAP in Frontend UI:
- **Camera Name**: `BOP-03 Live Webcam`
- **RTSP URL**: `rtsp://mediamtx:8554/webcam01` (or `rtsp://localhost:8554/webcam01` if testing backend locally)
- **Status**: Click **Stream** to connect, then **AI & Track** to start real-time person detection, ByteTrack tracking, and virtual fence intrusion evaluation on your live webcam feed!

---

## REST API Endpoints

### Video Investigation & Analysis (Phase 6)
- `POST /api/v1/video-analysis/upload` — Upload and validate video file (MP4, MOV, AVI, MKV)
- `POST /api/v1/video-analysis/{analysis_id}/start` — Start batch analysis with custom zones & configuration
- `POST /api/v1/video-analysis/{analysis_id}/cancel` — Cancel active analysis
- `GET  /api/v1/video-analysis/{analysis_id}` — Get job details & live progress
- `GET  /api/v1/video-analysis/{analysis_id}/progress` — Poll real-time progress metrics
- `GET  /api/v1/video-analysis/{analysis_id}/results` — Get aggregate results & timestamped event timeline
- `GET  /api/v1/video-analysis/{analysis_id}/video` — Stream annotated MP4 video (supports HTML5 seek)
- `GET  /api/v1/video-analysis/{analysis_id}/thumbnail` — Get first frame snapshot image
- `GET  /api/v1/video-analysis` — List past video analyses
- `DELETE /api/v1/video-analysis/{analysis_id}` — Delete job and clean up artifacts

### Camera Management & Live Surveillance
- `POST /api/v1/cameras` — Add new camera
- `GET  /api/v1/cameras` — List cameras with filtering & pagination
- `GET  /api/v1/cameras/{id}` — Camera details
- `PATCH /api/v1/cameras/{id}` — Edit camera
- `POST /api/v1/cameras/{id}/deactivate` — Deactivate camera
- `POST /api/v1/cameras/{id}/activate` — Reactivate camera
- `DELETE /api/v1/cameras/{id}` — Delete camera

### Stream Ingestion
- `POST /api/v1/streams/{camera_id}/start` — Start stream ingestion
- `POST /api/v1/streams/{camera_id}/stop` — Stop stream ingestion
- `POST /api/v1/streams/{camera_id}/restart` — Restart stream
- `GET  /api/v1/streams/{camera_id}/status` — Stream metrics (FPS, resolution, frames)
- `GET  /api/v1/streams/{camera_id}/frame?overlay=true` — Live JPEG frame preview with tracking HUD overlay

### AI Perception & Multi-Object Tracking
- `GET  /api/v1/ai/status` — Global AI engine state & active workers
- `POST /api/v1/ai/{camera_id}/start` — Start AI & tracking worker on camera stream
- `POST /api/v1/ai/{camera_id}/stop` — Stop AI & tracking worker on camera stream

### Virtual Fences & Intrusion Detection (Phase 5)
- `POST /api/v1/zones` — Create a virtual fence zone (Polygon or Line)
- `GET  /api/v1/zones` — List zones
- `PATCH /api/v1/zones/{zone_id}` — Update zone
- `DELETE /api/v1/zones/{zone_id}` — Delete zone
- `GET  /api/v1/zones/events/recent` — Query recent intrusion events
